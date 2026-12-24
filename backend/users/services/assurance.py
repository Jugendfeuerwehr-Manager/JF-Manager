"""How strongly a session is authenticated, and what an account needs.

JF-Manager decides which level is required; the identity provider only supplies
evidence in the signed id_token. Missing, unknown or stale evidence never
raises the level. See docs/architecture/sso-assurance.md.
"""

import time
from dataclasses import dataclass

from users import mfa
from users.mfa_policy import delegates_mfa, mfa_required, privileged_account
from users.models import UserSession

AAL1 = "aal1"
AAL2 = "aal2"

# `amr` values that state the provider performed a second factor (RFC 8176).
PROVIDER_MFA_METHODS = frozenset({"mfa", "otp", "hwk", "swk", "sc", "fpt", "face", "iris", "retina", "vbm"})
# Requested age of a fresh authentication. 0 and prompt=login work only once per
# session at authentik; a small positive value is honoured every time.
FRESH_MAX_AGE = 10
CLOCK_SKEW = 60


@dataclass(frozen=True)
class Requirement:
    """What a login or confirmation must prove at the provider."""

    second_factor: bool = False
    fresh: bool = False


@dataclass(frozen=True)
class Assurance:
    level: str
    auth_time: int | None
    delegated: bool
    # The second factor was demonstrably checked during this very flow.
    fresh_second_factor: bool = False
    # First factor age is known and recent enough to count as confirmation.
    confirmed_at: int | None = None

    def satisfies(self, requirement: Requirement) -> bool:
        if requirement.second_factor and self.level != AAL2:
            return False
        if not requirement.fresh:
            return True
        return self.fresh_second_factor if requirement.second_factor else self.confirmed_at is not None


def login_requirement(user) -> Requirement:
    """Evidence the provider must supply for ``user``; nothing while MFA stays local."""
    if not delegates_mfa(user):
        return Requirement()
    if privileged_account(user):
        return Requirement(second_factor=True, fresh=True)
    return Requirement(second_factor=mfa_required(user))


def confirmation_requirement(user) -> Requirement:
    """Evidence for a confirmation (step-up) through the provider."""
    return Requirement(second_factor=delegates_mfa(user) and mfa_required(user), fresh=True)


def _auth_time(claims, now):
    value = claims.get("auth_time")
    if isinstance(value, bool) or not isinstance(value, int | float) or value <= 0 or value > now + CLOCK_SKEW:
        return None
    return int(value)


def _claimed_level(claims, config):
    if config.effective_mfa_mode == config.MFAMode.PROVIDER_ACR:
        acr = claims.get("acr")
        if not isinstance(acr, str) or not acr:
            return AAL1
        return AAL2 if config.acr_mappings.filter(acr_value=acr, level=AAL2).exists() else AAL1
    if config.effective_mfa_mode == config.MFAMode.PROVIDER_AMR:
        methods = claims.get("amr") or []
        if isinstance(methods, str):
            methods = [methods]
        if isinstance(methods, list) and PROVIDER_MFA_METHODS & {str(method).lower() for method in methods}:
            return AAL2
    return AAL1


def from_claims(claims, config, *, started_at, requested_fresh) -> Assurance:
    """Read the evidence of a verified id_token for the flow started at ``started_at``."""
    now = int(time.time())
    auth_time = _auth_time(claims, now)
    delegated = config.delegates_mfa
    # Without auth_time nobody knows how old the provider's evidence is.
    level = _claimed_level(claims, config) if auth_time is not None else AAL1
    during_flow = auth_time is not None and auth_time >= started_at - FRESH_MAX_AGE
    # With acr levels a provider may report level 2 for a remembered factor after a
    # password-only login, unless max_age was requested. `amr` names the factors used.
    proves_factor = requested_fresh or config.effective_mfa_mode == config.MFAMode.PROVIDER_AMR
    return Assurance(
        level=level,
        auth_time=auth_time,
        delegated=delegated,
        fresh_second_factor=level == AAL2 and during_flow and proves_factor,
        confirmed_at=_confirmed_at(claims, auth_time, now, delegated),
    )


def _confirmed_at(claims, auth_time, now, delegated):
    if auth_time is not None:
        return min(auth_time, now) if now - auth_time <= mfa.step_up_max_age() else None
    # Some providers (e.g. Nextcloud) never send auth_time. With local MFA such a
    # login keeps counting as confirmation; otherwise those accounts could not
    # even enrol. A malformed value is not the same as a missing one.
    return now if not delegated and "auth_time" not in claims else None


def write_session(request, user, result: Assurance, *, sid=""):
    """Store the provider's evidence after login(); replaces any earlier evidence."""
    session = request.session
    for key in (mfa.MFA_VERIFIED_KEY, mfa.REAUTH_KEY, mfa.ASSURANCE_KEY):
        session.pop(key, None)
    session[mfa.ASSURANCE_KEY] = {"level": result.level, "source": "oidc"}
    if result.level == AAL2:
        mfa.mark_mfa_verified(request, source="oidc")
    # Accounts that owe a second factor are only confirmed by that factor.
    if result.fresh_second_factor:
        mfa.mark_reauthenticated(request)
    elif result.confirmed_at is not None and not login_requirement(user).second_factor:
        session[mfa.REAUTH_KEY] = result.confirmed_at
    UserSession.objects.filter(session_id=session.session_key).update(assurance_level=result.level)
    bind_provider_session(request, sid)


def bind_provider_session(request, sid):
    """Remember the provider's session id, so its logout ends this session too."""
    UserSession.objects.filter(session_id=request.session.session_key).update(
        oidc_sid=str(sid or "")[:255], ends_at=None
    )
