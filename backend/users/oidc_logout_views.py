"""Back-channel logout: the identity provider ends sessions in JF-Manager."""

import logging

import jwt as pyjwt
import requests
from rest_framework import status
from rest_framework.parsers import FormParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from settings_manager.models import OIDCConfig
from users.auth_security import RejectedLogoutThrottle
from users.services import oidc_logout, oidc_tokens

logger = logging.getLogger("security.oidc")


class OIDCBackchannelLogoutView(APIView):
    """
    POST /api/v1/auth/oidc/backchannel-logout/ (form field ``logout_token``)

    Called by the provider's server, never by a browser: there is no session and
    no CSRF token. The signature of the token is the proof of origin, and the
    only possible effect is that sessions end. The answer never says why a token
    was refused or whether a session existed.
    """

    # Origin is proven by the signed token, see above.
    authentication_classes = []
    permission_classes = [AllowAny]
    parser_classes = [FormParser]

    def get_throttles(self):
        self.rejected_throttle = RejectedLogoutThrottle()
        return [self.rejected_throttle]

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response["Cache-Control"] = "no-store"
        return response

    def post(self, request):
        config = OIDCConfig.get_or_create_default()
        if not config.enabled:
            return self._reject("disabled")
        try:
            discovery = oidc_tokens.discovery_document(config.issuer_url)
            claims = oidc_tokens.verify_logout_token(request.data.get("logout_token") or "", discovery, config)
        except (pyjwt.PyJWTError, requests.RequestException, oidc_tokens.OIDCProviderError, ValueError) as exc:
            return self._reject(type(exc).__name__)
        ended = oidc_logout.apply_logout(claims)
        if ended is None:
            return self._reject("replay")
        logger.info("oidc_backchannel_logout by=%s sessions=%s", "sid" if "sid" in claims else "sub", ended)
        return Response(status=status.HTTP_200_OK)

    def _reject(self, reason):
        self.rejected_throttle.count()
        logger.warning("oidc_backchannel_logout_rejected reason=%s", reason)
        return Response({"error": "invalid_request"}, status=status.HTTP_400_BAD_REQUEST)
