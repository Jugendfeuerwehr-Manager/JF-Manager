"""uvicorn-WebSocket-Protokoll, das das geprüfte Client-Zertifikat als ASGI-TLS-Extension weitergibt.

Start: ``uvicorn jf_manager_backend.asgi:application --ws external_sync.mp_feuer.uvicorn_tls:ClientCertWSProtocol
--ssl-ca-certs <ca.pem> --ssl-cert-reqs 2 ...`` (``2`` = ``ssl.CERT_REQUIRED``: Kette prüft bereits TLS).
"""

import ssl

from uvicorn.protocols.websockets.wsproto_impl import WSProtocol


class ClientCertWSProtocol(WSProtocol):
    def connection_made(self, transport):
        super().connection_made(transport)
        self._client_cert_pem = None
        ssl_object = transport.get_extra_info("ssl_object")
        if ssl_object is None:
            return
        der = ssl_object.getpeercert(binary_form=True)
        if der:
            self._client_cert_pem = ssl.DER_cert_to_PEM_cert(der)

    def handle_connect(self, event):
        super().handle_connect(event)
        # Der ASGI-Task läuft erst im nächsten Schleifendurchlauf; der Scope kann hier noch ergänzt werden.
        if self._client_cert_pem:
            self.scope["extensions"]["tls"] = {
                "server_cert": None,
                "client_cert_chain": [self._client_cert_pem],
                "client_cert_name": None,
                "client_cert_error": None,
                "tls_version": None,
                "cipher_suite": None,
            }
