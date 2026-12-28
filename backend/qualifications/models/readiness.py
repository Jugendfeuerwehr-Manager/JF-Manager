"""Demand per function, evidence handed in by the person, and which expiry reminders were sent."""

from django.db import models

from members.models.utils import get_attachment_file_path


class FunctionRequirement(models.Model):
    """How many people a department needs for a function, and which qualifications that takes.

    Everyone who holds *all* ``types`` counts; a higher type counts for the lower ones it includes.
    """

    department = models.ForeignKey(
        "departments.Department", on_delete=models.CASCADE, related_name="function_requirements"
    )
    name = models.CharField(max_length=80, verbose_name="Funktion")
    needed = models.PositiveSmallIntegerField(default=1, verbose_name="Bedarf")
    types = models.ManyToManyField(
        "qualifications.QualificationType", related_name="+", verbose_name="Nötige Qualifikationen"
    )
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        verbose_name = "Funktionsbedarf"
        verbose_name_plural = "Funktionsbedarfe"
        ordering = ["sort_order", "name"]
        default_permissions = ()
        permissions = [("manage_functionrequirement", "Kann den Bedarf je Funktion festlegen")]
        constraints = [models.UniqueConstraint(fields=["department", "name"], name="function_requirement_unique")]

    def __str__(self):
        return f"{self.name} ({self.department})"


class EvidenceSubmission(models.Model):
    """A photo or PDF a person hands in. It changes nothing until someone else has checked it."""

    class Status(models.TextChoices):
        OPEN = "open", "Wird geprüft"
        ACCEPTED = "accepted", "Übernommen"
        REJECTED = "rejected", "Abgelehnt"

    member = models.ForeignKey("members.Member", on_delete=models.CASCADE, related_name="evidence_submissions")
    type = models.ForeignKey("qualifications.QualificationType", on_delete=models.CASCADE, related_name="+")
    date_acquired = models.DateField(verbose_name="Erworben am")
    file = models.FileField(upload_to=get_attachment_file_path, blank=True, verbose_name="Datei")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.OPEN)
    reason = models.CharField(max_length=300, blank=True, verbose_name="Begründung")
    submitted_by = models.ForeignKey("users.CustomUser", null=True, on_delete=models.SET_NULL, related_name="+")
    submitted_at = models.DateTimeField(auto_now_add=True)
    decided_by = models.ForeignKey(
        "users.CustomUser", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    decided_at = models.DateTimeField(null=True, blank=True)
    qualification = models.ForeignKey(
        "qualifications.Qualification", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        verbose_name = "Eingereichter Nachweis"
        verbose_name_plural = "Eingereichte Nachweise"
        ordering = ["submitted_at"]
        default_permissions = ()

    def __str__(self):
        return f"{self.member} - {self.type}"


class QualificationReminder(models.Model):
    """One row per reminder sent, so that nobody is told twice."""

    qualification = models.ForeignKey("qualifications.Qualification", on_delete=models.CASCADE, related_name="+")
    days = models.PositiveSmallIntegerField()
    sent_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Ablauf-Erinnerung"
        verbose_name_plural = "Ablauf-Erinnerungen"
        default_permissions = ()
        constraints = [models.UniqueConstraint(fields=["qualification", "days"], name="qualification_reminder_once")]
