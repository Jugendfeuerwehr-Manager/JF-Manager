"""
OIDC authentication views for JF-Manager.

Authorization Code Flow with PKCE (S256). The flow is bound to the browser
session that started it and can be completed exactly once. On success the
backend creates the normal Django session (with the same MFA rules as local
login); the browser never receives provider or application tokens.

Flow:
  1. GET /api/v1/auth/oidc/public-config/ → { enabled, provider_name, hide_local_login }
  2. GET /api/v1/auth/oidc/login/?next=/dashboard → { authorization_url }
     State, nonce, PKCE verifier and the relative return path are stored in the
     caller's session.
  3. IdP redirects to GET /api/v1/auth/oidc/callback/?code=...&state=...
     → state checked against the session, code exchanged with the verifier,
       id_token verified, session established or MFA step started
     → redirect to {FRONTEND_URL}/auth/oidc/callback?result=...&next=...

If the provider supplies the second factor and its evidence is too weak for the
account, step 3 sends the browser back to the provider exactly once with the
required level. ``login/?confirm=1`` asks a signed-in SSO account for a fresh
confirmation; it never changes who is signed in. With ``popup=1`` it ends on a
page that reports to the main window and closes itself.

Trial logins of the setup assistant (oidc_trial_views) use the same callback, so
the provider needs only one redirect URI. They end in ``_trial`` and never reach
the login.
"""

import logging
from urllib.parse import urlencode

import requests
from django.conf import settings
from django.http import HttpResponse, HttpResponseRedirect
from django.views import View
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from users.mfa import has_mfa
from users.mfa_policy import delegates_mfa
from users.services import assurance, oidc_checks, oidc_flow, oidc_tokens, oidc_trial
from users.session_auth import SessionAuthentication

logger = logging.getLogger("users.oidc_views")
security_log = logging.getLogger("security.oidc")

# Fixed error codes for the frontend; no exception texts or personal data in URLs.
ERROR_MESSAGES = {
    "provider_error": "Der Identity Provider hat die Anmeldung abgebrochen.",
    "invalid_response": "Ungültige Antwort des Identity Providers.",
    "expired": "Die Anmeldung ist abgelaufen. Bitte erneut anmelden.",
    "disabled": "SSO ist deaktiviert.",
    "unavailable": "Der Identity Provider ist nicht erreichbar.",
    "verification_failed": "Die Anmeldung konnte nicht bestätigt werden.",
    "account_rejected": "Für dieses Konto ist keine Anmeldung möglich.",
    "assurance_insufficient": "Der Identity Provider hat den nötigen zweiten Faktor nicht bestätigt.",
    "account_mismatch": "Die Bestätigung gehört zu einem anderen Konto.",
}


def safe_next(value):
    """Allow only same-origin relative paths as post-login target."""
    value = str(value or "/")
    if not value.startswith("/") or value.startswith("//") or "\\" in value or any(ord(ch) < 32 for ch in value):
        return "/"
    return value


def _get_oidc_config():
    from settings_manager.models import OIDCConfig

    return OIDCConfig.get_or_create_default()


# ---------------------------------------------------------------------------
# Public config endpoint (no auth required — called by login page)
# ---------------------------------------------------------------------------


class OIDCPublicConfigView(APIView):
    """
    GET /api/v1/auth/oidc/public-config/

    Returns the minimum OIDC configuration that the frontend needs to decide
    whether to show the SSO button and/or hide local login.
    Does NOT return any secrets.
    """

    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        # Public fields only; the client secret is not even decrypted here.
        from settings_manager.models import OIDCConfig

        config = OIDCConfig.objects.filter(pk=1).only("enabled", "provider_name", "hide_local_login").first()
        if config is None:
            return Response({"enabled": False, "provider_name": "SSO", "hide_local_login": False})
        return Response(
            {
                "enabled": config.enabled,
                "provider_name": config.provider_name,
                "hide_local_login": config.hide_local_login,
            }
        )


# ---------------------------------------------------------------------------
# OIDC login initiation (generates authorization URL)
# ---------------------------------------------------------------------------


