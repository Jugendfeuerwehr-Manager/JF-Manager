"""Accident report: who was hurt when and how. Everything that describes a person or the injury is encrypted."""

from django.conf import settings
from django.db import models

from jf_manager_backend.encrypted_fields import EncryptedTextField


class AccidentReport(models.Model):
    """Doubles as the first-aid record that has to be kept for five years (retention ``accident_report_days``).

    ``person_name`` is therefore a copy: it outlives the member row. Anonymizing a member cuts the ``member`` link.
    """

    class Status(models.TextChoices):
        OPEN = "open", "Neu"
        REPORTED = "reported", "An den Unfallversicherungsträger gemeldet"
        CLOSED = "closed", "Abgeschlossen"

    class Treatment(models.TextChoices):
        NONE = "none", "Keine ärztliche Behandlung"
        DOCTOR = "doctor", "Ärztliche Behandlung"
        HOSPITAL = "hospital", "Krankenhaus"

    department = models.ForeignKey(
        "departments.Department", on_delete=models.PROTECT, related_name="accident_reports", verbose_name="Abteilung"
    )
    member = models.ForeignKey(
        "members.Member", null=True, on_delete=models.SET_NULL, related_name="accident_reports", verbose_name="Person"
    )
    person_name = EncryptedTextField(verbose_name="Name")
    operation = models.ForeignKey(
        "operations.Operation", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    session = models.ForeignKey(
        "training.TrainingSession", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    happened_at = models.DateTimeField(verbose_name="Unfallzeit")
    place = models.CharField(max_length=120, verbose_name="Ort")
    description = EncryptedTextField(verbose_name="Hergang")
    injury = EncryptedTextField(verbose_name="Verletzung")
    first_aid = EncryptedTextField(blank=True, verbose_name="Erste Hilfe")
    treatment = EncryptedTextField(choices=Treatment.choices, default=Treatment.NONE, verbose_name="Behandlung")
    witnesses = EncryptedTextField(blank=True, verbose_name="Zeugen")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.OPEN)
    reported_on = models.DateField(null=True, blank=True, verbose_name="Gemeldet am")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Unfallmeldung"
        verbose_name_plural = "Unfallmeldungen"
        ordering = ["-happened_at", "-pk"]
        default_permissions = ("add", "change", "view")

    def __str__(self):
        return f"Unfallmeldung #{self.pk}"
