from pathlib import Path

from django.core.management.base import BaseCommand

from external_sync.mp_feuer.pki import issue_server_certificate


class Command(BaseCommand):
    help = (
        "Erzeugt ein Serverzertifikat für das Connector-Gateway (uvicorn mit mTLS, ohne Reverse-Proxy) "
        "und legt server.key, server.pem und ca.pem im Zielverzeichnis ab."
    )

    def add_arguments(self, parser):
        parser.add_argument("--host", action="append", dest="hosts", help="DNS-Name oder IP (mehrfach möglich)")
        parser.add_argument("--out", required=True, help="Zielverzeichnis")

    def handle(self, *args, **options):
        hosts = options["hosts"] or ["localhost", "127.0.0.1"]
        out = Path(options["out"])
        out.mkdir(parents=True, exist_ok=True)
        key_pem, cert_pem, ca = issue_server_certificate(hosts)
        (out / "server.key").write_bytes(key_pem)
        (out / "server.pem").write_bytes(cert_pem)
        (out / "ca.pem").write_text(ca.cert_pem)
        self.stdout.write(f"Gateway-Zertifikat für {', '.join(hosts)} in {out} abgelegt.")