class OIDCLoginView(APIView):
    """
    GET /api/v1/auth/oidc/login/?next=/dashboard[&confirm=1[&popup=1]]

    Builds the authorization URL with fresh state, nonce and PKCE challenge.
    The secrets stay in this browser's session; a new login replaces any
    unfinished one. With ``confirm=1`` a signed-in SSO account has to
    authenticate again at the provider (step-up).

    Returns: { authorization_url: "https://provider/authorize?..." }
    """

    permission_classes = [AllowAny]
    # Reads who is signed in for ``confirm``; anonymous logins stay possible.
    authentication_classes = [SessionAuthentication]

    def get(self, request):
        config = _get_oidc_config()
        if not config.enabled:
            return Response(
                {"detail": "OIDC ist nicht aktiviert."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        user = request.user
        confirm = request.GET.get("confirm") == "1" and user.is_authenticated
        if confirm and not self._confirms_at_provider(user):
            return Response(
                {"detail": "Dieses Konto bestätigt Aktionen in JF-Manager.", "code": "local_confirmation_required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            url = oidc_flow.start(
                request._request,
                config,
                next_path=safe_next(request.GET.get("next")),
                requirement=assurance.confirmation_requirement(user) if confirm else None,
                confirm_user=user if confirm else None,
                popup=confirm and request.GET.get("popup") == "1",
            )
        except (requests.RequestException, ValueError, oidc_tokens.OIDCProviderError) as exc:
            logger.error("OIDC: provider configuration unusable: %s", exc)
            return Response(
                {"detail": "OIDC Provider nicht erreichbar. Bitte versuche es später erneut."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        return Response({"authorization_url": url})

    @staticmethod
    def _confirms_at_provider(user):
        if user.auth_source != user.AuthSource.OIDC:
            return False
        # With local MFA an existing authenticator is the stronger confirmation.
        return delegates_mfa(user) or not has_mfa(user)


# ---------------------------------------------------------------------------
# OIDC callback (handles IdP redirect, establishes the Django session)
# ---------------------------------------------------------------------------


class OIDCCallbackView(View):
    """
    GET /api/v1/auth/oidc/callback/?code=...&state=...

    Plain Django view: the browser arrives via redirect from the IdP and is
    redirected to the frontend afterwards.
    """

    def get(self, request):
        if oidc_flow.is_trial(request.session, request.GET.get("state")):
            return self._trial(request)
        flow = oidc_flow.consume(request.session, request.GET.get("state"))
        popup = bool(flow and flow.get("popup"))

        if "error" in request.GET:
            logger.warning("OIDC: IdP returned error %r", request.GET.get("error", "")[:64])
            return self._redirect_error("provider_error", popup=popup)

        code = request.GET.get("code")
        if not code or not request.GET.get("state"):
            return self._redirect_error("invalid_response", popup=popup)
        if flow is None:
            logger.warning("OIDC callback: unknown, foreign, expired or reused state")
            return self._redirect_error("expired")

        config = _get_oidc_config()
        if not config.enabled:
            return self._redirect_error("disabled", popup=popup)

        claims, error = self._redeem(request, config, flow, code)
        if error:
            return self._redirect_error("unavailable" if error == "client_rejected" else error, popup=popup)
        result = assurance.from_claims(
            claims, config, started_at=flow["started_at"], requested_fresh=bool(flow.get("fresh"))
        )
        if flow.get("confirm_user"):
            return self._confirm(request, flow, claims, result)
        return self._login(request, config, flow, claims, result)

    @staticmethod
    def _redeem(request, config, flow, code):
        """Exchange the code; returns (claims, error code)."""
        try:
            discovery = oidc_tokens.discovery_document(config.issuer_url)
            id_token = oidc_tokens.exchange_code(
                discovery,
                config,
                code=code,
                verifier=flow["verifier"],
                redirect_uri=request.build_absolute_uri(oidc_flow.CALLBACK_PATH),
            )
        except (requests.RequestException, ValueError) as exc:
            logger.error("OIDC callback: token exchange failed: %s", type(exc).__name__)
            answer = getattr(exc, "response", None)
            # RFC 6749, 5.2: wrong client credentials or a refused code.
            refused = answer is not None and answer.status_code in (400, 401)
            return None, "client_rejected" if refused else "unavailable"
        if not id_token:
            logger.error("OIDC callback: no id_token in token response")
            return None, "invalid_response"
        try:
            return oidc_tokens.verify_id_token(id_token, discovery, config, flow["nonce"]), None
        except Exception as exc:
            logger.warning("OIDC callback: id_token verification failed: %s", type(exc).__name__)
            return None, "verification_failed"

    def _trial(self, request):
        """Setup assistant: only write a report; no login, no account, no roles."""
        flow = oidc_flow.consume(request.session, request.GET.get("state"), key=oidc_flow.TRIAL_FLOW_KEY)
        user = request.user
        if not oidc_trial.may_configure(user) or (flow and user.pk != flow["trial"]["user"]):
            return self._redirect(page="test/done", error="expired")
        report = self._trial_report(request, flow)
        oidc_trial.store_report(request.session, report)
        security_log.info("oidc_trial_login actor=%s result=%s", user.pk, report.get("error", "ok"))
        return self._redirect(page="test/done", **({} if report["ok"] else {"error": report["error"]}))

    def _trial_report(self, request, flow):
        if flow is None:
            return oidc_trial.failure("expired")
        if "error" in request.GET:
            return oidc_trial.failure("provider_error", request.GET["error"])
        code = request.GET.get("code")
        if not code:
            return oidc_trial.failure("invalid_response")
        trial = flow["trial"]
        config = oidc_trial.CandidateConfig(
            stored=_get_oidc_config(),
            mfa_mode=trial["mfa_mode"],
            step_up_acr=trial["step_up_acr"],
            acr_mappings=tuple(trial["acr_mappings"]),
        )
        claims, error = self._redeem(request, config, flow, code)
        if error:
            return oidc_trial.failure(error)
        user = request.user
        # authentik replaces its session on every new authentication; keep an SSO
        # account signed in that tests with itself.
        if (str(claims["iss"]).rstrip("/"), claims["sub"]) == (user.oidc_issuer, user.oidc_subject):
            assurance.bind_provider_session(request, claims.get("sid"))
        report = oidc_trial.build_report(claims, config)
        result = assurance.from_claims(
            claims, config, started_at=flow["started_at"], requested_fresh=bool(flow.get("fresh"))
        )
        repeated = oidc_trial.note_authentication(request.session, claims, result)
        if config.delegates_mfa:
            report["factor"] = oidc_trial.check_factor(request.session, claims, result, config, repeated=repeated)
        return report

    def _confirm(self, request, flow, claims, result):
        """Step-up: only the time stamps of the running session change."""
        user = request.user
        popup = bool(flow.get("popup"))
        if not user.is_authenticated or user.pk != flow["confirm_user"]:
            return self._redirect_error("expired", popup=popup)
        bound = (user.oidc_issuer, user.oidc_subject)
        if not all(bound) or (str(claims.get("iss", "")).rstrip("/"), claims.get("sub")) != bound:
            logger.warning("OIDC: confirmation of user id %s with another provider account", user.pk)
            return self._redirect_error("account_mismatch", popup=popup)
        if not result.satisfies(assurance.confirmation_requirement(user)):
            logger.warning("OIDC: confirmation of user id %s lacks fresh evidence", user.pk)
            return self._redirect_error("assurance_insufficient", popup=popup)
        assurance.write_session(request, user, result, sid=claims.get("sid"))
        return self._redirect(popup=popup, result="ok", confirmed="1", next=flow["next"])

    def _login(self, request, config, flow, claims, result):
        try:
            from users.oidc_backend import JFManagerOIDCBackend

            backend = JFManagerOIDCBackend()
            # authenticate() reads the verified claims instead of re-exchanging the code.
            request._oidc_claims = claims
            user = backend.authenticate(request)
        except Exception as exc:
            logger.warning("OIDC callback: account rejected: %s", type(exc).__name__)
            return self._redirect_error("account_rejected")

        if user is None or not user.is_active:
            return self._redirect_error("account_rejected")

        # Which level the account needs is known only now.
        requirement = assurance.login_requirement(user)
        if not result.satisfies(requirement):
            return self._escalate(request, config, flow, user, requirement)

        from users.session_views import begin_login

        user.backend = "users.oidc_backend.JFManagerOIDCBackend"
        begin_login(request, user, provider_result=result, sid=claims.get("sid"))
        logger.info("OIDC: user id %s authenticated via provider", user.pk)
        outcome = "ok" if request.user.is_authenticated else "mfa_required"
        return self._redirect(result=outcome, next=flow["next"])

    def _escalate(self, request, config, flow, user, requirement):
        """Ask the provider once more, now for the level this account needs."""
        if flow.get("escalated"):
            logger.warning("OIDC: user id %s did not reach the required level", user.pk)
            return self._redirect_error("assurance_insufficient")
        try:
            url = oidc_flow.start(request, config, next_path=flow["next"], requirement=requirement, escalated=True)
        except (requests.RequestException, ValueError, oidc_tokens.OIDCProviderError) as exc:
            logger.error("OIDC callback: second request failed: %s", type(exc).__name__)
            return self._redirect_error("unavailable")
        response = HttpResponseRedirect(url)
        response["Cache-Control"] = "no-store"
        return response

    @staticmethod
    def _redirect(*, popup=False, page=None, **params) -> HttpResponse:
        frontend_url = getattr(settings, "FRONTEND_URL", "http://localhost:5173").rstrip("/")
        response = HttpResponse(status=302)
        page = page or ("step-up/done" if popup else "callback")
        response["Location"] = f"{frontend_url}/auth/oidc/{page}?{urlencode(params)}"
        response["Cache-Control"] = "no-store"
        return response

    @classmethod
    def _redirect_error(cls, error_code: str, *, popup=False) -> HttpResponse:
        assert error_code in ERROR_MESSAGES
        return cls._redirect(popup=popup, error=error_code)


# ---------------------------------------------------------------------------
# Discovery test (settings UI helper — requires change_oidc_settings)
# ---------------------------------------------------------------------------


class OIDCTestDiscoveryView(APIView):
    """
    POST /api/v1/auth/oidc/test-discovery/
    Body: { "issuer_url": "https://..." }

    Tests whether the OIDC Discovery Document can be fetched from the given
    issuer URL. Returns the discovery data, what it means for JF-Manager
    (``checks``) or an error description.
    Requires change_oidc_settings or change_all_settings permission.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request):
        if not (
            request.user.has_perm("settings_manager.change_oidc_settings")
            or request.user.has_perm("settings_manager.change_all_settings")
        ):
            return Response(
                {"detail": "Keine Berechtigung."},
                status=status.HTTP_403_FORBIDDEN,
            )

        issuer_url = request.data.get("issuer_url", "").strip()
        if not issuer_url:
            return Response(
                {"detail": "issuer_url fehlt."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            discovery = oidc_tokens.fetch_discovery_document(issuer_url)
            if not isinstance(discovery, dict):
                raise ValueError("Die Antwort ist kein Discovery-Dokument.")
        except (requests.RequestException, ValueError) as exc:
            logger.warning("OIDC test-discovery: failed for '%s': %s", issuer_url, exc)
            return Response(
                {
                    "ok": False,
                    "detail": f"Discovery-Dokument konnte nicht abgerufen werden: {exc}",
                },
                status=status.HTTP_200_OK,
            )

        logger.info("OIDC test-discovery: success for '%s'", issuer_url)
        return Response(
            {
                "ok": True,
                "issuer": discovery.get("issuer"),
                "authorization_endpoint": discovery.get("authorization_endpoint"),
                "token_endpoint": discovery.get("token_endpoint"),
                "userinfo_endpoint": discovery.get("userinfo_endpoint"),
                "jwks_uri": discovery.get("jwks_uri"),
                "scopes_supported": discovery.get("scopes_supported", []),
                "claims_supported": discovery.get("claims_supported", []),
                "acr_values_supported": discovery.get("acr_values_supported", []),
                "checks": oidc_checks.provider_checks(discovery, issuer_url),
            }
        )
