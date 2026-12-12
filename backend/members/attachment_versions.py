"""Versionen von Anhängen: ersetzen (z. B. durch eine markierte PDF), alle Fassungen ansehen, eine wiederherstellen.

Die aktuelle Fassung liegt immer in ``Attachment.file``. Beim Ersetzen wird sie als Kopie zur ``AttachmentVersion``
(die abgelöste Originaldatei räumt django_cleanup nach dem Commit weg). Wiederherstellen legt den Inhalt einer alten Fassung als
neue aktuelle an - der Verlauf wächst nur, er wird nie umgeschrieben. Im MPF-Abgleich wird jede neue aktuelle Fassung
eine neue Revision des Dokuments.
"""

from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.db import transaction
from django.utils import timezone

from members.models import Attachment, AttachmentVersion


def current_info(attachment):
    """Wer die aktuelle Fassung wann eingestellt hat (und mit welcher Notiz)."""
    last = attachment.versions.order_by("-number").first()
    if last is None:
        return {"number": 1, "since": attachment.uploaded_at, "by": attachment.uploaded_by, "note": ""}
    return {"number": last.number + 1, "since": last.replaced_at, "by": last.replaced_by, "note": last.replaced_note}


@transaction.atomic
def replace(attachment, upload, user, note=""):
    """Neue Datei wird aktuell; die bisherige wird als Version aufbewahrt."""
    attachment = Attachment.objects.select_for_update().get(pk=attachment.pk)
    info = current_info(attachment)
    if not attachment.file:  # noch keine Datei: nichts aufzubewahren
        attachment.file = upload
        attachment.save()
        return attachment
    # Eigene Kopie für die Version: django_cleanup löscht die abgelöste Datei von ``Attachment.file`` nach dem Commit.
    try:
        with attachment.file.open("rb") as source:
            content = source.read()
    except FileNotFoundError:
        content = None  # Datei fehlt schon in der Ablage: Eintrag bleibt als Verlauf, ohne Inhalt
    version = AttachmentVersion(
        attachment=attachment,
        number=info["number"],
        file_size=attachment.file_size,
        mime_type=attachment.mime_type,
        sha1=attachment.sha1,
        created_at=info["since"],
        created_by=info["by"],
        note=info["note"],
        replaced_at=timezone.now(),
        replaced_by=user,
        replaced_note=(note or "")[:200],
    )
    if content is not None:
        version.file.save(attachment.file.name.rsplit("/", 1)[-1], ContentFile(content), save=False)
    version.save()
    attachment.file = upload
    attachment.save()  # prüft Datei und Kontingent, rechnet Hash neu; Abgleich: neue Revision in MPF
    return attachment


@transaction.atomic
def restore(attachment, version, user):
    """Eine alte Fassung wieder aktuell machen (als neue Fassung, die bisherige bleibt erhalten)."""
    try:
        if not version.file:
            raise FileNotFoundError
        with version.file.open("rb") as source:
            content = source.read()
    except FileNotFoundError as exc:
        raise ValidationError("Die Datei dieser Version ist nicht mehr vorhanden.") from exc
    name = version.file.name.rsplit("/", 1)[-1]
    return replace(
        attachment, ContentFile(content, name=name), user, note=f"Version {version.number} wiederhergestellt"
    )
