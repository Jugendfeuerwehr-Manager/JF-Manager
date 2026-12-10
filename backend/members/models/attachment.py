import hashlib

from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.db import models, transaction
from django.db.models.signals import post_delete
from django.dispatch import receiver

from .utils import get_attachment_file_path


class Attachment(models.Model):
    """
    Generic attachment model that can be attached to any model instance.
    """

    class Meta:
        verbose_name = "Anhang"
        verbose_name_plural = "Anhänge"
        ordering = ["-uploaded_at"]

    # Generic foreign key to attach to any model
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    object_id = models.PositiveIntegerField()
    content_object = GenericForeignKey("content_type", "object_id")

    # File and metadata
    file = models.FileField(
        upload_to=get_attachment_file_path,
        verbose_name="Datei",
        help_text="Zulässige Dateiformate: PDF, DOC, DOCX, JPG, PNG, GIF",
        null=True,
        blank=True,
    )
    name = models.CharField(max_length=255, verbose_name="Name", help_text="Beschreibender Name für den Anhang")
    description = models.TextField(
        blank=True, verbose_name="Beschreibung", help_text="Optionale Beschreibung des Anhangs"
    )

    # Metadata
    uploaded_at = models.DateTimeField(auto_now_add=True, verbose_name="Hochgeladen am")
    uploaded_by = models.ForeignKey(
        "users.CustomUser", on_delete=models.SET_NULL, null=True, blank=True, verbose_name="Hochgeladen von"
    )
    file_size = models.PositiveIntegerField(null=True, blank=True, verbose_name="Dateigröße (Bytes)")
    mime_type = models.CharField(max_length=100, blank=True, verbose_name="MIME-Typ")
    # Sync mit externen Systemen (MPF-DMS): Inhalts-Hash für Dedup, Referenz der Quelle.
    sha1 = models.CharField(max_length=40, blank=True, default="", db_default="", db_index=True, verbose_name="SHA-1")
    external_ref = models.CharField(
        max_length=255, blank=True, default="", db_default="", verbose_name="Externe Referenz"
    )

    def __str__(self):
        return self.name

    @transaction.atomic
    def save(self, *args, **kwargs):
        if self.file and not self.file._committed:
            from jf_manager_backend.upload_safety import validate_owner_capacity, validate_upload

            validate_upload(self.file)
            validate_owner_capacity(self.content_object, self.file, exclude_attachment=self.pk)
            # Inhalts-Hash für Dedup und Abgleich mit Dokumentablagen (MPF-DMS).
            digest = hashlib.sha1()  # Inhaltskennung wie in MPF, keine Sicherheitsfunktion
            self.file.seek(0)
            for chunk in self.file.chunks():
                digest.update(chunk)
            self.file.seek(0)
            self.sha1 = digest.hexdigest()
        # Set file metadata
        if self.file:
            self.file_size = self.file.size
            # Try to determine MIME type from file extension
            file_extension = self.file.name.split(".")[-1].lower()
            mime_types = {
                "pdf": "application/pdf",
                "doc": "application/msword",
                "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                "jpg": "image/jpeg",
                "jpeg": "image/jpeg",
                "png": "image/png",
                "gif": "image/gif",
                "webp": "image/webp",
                "txt": "text/plain",
            }
            self.mime_type = mime_types.get(file_extension, "application/octet-stream")

        super().save(*args, **kwargs)

    def get_file_extension(self):
        """Get the file extension."""
        if self.file:
            return self.file.name.split(".")[-1].lower()
        return ""

    def is_image(self):
        """Check if the attachment is an image."""
        return self.mime_type.startswith("image/")

    def is_pdf(self):
        """Check if the attachment is a PDF."""
        return self.mime_type == "application/pdf"

    def get_download_url(self):
        """Get the download URL for the file."""
        if self.file:
            from members.attachment_links import preview_url

            return preview_url(self)
        return None

    def get_file_size_human(self):
        """Get human-readable file size."""
        if not self.file_size:
            return "Unbekannt"

        # Convert bytes to human readable format
        for unit in ["B", "KB", "MB", "GB"]:
            if self.file_size < 1024.0:
                return f"{self.file_size:.1f} {unit}"
            self.file_size /= 1024.0
        return f"{self.file_size:.1f} TB"


class AttachmentVersion(models.Model):
    """Frühere Fassung eines Anhangs (z. B. vor dem Ersetzen durch eine markierte PDF).

    Die aktuelle Fassung ist immer ``Attachment.file``; hier liegen nur die abgelösten. Wiederherstellen macht eine
    alte Fassung zur neuen aktuellen (die bisherige wird dabei selbst zur Version) – es geht nichts verloren. In MPF
    entspricht jede neue Fassung einer Revision des Dokuments (``SYS_DMS_REV``).
    """

    attachment = models.ForeignKey(Attachment, on_delete=models.CASCADE, related_name="versions")
    number = models.PositiveIntegerField(verbose_name="Version")
    file = models.FileField(upload_to=get_attachment_file_path, verbose_name="Datei")
    file_size = models.PositiveIntegerField(null=True, blank=True, verbose_name="Dateigröße (Bytes)")
    mime_type = models.CharField(max_length=100, blank=True, verbose_name="MIME-Typ")
    sha1 = models.CharField(max_length=40, blank=True, default="", verbose_name="SHA-1")
    created_at = models.DateTimeField(verbose_name="Aktuell seit")
    created_by = models.ForeignKey(
        "users.CustomUser", on_delete=models.SET_NULL, null=True, blank=True, related_name="+", verbose_name="von"
    )
    note = models.CharField(max_length=200, blank=True, default="", verbose_name="Notiz")
    replaced_at = models.DateTimeField(verbose_name="Abgelöst am")
    replaced_by = models.ForeignKey(
        "users.CustomUser",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="Abgelöst von",
    )
    replaced_note = models.CharField(max_length=200, blank=True, default="", verbose_name="Notiz zur Ablösung")

    class Meta:
        verbose_name = "Anhang-Version"
        verbose_name_plural = "Anhang-Versionen"
        ordering = ["-number"]
        constraints = [models.UniqueConstraint(fields=["attachment", "number"], name="attachment_version_unique")]

    def __str__(self):
        return f"{self.attachment} v{self.number}"


@receiver(post_delete, sender=AttachmentVersion)
def _drop_version_file(sender, instance, **kwargs):
    if instance.file:
        storage, name = instance.file.storage, instance.file.name
        transaction.on_commit(lambda: storage.delete(name))


@receiver(post_delete, sender=Attachment)
def _drop_attachment_previews(sender, instance, **kwargs):
    if instance.file and instance.mime_type.startswith("image/"):
        from members.attachment_links import delete_previews

        transaction.on_commit(lambda: delete_previews(instance))
