"""Trial login of the setup assistant: what would JF-Manager do with this provider?

Nothing here signs anybody in, creates an account or changes a role. The report
is kept in the cache for a few minutes, can be read once and is never logged.

Handing the second factor to the provider needs a proof: two separate, fresh
confirmations of the same account with exactly the settings to be saved.
"""

import hashlib
import json
import re
import secrets
import time
from dataclasses import dataclass

from django.conf import settings
from django.contrib.auth.models import Group
from django.core.cache import cache
from django.core.exceptions import PermissionDenied

from settings_manager.models import OIDCConfig, OIDCGroupMapping
from users.mfa_policy import roles_grant_privileges, roles_read_member_data
from users.services.assurance import AAL2, Assurance, Requirement

REPORT_KEY = "_oidc_trial_report"
REPORT_SECONDS = 300
PROOF_KEY = "_oidc_trial_proof"
PROOF_SECONDS = 1800
# Latest authentication seen by the assistant, of any kind of trial.
SEEN_KEY = "_oidc_trial_seen"
REQUIRED_CONFIRMATIONS = 2
FACTOR_REQUIREMENT = Requirement(second_factor=True, fresh=True)
# Bounds what a misconfigured provider can put into the report.
MAX_GROUPS = 200
MAX_TEXT = 255
PERMISSIONS = ("settings_manager.change_oidc_settings", "settings_manager.change_all_settings")


def may_configure(user):
    return user.is_authenticated and any(user.has_perm(name) for name in PERMISSIONS)


@dataclass(frozen=True)
class CandidateConfig:
    """The stored connection combined with second factor settings that are not saved yet."""

    stored: OIDCConfig
    mfa_mode: str = OIDCConfig.MFAMode.LOCAL
    step_up_acr: str = ""
    acr_mappings: tuple = ()

    MFAMode = OIDCConfig.MFAMode

    def __getattr__(self, name):
        return getattr(self.stored, name)

    @property
    def effective_mfa_mode(self):
        return self.mfa_mode if settings.OIDC_ALLOW_MFA_DELEGATION else self.MFAMode.LOCAL.value

    @property
    def delegates_mfa(self):
        return self.effective_mfa_mode != self.MFAMode.LOCAL

    def acr_level(self, acr):
        return next((item["level"] for item in self.acr_mappings if item["acr_value"] == acr), None)

    def fingerprint(self):
        return fingerprint(
            {
                "issuer_url": self.stored.issuer_url,
                "client_id": self.stored.client_id,
                "mfa_mode": self.mfa_mode,
                "step_up_acr": self.step_up_acr,
                "acr_mappings": self.acr_mappings,
            }
        )


def fingerprint(values) -> str:
    """Identifies the settings a proof belongs to; everything else may change freely."""
    parts = [values["issuer_url"], values["client_id"], str(values["mfa_mode"])]
    if values["mfa_mode"] == OIDCConfig.MFAMode.PROVIDER_ACR:
        parts.append(values["step_up_acr"])
        parts.append(sorted((item["acr_value"], str(item["level"])) for item in values["acr_mappings"]))
    return hashlib.sha256(json.dumps(parts).encode()).hexdigest()


# --- Report -----------------------------------------------------------------


def store_report(session, report):
    report_id = secrets.token_urlsafe(32)
    cache.set(f"oidc_trial_{report_id}", report, REPORT_SECONDS)
    session[REPORT_KEY] = report_id


def take_report(session) -> dict | None:
    """Return the report once; None while the trial login is still running."""
    if REPORT_KEY not in session:
        return None
    key = f"oidc_trial_{session.pop(REPORT_KEY)}"
    report = cache.get(key)
    cache.delete(key)
    return report or {"ok": False, "error": "expired"}


def discard_report(session):
    if REPORT_KEY in session:
        cache.delete(f"oidc_trial_{session.pop(REPORT_KEY)}")


def failure(error, provider_error=None):
    report = {"ok": False, "error": error}
    # Only codes in the form of RFC 6749; the parameter comes from the browser.
    if provider_error and re.fullmatch(r"[a-z_]{1,64}", provider_error):
        report["provider_error"] = provider_error
    return report


