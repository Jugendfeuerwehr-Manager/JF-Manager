"""Kopplung eines Connectors: Einmal-Code (angelegt von einer berechtigten Person) gegen Gerätezertifikat."""

import hashlib
import hmac
import secrets

from cryptography.hazmat.primitives import serialization
from django.db import transaction
from django.utils import timezone

from external_sync.models import ConnectorDevice, EnrollmentToken, SyncJob

from .pki import PkiError, fingerprint, sign_device_csr

TOKEN_VALIDITY = timezone.timedelta(hours=24)


class EnrollmentError(Exception):
    pass


def _hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def create_enrollment_token(job, created_by=None):
    if job.provider != SyncJob.Provider.MP_FEUER:
        raise EnrollmentError("Kopplungscodes gibt es nur für MP-FEUER-Jobs.")
    token = secrets.token_urlsafe(24)
    record = EnrollmentToken.objects.create(
        job=job, token_hash=_hash(token), expires_at=timezone.now() + TOKEN_VALIDITY, created_by=created_by
    )
    return token, record


def enroll(token, csr_pem, name, connector_version=""):
    token_hash = _hash(token or "")
    with transaction.atomic():
        record = EnrollmentToken.objects.select_for_update().select_related("job").filter(token_hash=token_hash).first()
        # Vergleich in konstanter Zeit, auch wenn kein Datensatz existiert.
        if record is None or not hmac.compare_digest(record.token_hash, token_hash) or not record.is_usable():
            raise EnrollmentError("Kopplungscode ist ungültig oder abgelaufen.")
        if not record.job.enabled:
            raise EnrollmentError("Der Synchronisationsjob ist deaktiviert.")
        try:
            cert, ca = sign_device_csr(csr_pem)
        except PkiError as exc:
            raise EnrollmentError(str(exc)) from exc
        device = ConnectorDevice.objects.create(
            job=record.job,
            name=(name or "MP-FEUER-Connector")[:200],
            cert_fingerprint=fingerprint(cert),
            cert_serial=format(cert.serial_number, "x"),
            cert_not_after=cert.not_valid_after_utc,
            connector_version=(connector_version or "")[:50],
        )
        record.used_at = timezone.now()
        record.device = device
        record.save(update_fields=["used_at", "device"])
    return {
        "device_id": device.pk,
        "job_id": record.job_id,
        "certificate": cert.public_bytes(serialization.Encoding.PEM).decode(),
        "ca_certificate": ca.cert_pem,
    }
