"""Endpoints of the SSO setup assistant (#77): trial login, its report, setup status."""

import logging

import requests
from rest_framework.permissions import BasePermission, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from users import mfa
from users.models import CustomUser
from users.services import oidc_flow, oidc_tokens, oidc_trial
from users.step_up import RecentReauthentication

logger = logging.getLogger("users.oidc_views")


class MayConfigureOIDC(BasePermission):
    """Organisation-wide right only; a department role does not count."""

    message = "Keine Berechtigung für OIDC-Einstellungen."

    def has_permission(self, request, view):
        return oidc_trial.may_configure(request.user)


class OIDCTrialStartView(APIView):
    """
    POST /api/v1/auth/oidc/test-login/start/

    Without a body: plain trial login with the stored connection. With
    ``mfa_mode``, ``step_up_acr`` and ``acr_mappings``: check whether the provider
    proves a fresh second factor with these settings, before they are saved.
    Works while SSO is still switched off.
    """

    # Step-up last: without the right there is nothing to confirm.
    permission_classes = [IsAuthenticated, MayConfigureOIDC, RecentReauthentication]

    def post(self, request):
        from settings_manager.models import OIDCConfig

        config = OIDCConfig.get_or_create_default()
        if not (config.issuer_url and config.client_id):
            return Response({"detail": "Zuerst die Verbindung speichern."}, status=400)
        candidate = self._candidate(request, config)
        checks_factor = candidate.delegates_mfa
        oidc_trial.discard_report(request.session)
        try:
            # The provider was probably changed just now; do not use an old copy.
            oidc_tokens.discovery_document(config.issuer_url, reload=True)
            url = oidc_flow.start(
                request._request,
                candidate,
                next_path="/",
                requirement=oidc_trial.FACTOR_REQUIREMENT if checks_factor else None,
                trial=self._trial(request.user, candidate),
            )
        except oidc_tokens.OIDCProviderError as exc:
            logger.warning("OIDC trial: request refused: %s", exc)
            return Response(
                {"detail": "Der Anmeldedienst lehnt die Anfrage ab. Bitte Client ID und Client Secret prüfen."},
                status=400,
            )
        except (requests.RequestException, ValueError) as exc:
            logger.warning("OIDC trial: provider unusable: %s", type(exc).__name__)
            return Response({"detail": "Der Anmeldedienst ist nicht erreichbar oder falsch eingerichtet."}, status=400)
        return Response({"authorization_url": url})

    @staticmethod
    def _candidate(request, config):
        from settings_manager.api.serializers import OIDCSettingsSerializer

        names = ("mfa_mode", "step_up_acr", "acr_mappings")
        # Same rules as saving, including the release on the host.
        serializer = OIDCSettingsSerializer(data={name: request.data[name] for name in names if name in request.data})
        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data
        return oidc_trial.CandidateConfig(
            stored=config,
            mfa_mode=values.get("mfa_mode", config.MFAMode.LOCAL.value),
            step_up_acr=values.get("step_up_acr", ""),
            acr_mappings=tuple(dict(item) for item in values.get("acr_mappings", [])),
        )

    @staticmethod
    def _trial(user, candidate):
        return {
            "user": user.pk,
            "mfa_mode": candidate.mfa_mode,
            "step_up_acr": candidate.step_up_acr,
            "acr_mappings": list(candidate.acr_mappings),
        }


class OIDCTrialReportView(APIView):
    """
    POST /api/v1/auth/oidc/test-login/report/

    Returns the report of the last trial login of this session and deletes it;
    ``{"status": "pending"}`` while there is none.
    """

    permission_classes = [IsAuthenticated, MayConfigureOIDC]

    def post(self, request):
        report = oidc_trial.take_report(request.session)
        response = Response({"status": "pending"} if report is None else {"status": "done", "report": report})
        response["Cache-Control"] = "no-store"
        return response


class OIDCSetupStatusView(APIView):
    """
    GET /api/v1/auth/oidc/setup-status/

    What the assistant has to check on this installation before SSO is enabled.
    """

    permission_classes = [IsAuthenticated, MayConfigureOIDC]

    def get(self, request):
        from django.conf import settings

        admins = CustomUser.objects.filter(is_superuser=True, is_active=True, auth_source=CustomUser.AuthSource.LOCAL)
        return Response(
            {
                "emergency_admin": any(admin.has_usable_password() and mfa.has_mfa(admin) for admin in admins),
                "superuser_from_claim": settings.OIDC_SUPERUSER_FROM_CLAIM,
            }
        )
