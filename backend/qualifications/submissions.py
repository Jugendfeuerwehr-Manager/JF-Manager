"""Evidence handed in by the person: stays a proposal until somebody else has checked it."""

from django.core.files.base import ContentFile
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from jf_manager_backend.upload_safety import validate_upload
from portal.self_records import deny_own_evidence

from .bulk import expiry
from .models import EvidenceSubmission, Qualification

MAX_OPEN = 10
Status = EvidenceSubmission.Status


def submit(user, member, *, kind, acquired, upload):
    from notifications.qualification_producers import evidence_submitted

    content_type = validate_upload(upload)
    if content_type != "application/pdf" and not content_type.startswith("image/"):
        raise ValidationError({"file": "Bitte ein Foto oder eine PDF-Datei wählen."})
    if EvidenceSubmission.objects.filter(member=member, status=Status.OPEN).count() >= MAX_OPEN:
        raise ValidationError({"detail": "Es warten schon zu viele Nachweise auf die Prüfung."})
    row = EvidenceSubmission.objects.create(
        member=member, type=kind, date_acquired=acquired, file=upload, submitted_by=user
    )
    evidence_submitted(row)
    return row


@transaction.atomic
def decide(user, submission_id, *, accept, acquired=None, reason=""):
    from members.models import Attachment
    from notifications.qualification_producers import evidence_decided

    row = EvidenceSubmission.objects.select_for_update().get(pk=submission_id)
    if row.status != Status.OPEN:
        raise ValidationError({"detail": "Dieser Nachweis ist schon entschieden."})
    if row.submitted_by_id == user.pk:
        raise ValidationError({"detail": "Den eigenen Vorschlag prüft eine andere Person."})
    deny_own_evidence(user, member_id=row.member_id)
    if not accept and not reason.strip():
        raise ValidationError({"reason": "Bitte kurz begründen, damit die Person nachbessern kann."})
    if accept:
        row.date_acquired = acquired or row.date_acquired
        row.qualification = Qualification.objects.create(
            type=row.type,
            member=row.member,
            date_acquired=row.date_acquired,
            date_expires=expiry(row.type, row.date_acquired),
            created_by=user,
        )
        suffix = row.file.name.rsplit(".", 1)[-1]
        with row.file.open("rb") as handle:
            content = ContentFile(handle.read(), name=f"nachweis.{suffix}")
        Attachment.objects.create(
            content_object=row.qualification,
            file=content,
            name=f"Nachweis {row.type.name}"[:255],
            uploaded_by=row.submitted_by,
        )
    row.status = Status.ACCEPTED if accept else Status.REJECTED
    row.reason = reason.strip()
    row.decided_by, row.decided_at = user, timezone.now()
    row.file = ""  # kept only at the accepted record; a rejected photo is not needed any more
    row.save()
    evidence_decided(row)
    return row
