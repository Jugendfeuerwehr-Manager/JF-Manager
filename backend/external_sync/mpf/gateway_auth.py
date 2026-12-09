"""Gerätezuordnung am Connector-Gateway über das Client-Zertifikat (mTLS).

Zwei Betriebsarten:
* uvicorn terminiert TLS selbst (``--ssl-cert-reqs 2``) und reicht das Zertifikat über die
  ASGI-TLS-Extension weiter (siehe ``uvicorn_tls.ClientCertWSProtocol``).
* Ein Reverse-Proxy (Caddy mit ``client_auth require_and_verify``) prüft die Kette und setzt das
  Zertifikat als Base64-DER in einen Header. Nur aktiv, wenn ``CONNECTOR_CLIENT_CERT_HEADER`` gesetzt ist;
  der Gateway-Port darf dann ausschließlich vom Proxy erreichbar sein.

In beiden Fällen prüft die App zusätzlich Aussteller (eigene CA), Laufzeit und Sperrstatus.
"""

import base64
import logging

from asgiref.sync import sync_to_async
from cryptography import x509
from django.conf import settings
from django.utils import timezone

from external_sync.models import ConnectorDevice

from .pki import fingerprint, verify_issued_by_ca

logger = logging.getLogger(__name__)


def _cert_from_scope(scope):
    chain = (scope.get("extensions") or {}).get("tls", {}).get("client_cert_chain") or []
    if chain:
        try:
            return x509.load_pem_x509_certificate(chain[0].encode())
        except ValueError:
            return None
    header_name = getattr(settings, "CONNECTOR_CLIENT_CERT_HEADER", "")
    if not header_name:
        return None
    wanted = header_name.lower().encode()
    for key, value in scope.get("headers", []):
        if key == wanted and value:
            try:
                return x509.load_der_x509_certificate(base64.b64decode(value))
            except ValueError:
                return None
    return None


def _device_for_cert(cert):
    if cert is None or not verify_issued_by_ca(cert):
        return None
    device = (
        ConnectorDevice.objects.select_related("job")
        .filter(cert_fingerprint=fingerprint(cert), status=ConnectorDevice.Status.ACTIVE)
        .first()
    )
    if device is None or not device.job.enabled or device.cert_not_after <= timezone.now():
        return None
    return device


class ConnectorCertMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "websocket":
            device = await sync_to_async(_device_for_cert)(_cert_from_scope(scope))
            scope = dict(scope, connector_device_id=device.pk if device else None)
        return await self.app(scope, receive, send)
