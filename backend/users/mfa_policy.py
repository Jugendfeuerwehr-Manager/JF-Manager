"""Who must use MFA, and enforcement for every session-based request.

MFA is mandatory for superusers, staff (Django admin), accounts with
administrative rights and delegating leadership roles ("privileged"), and -
unless MFA_REQUIRED_FOR_MEMBER_DATA is off - for every account that can read
member data (minors' personal data, DSGVO Art. 32). Everyone else may opt in.
Only privileged accounts get the short session profile.

SSO accounts may get their second factor from the identity provider
(OIDCConfig.mfa_mode, unlocked on the host). Their local factors are then
ignored, never deleted. In every case the second factor has to be repeated in
a running session once it is older than ``mfa_reverify_seconds``.
"""

import time

from django.conf import settings
from django.contrib.auth import logout
from django.contrib.auth.models import Permission
from django.http import HttpResponseRedirect, JsonResponse

from users.mfa import ASSURANCE_KEY, MFA_VERIFIED_KEY, has_mfa

# Rights that manage accounts, roles, departments or security-relevant settings.
PRIVILEGED_PERMISSIONS = frozenset(
    {
        "users.add_customuser",
        "users.change_customuser",
        "auth.add_group",
        "auth.change_group",
        "departments.can_assign_roles",
        "departments.can_delegate_roles",
        "departments.can_delegate_department_leadership",
        "departments.add_userdepartmentrole",
        "departments.change_userdepartmentrole",
        "departments.add_roletemplate",
        "departments.change_roletemplate",
        "departments.add_department",
        "departments.change_department",
        "departments.can_manage_all_departments",
        "settings_manager.change_all_settings",
        "settings_manager.change_general_settings",
        "settings_manager.change_email_settings",
        "settings_manager.change_ldap_settings",
        "settings_manager.change_oidc_settings",
    }
)
# Leadership roles that may assign roles to other people (ROLE-02).
DELEGATING_ROLE_KEYS = frozenset({"youth_director", "department_youth_director", "system_administrator"})

POLICY_KEY = "_mfa_policy"
POLICY_RECHECK_SECONDS = 60
# Reachable without MFA so a privileged account can enrol and sign out.
ENROLMENT_PATHS = frozenset(
    {
        "/api/v1/auth/session/",
        "/api/v1/auth/session/logout/",
        "/api/v1/auth/reauthenticate/",
        "/api/v1/auth/mfa/",
        "/api/v1/auth/mfa/setup/",
        "/api/v1/auth/mfa/confirm/",
        "/api/v1/auth/mfa/passkeys/register/begin/",
        "/api/v1/auth/mfa/passkeys/register/finish/",
        "/api/v1/users/me/",
        # SSO accounts confirm at the provider before they enrol.
        "/api/v1/auth/oidc/public-config/",
        "/api/v1/auth/oidc/login/",
        "/api/v1/auth/oidc/callback/",
        # Anonymous browser reports; carry no account data.
        "/api/v1/security/csp-report/",
    }
)
# Reachable while the second factor has to be repeated: status, sign-out and the
# confirmation itself, locally or through the identity provider.
REVERIFY_PATHS = frozenset(
    {
        "/api/v1/auth/session/",
        "/api/v1/auth/session/logout/",
        "/api/v1/auth/reauthenticate/",
        "/api/v1/auth/reauthenticate/passkey-options/",
        "/api/v1/auth/oidc/public-config/",
        "/api/v1/auth/oidc/login/",
        "/api/v1/auth/oidc/callback/",
        "/api/v1/security/csp-report/",
    }
)
# Own account data the interface needs to show the confirmation.
REVERIFY_READ_PATHS = frozenset({"/api/v1/auth/mfa/", "/api/v1/users/me/"})
# Lower bound of mfa_reverify_seconds: younger evidence needs no policy lookup.
REVERIFY_MINIMUM_SECONDS = 86400
REVERIFY_CODE = "mfa_reverification_required"


def _role_groups(user):
    from django.contrib.auth.models import Group

    return Group.objects.filter(department_assignments__user=user)


MEMBER_DATA_PERMISSION = ("members", "view_member")


def reads_member_data(user):
    if not user or not user.is_authenticated:
        return False
    app, codename = MEMBER_DATA_PERMISSION
    if user.has_perm(f"{app}.{codename}"):
        return True
    return roles_read_member_data(_role_groups(user))


def roles_read_member_data(groups):
    """At least one of these roles (a Group queryset) shows member data."""
    app, codename = MEMBER_DATA_PERMISSION
    return Permission.objects.filter(group__in=groups, content_type__app_label=app, codename=codename).exists()