def build_report(claims, config: CandidateConfig) -> dict:
    """What a real login with these verified claims would lead to. Read only."""
    from users.oidc_backend import JFManagerOIDCBackend

    backend = JFManagerOIDCBackend()
    groups = [str(group)[:MAX_TEXT] for group in backend._extract_groups(claims, config)][:MAX_GROUPS]
    roles, role_groups = _roles(groups, config)
    superuser = bool(config.admin_group) and config.admin_group in groups and settings.OIDC_SUPERUSER_FROM_CLAIM
    staff = bool(config.staff_group) and config.staff_group in groups
    privileged = superuser or staff or roles_grant_privileges(role_groups)
    problem, reason, exists = _account(backend, claims, groups, config)
    known = {item["group"] for item in roles} | {config.admin_group, config.staff_group}
    return {
        "ok": True,
        "claims": sorted(str(name)[:MAX_TEXT] for name in claims),
        "values": {
            name: _short(claims[name]) for name in ("email_verified", "acr", "amr", "auth_time") if name in claims
        },
        "groups_claim": config.groups_claim,
        "groups_sent": config.groups_claim in claims,
        "groups": groups,
        "unmapped_groups": [group for group in groups if group not in known],
        "account": "rejected" if problem else "existing" if exists else "new",
        # The code tells apart a wrong setup from a test account that just does not fit.
        "account_problem": problem,
        "account_problem_text": reason,
        "roles": roles,
        "superuser": superuser,
        "staff": staff,
        "privileged": privileged,
        "second_factor_required": privileged
        or (settings.MFA_REQUIRED_FOR_MEMBER_DATA and roles_read_member_data(role_groups)),
    }


def _short(value):
    if isinstance(value, list):
        return [str(item)[:MAX_TEXT] for item in value[:20]]
    return value if isinstance(value, bool | int | float) else str(value)[:MAX_TEXT]


def _roles(groups, config):
    from departments.assignment_sources import valid_mapping_group

    roles, ids = [], set()
    mappings = (
        OIDCGroupMapping.objects.filter(oidc_config=config.stored, group_claim_value__in=groups)
        .select_related("department")
        .prefetch_related("auth_groups__role_template")
    )
    for mapping in mappings:
        granted = [group for group in mapping.auth_groups.all() if valid_mapping_group(group, mapping.department_id)]
        ids.update(group.pk for group in granted)
        roles.append(
            {
                "group": mapping.group_claim_value,
                "department": mapping.department.name if mapping.department else None,
                "roles": [group.role_template.name for group in granted],
            }
        )
    return roles, Group.objects.filter(pk__in=ids)


def _account(backend, claims, groups, config):
    """(problem code, reason, account exists); the checks of a login without its writes."""
    if config.require_group_mapping and not backend._has_any_group_mapping(groups, config.stored):
        reason = "Keine Zuordnung passt zu den Gruppen dieses Kontos, und „Gruppen-Mapping voraussetzen“ ist an."
        return "no_mapping", reason, False
    if not backend.verify_claims(claims):
        return "no_email", "Der Anmeldedienst hat keine E-Mail-Adresse geliefert.", False
    try:
        account = backend.filter_users_by_claims(claims).first()
    except PermissionDenied as exc:
        verified = bool(claims.get("email")) and claims.get("email_verified") is True
        return "email_taken" if verified else "email_unverified", str(exc), False
    if account is not None and not account.is_active:
        return "inactive", "Das zugehörige Konto in JF-Manager ist deaktiviert.", True
    return "", "", account is not None


# --- Proof for the second factor ----------------------------------------------


def _subject(claims):
    return hashlib.sha256(str(claims["sub"]).encode()).hexdigest()


def note_authentication(session, claims, result: Assurance) -> bool:
    """Remember when this account authenticated; True if an earlier trial saw it already."""
    if result.auth_time is None:
        return False
    seen = session.get(SEEN_KEY)
    if seen and seen["subject"] == _subject(claims) and result.auth_time <= seen["auth_time"]:
        return True
    session[SEEN_KEY] = {"subject": _subject(claims), "auth_time": result.auth_time}
    return False


def check_factor(session, claims, result: Assurance, config: CandidateConfig, *, repeated: bool) -> dict:
    """Count a fresh confirmation; two of them unlock saving these settings."""
    problem = _factor_problem(claims, result)
    if problem:
        session.pop(PROOF_KEY, None)
        return {"accepted": False, "problem": problem, "confirmations": 0, "required": REQUIRED_CONFIRMATIONS}
    proof = _valid_proof(session, config.fingerprint())
    count = proof["count"] if proof and proof["subject"] == _subject(claims) else 0
    # The provider may answer again from the authentication of a few seconds ago.
    if repeated:
        problem = "same_authentication"
    else:
        count += 1
        session[PROOF_KEY] = {
            "fingerprint": config.fingerprint(),
            "subject": _subject(claims),
            "count": count,
            "at": int(time.time()),
        }
    return {
        "accepted": not problem,
        "problem": problem,
        "confirmations": count,
        "required": REQUIRED_CONFIRMATIONS,
    }


def _factor_problem(claims, result):
    if result.auth_time is None:
        return "no_auth_time"
    if result.level != AAL2:
        return "no_second_factor"
    if not result.satisfies(FACTOR_REQUIREMENT):
        return "not_fresh"
    return ""


def _valid_proof(session, expected):
    proof = session.get(PROOF_KEY)
    if not proof or proof["fingerprint"] != expected or time.time() - proof["at"] > PROOF_SECONDS:
        return None
    return proof


def factor_proven(session, expected) -> bool:
    proof = _valid_proof(session, expected)
    return proof is not None and proof["count"] >= REQUIRED_CONFIRMATIONS
