"""Kleine Connector-CA: stellt Gerätezertifikate (Client-Auth) und das Gateway-Serverzertifikat aus.

Der CA-Schlüssel liegt in ``settings.CONNECTOR_CA_DIR`` (nur für den Dienstbenutzer lesbar halten).
"""

import datetime
import ipaddress
import uuid
from dataclasses import dataclass
from pathlib import Path

from cryptography import x509
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID
from django.conf import settings

DEVICE_CERT_DAYS = 730
CA_CERT_DAYS = 3650
CA_COMMON_NAME = "JF-Manager Connector CA"


class PkiError(Exception):
    pass


@dataclass
class CertificateAuthority:
    key: ec.EllipticCurvePrivateKey
    cert: x509.Certificate

    @property
    def cert_pem(self):
        return self.cert.public_bytes(serialization.Encoding.PEM).decode()


def _ca_dir():
    return Path(getattr(settings, "CONNECTOR_CA_DIR", Path(settings.BASE_DIR) / "connector_ca"))


def _now():
    return datetime.datetime.now(datetime.UTC)


def load_or_create_ca():
    directory = _ca_dir()
    key_path, cert_path = directory / "ca.key", directory / "ca.pem"
    if key_path.exists() and cert_path.exists():
        key = serialization.load_pem_private_key(key_path.read_bytes(), password=None)
        cert = x509.load_pem_x509_certificate(cert_path.read_bytes())
        return CertificateAuthority(key=key, cert=cert)
    directory.mkdir(parents=True, exist_ok=True)
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, CA_COMMON_NAME)])
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(_now() - datetime.timedelta(minutes=5))
        .not_valid_after(_now() + datetime.timedelta(days=CA_CERT_DAYS))
        .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
        .add_extension(
            x509.KeyUsage(
                digital_signature=True,
                key_cert_sign=True,
                crl_sign=True,
                content_commitment=False,
                key_encipherment=False,
                data_encipherment=False,
                key_agreement=False,
                encipher_only=False,
                decipher_only=False,
            ),
            critical=True,
        )
        .sign(key, hashes.SHA256())
    )
    key_path.write_bytes(
        key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
    )
    cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    return CertificateAuthority(key=key, cert=cert)


def fingerprint(cert):
    return cert.fingerprint(hashes.SHA256()).hex()


def sign_device_csr(csr_pem):
    """Signiert den CSR eines Connectors. Der Gerätename wird vom Server gesetzt, nicht aus dem CSR übernommen."""
    try:
        csr = x509.load_pem_x509_csr(csr_pem.encode() if isinstance(csr_pem, str) else csr_pem)
    except ValueError as exc:
        raise PkiError("CSR ist ungültig.") from exc
    if not csr.is_signature_valid:
        raise PkiError("CSR-Signatur ist ungültig.")
    public_key = csr.public_key()
    if isinstance(public_key, rsa.RSAPublicKey) and public_key.key_size < 2048:
        raise PkiError("RSA-Schlüssel muss mindestens 2048 Bit haben.")
    if not isinstance(public_key, (rsa.RSAPublicKey, ec.EllipticCurvePublicKey)):
        raise PkiError("Nur RSA- oder EC-Schlüssel werden unterstützt.")
    ca = load_or_create_ca()
    device_uuid = str(uuid.uuid4())
    cert = (
        x509.CertificateBuilder()
        .subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, f"connector-{device_uuid}")]))
        .issuer_name(ca.cert.subject)
        .public_key(public_key)
        .serial_number(x509.random_serial_number())
        .not_valid_before(_now() - datetime.timedelta(minutes=5))
        .not_valid_after(_now() + datetime.timedelta(days=DEVICE_CERT_DAYS))
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.CLIENT_AUTH]), critical=False)
        .sign(ca.key, hashes.SHA256())
    )
    return cert, ca


def issue_server_certificate(hostnames):
    """Serverzertifikat für das Connector-Gateway (lokal/PoC ohne vorgeschalteten Reverse-Proxy)."""
    ca = load_or_create_ca()
    key = ec.generate_private_key(ec.SECP256R1())
    alt_names = []
    for host in hostnames:
        try:
            alt_names.append(x509.IPAddress(ipaddress.ip_address(host)))
        except ValueError:
            alt_names.append(x509.DNSName(host))
    cert = (
        x509.CertificateBuilder()
        .subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, hostnames[0])]))
        .issuer_name(ca.cert.subject)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(_now() - datetime.timedelta(minutes=5))
        .not_valid_after(_now() + datetime.timedelta(days=DEVICE_CERT_DAYS))
        .add_extension(x509.SubjectAlternativeName(alt_names), critical=False)
        .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
        .sign(ca.key, hashes.SHA256())
    )
    key_pem = key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
    )
    return key_pem, cert.public_bytes(serialization.Encoding.PEM), ca


def verify_issued_by_ca(cert):
    """Zusätzliche Prüfung im Gateway (z. B. wenn das Zertifikat per Header vom Proxy kommt)."""
    ca = load_or_create_ca()
    if cert.issuer != ca.cert.subject:
        return False
    try:
        cert.verify_directly_issued_by(ca.cert)
    except (InvalidSignature, ValueError, TypeError):
        return False
    now = _now()
    return cert.not_valid_before_utc <= now <= cert.not_valid_after_utc
