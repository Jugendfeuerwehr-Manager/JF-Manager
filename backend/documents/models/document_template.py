import uuid
from pathlib import Path

from django.conf import settings
from django.db import models


def document_template_path(instance, filename):
    return f"document_templates/{uuid.uuid4()}{Path(filename).suffix.lower()}"


class DocumentTemplate(models.Model):
    """A Word or PowerPoint file with placeholders for certificates and form letters (issue #71).

    ``department`` NULL is a template of the organisation: every department may use it, only
    organisation-wide accounts change it. Uploads are checked by ``documents.services.checking``.
    """

    name = models.CharField(max_length=150, verbose_name="Name")
    description = models.CharField(max_length=300, blank=True, default="", verbose_name="Beschreibung")
    department = models.ForeignKey(
        "departments.Department",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="document_templates",
        verbose_name="Abteilung",
        help_text="Leer: gilt für die ganze Organisation.",
    )
    file = models.FileField(upload_to=document_template_path, verbose_name="Datei")
    original_filename = models.CharField(max_length=255, verbose_name="Dateiname")
    custom_fields = models.JSONField(
        default=list,
        blank=True,
        editable=False,
        verbose_name="Eigene Felder",
        help_text="Felder, die beim Erstellen ausgefüllt werden; aus der Datei gelesen.",
    )
    is_active = models.BooleanField(default=True, verbose_name="Aktiv")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Erstellt am")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Geändert am")

    class Meta:
        verbose_name = "Dokumentvorlage"
        verbose_name_plural = "Dokumentvorlagen"
        ordering = ["name", "pk"]

    def __str__(self):
        return self.name