def roles_grant_privileges(groups):
    """At least one of these roles (a Group queryset) makes an account privileged."""
    scoped = Permission.objects.filter(group__in=groups).values_list("content_type__app_label", "codename")
    if PRIVILEGED_PERMISSIONS & {f"{app}.{codename}" for app, codename in scoped}:
        return True
    return groups.filter(role_template__key__in=DELEGATING_ROLE_KEYS).exists()


def mfa_required(user):
    """A second factor is mandatory (enrolment is enforced)."""
    if privileged_account(user):
        return True
    return getattr(settings, "MFA_REQUIRED_FOR_MEMBER_DATA", True) and reads_member_data(user)


def privileged_account(user):
    """Administrative and leadership accounts: short sessions, console-only MFA reset."""
    if not user or not user.is_authenticated:
        return False
    if user.is_superuser or user.is_staff:
        return True
    if PRIVILEGED_PERMISSIONS & user.get_all_permissions():
        return True
    if roles_grant_privileges(_role_groups(user)):
        return True
    return user.groups.filter(role_template__key__in=DELEGATING_ROLE_KEYS).exists()


def delegates_mfa(user):
    """The identity provider supplies the second factor of this SSO account."""
    if not settings.OIDC_ALLOW_MFA_DELEGATION or getattr(user, "auth_source", None) != "oidc":
        return False
    from settings_manager.models import OIDCConfig

    config = OIDCConfig.objects.defer("client_secret").order_by("id").first()
    return config is not None and config.delegates_mfa


def mfa_state(user):
    """What an unverified session of ``user`` still owes.

    'provider': second factor from the identity provider, 'verify': the user's own
    authenticator, 'enrol': one is mandatory but missing, None: nothing.
    """
    if delegates_mfa(user):
        return "provider" if mfa_required(user) else None
    if has_mfa(user):
        return "verify"
    if mfa_required(user):
        return "enrol"
    return None


def is_mfa_verified(session):
    return session.get(MFA_VERIFIED_KEY) is not None


class MFAPolicyMiddleware:
    """Block sessions that owe a second factor or whose second factor is too old."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.enforce(request)
        return response if response is not None else self.get_response(request)

    def enforce(self, request):
        session = getattr(request, "session", None)
        user = getattr(request, "user", None)
        if session is None or user is None or not user.is_authenticated:
            return None
        if is_mfa_verified(session):
            if self._evidence_accepted(session, user):
                return self._enforce_age(request)
            # From here on the session status reports the missing factor as well.
            del session[MFA_VERIFIED_KEY]
        state = self._state(session, user)
        if state is None:
            return None
        if state == "provider":
            return self._reverification(request)
        if state == "verify":
            # A login that skipped the second factor (old session, admin form).
            logout(request)
            return None
        if request.path in ENROLMENT_PATHS:
            return None
        if request.path.startswith("/api/"):
            return JsonResponse(
                {"detail": "Für dieses Konto muss zuerst MFA eingerichtet werden.", "code": "mfa_setup_required"},
                status=403,
            )
        return HttpResponseRedirect(f"{settings.FRONTEND_URL.rstrip('/')}/profile?mfa=setup")

    @staticmethod
    def _state(session, user):
        now = int(time.time())
        cached = session.get(POLICY_KEY)
        if cached and now - cached["checked_at"] < POLICY_RECHECK_SECONDS:
            return cached["state"]
        state = mfa_state(user)
        session[POLICY_KEY] = {"state": state, "checked_at": now}
        return state

    def _evidence_accepted(self, session, user):
        """Provider evidence ends with the delegation; local evidence always counts."""
        source = (session.get(ASSURANCE_KEY) or {}).get("source")
        if source == "local" or user.auth_source != user.AuthSource.OIDC:
            return True
        state = self._state(session, user)
        if source is None:
            # Session from before this release: only an account without any own
            # factor can owe its evidence to the provider.
            return state != "enrol"
        return state not in ("verify", "enrol")

    def _enforce_age(self, request):
        age = time.time() - request.session[MFA_VERIFIED_KEY]
        if age < REVERIFY_MINIMUM_SECONDS:
            return None
        from settings_manager.runtime_policy import effective_policy

        if age <= effective_policy()["mfa_reverify_seconds"]:
            return None
        # Accounts that owe nothing (any more) are not asked again.
        if self._state(request.session, request.user) not in ("provider", "verify"):
            return None
        return self._reverification(request)

    @staticmethod
    def _reverification(request):
        if request.path in REVERIFY_PATHS or (request.method == "GET" and request.path in REVERIFY_READ_PATHS):
            return None
        if request.path.startswith("/api/"):
            return JsonResponse(
                {"detail": "Bitte bestätige den zweiten Faktor erneut.", "code": REVERIFY_CODE}, status=403
            )
        return HttpResponseRedirect(f"{settings.FRONTEND_URL.rstrip('/')}/")
