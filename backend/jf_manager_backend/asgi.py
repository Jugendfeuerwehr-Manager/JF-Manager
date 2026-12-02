"""ASGI-Einstieg nur für das Connector-Gateway (/ws/connector/).

Die normale Anwendung läuft weiter über uwsgi (WSGI); dieser Prozess beantwortet HTTP mit 404.
"""

import os

from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "jf_manager_backend.settings")
get_asgi_application()  # initialisiert Django vor den Imports unten

from channels.routing import ProtocolTypeRouter, URLRouter  # noqa: E402
from django.urls import path  # noqa: E402

from external_sync.mp_feuer.consumer import ConnectorConsumer  # noqa: E402
from external_sync.mp_feuer.gateway_auth import ConnectorCertMiddleware  # noqa: E402


async def _http_not_found(scope, receive, send):
    if scope["type"] == "lifespan":
        while True:
            message = await receive()
            if message["type"] == "lifespan.startup":
                await send({"type": "lifespan.startup.complete"})
            elif message["type"] == "lifespan.shutdown":
                await send({"type": "lifespan.shutdown.complete"})
                return
    await send({"type": "http.response.start", "status": 404, "headers": [(b"content-type", b"text/plain")]})
    await send({"type": "http.response.body", "body": b"Not found"})


application = ProtocolTypeRouter(
    {
        "http": _http_not_found,
        "lifespan": _http_not_found,
        "websocket": ConnectorCertMiddleware(URLRouter([path("ws/connector/", ConnectorConsumer.as_asgi())])),
    }
)
