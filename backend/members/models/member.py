from datetime import date

from django.contrib.contenttypes.fields import GenericRelation
from django.db import models
from django.urls import reverse

from jf_manager_backend.encrypted_fields import EncryptedTextField

from .group import Group
from .status import Status
from .utils import get_file_path


class Member(models.Model):
    class Meta:
        permissions = [
            ("export_member", "Kann Mitglieder exportieren"),
            ("anonymize_member", "Kann Mitglieder anonymisieren"),
            ("manage_member_table", "Kann Tabellenansichten freigeben und die Angaben auf Handykarten festlegen"),
            ("view_member_birthday", "Kann das Geburtsdatum von Mitgliedern sehen"),
            ("view_member_contact", "Kann Adresse und Kontaktdaten von Mitgliedern sehen"),
            ("view_member_sensitive", "Kann Bemerkungen, Ausweisnummer und Schwimmfähigkeit sehen"),
            ("view_member_health", "Kann Gesundheitsangaben von Mitgliedern sehen"),
            ("manage_parent_notes", "Kann Elternrückmeldungen lesen und schreiben"),
        ]

    class Gender(models.TextChoices):
        MALE = "male", "Männlich"
        FEMALE = "female", "Weiblich"
        DIVERSE = "diverse", "Divers"

    name = models.CharField(max_length=200, default="", verbose_name="Name")
    lastname = models.CharField(max_length=200, default="", verbose_name="Nachname")
    gender = models.CharField(max_length=10, choices=Gender.choices, blank=True, default="", verbose_name="Geschlecht")
    avatar = models.FileField(upload_to=get_file_path, null=True, blank=True, verbose_name="Ausweisbild")
    birthday = models.DateField("Geburtstag", null=True, blank=True)
    email = models.CharField(max_length=200, blank=True, default="", verbose_name="E-Mail")
    street = models.CharField(max_length=200, blank=True, default="", verbose_name="Straße")
    zip_code = models.CharField(max_length=200, blank=True, default="", verbose_name="PLZ")
    city = models.CharField(max_length=200, blank=True, default="", verbose_name="Stadt / Ort")
    phone = models.CharField(max_length=200, blank=True, default="", verbose_name="Telefon")
    mobile = models.CharField(max_length=200, blank=True, default="", verbose_name="Mobil")
    notes = models.TextField(blank=True, default="", verbose_name="Bemerkungen")
    # Art. 9 DSGVO: encrypted at rest, delivered only by its own endpoint after a fresh confirmation.
    health_notes = EncryptedTextField(blank=True, default="", verbose_name="Gesundheitsangaben")
    joined = models.DateField(
        "Eingetreten",
        null=True,
        blank=True,
    )
    # DSGVO: the leave date starts the retention period; anonymized rows keep only
    # what statistics need (gender, joined, left_at, birth year, departments).
    left_at = models.DateField("Ausgetreten", null=True, blank=True)
    anonymized_at = models.DateTimeField("Anonymisiert am", null=True, blank=True, editable=False)
    identityCardNumber = models.CharField(max_length=50, blank=True, default="", verbose_name="Ausweis Nr.")
    member_number = models.CharField(
        max_length=30, blank=True, default="", db_default="", verbose_name="Mitgliedsnummer"
    )
    # Dienstgrad (Einsatzabteilung); frei, weil die Dienstgrade je Bundesland verschieden sind.
    rank = models.CharField(max_length=60, blank=True, default="", db_default="", verbose_name="Dienstgrad")
    # Tauglichkeit (Einsatzabteilung, z. B. aus MPF); Gesundheitsdaten → nur mit members.view_member_health.
    fit_for_duty = models.BooleanField(null=True, blank=True, verbose_name="Einsatztauglich")
    fit_for_respiratory = models.BooleanField(null=True, blank=True, verbose_name="Atemschutztauglich")
    fit_for_exercise = models.BooleanField(null=True, blank=True, verbose_name="Übungstauglich")
    canSwimm = models.BooleanField(default=False, verbose_name="Kann schwimmen")
    # Values of MemberFieldDefinition, keyed by its ``key``.
    extra_fields = models.JSONField(default=dict, blank=True, verbose_name="Zusatzangaben")
    # Several groups per member only where GroupPolicy allows it; write through members.services.groups.
    groups = models.ManyToManyField(Group, blank=True, related_name="members", verbose_name="Gruppen")
    status = models.ForeignKey(Status, on_delete=models.SET_NULL, null=True, blank=True)

    # Lagerplatz - Referenz zu einem Lagerort aus dem Inventory
    storage_location = models.ForeignKey(
        "inventory.StorageLocation",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name="Lagerplatz",
        related_name="assigned_members",
    )

    # Department assignment (M2M: a member can belong to multiple departments)
    departments = models.ManyToManyField(
        "departments.Department",
        blank=True,
        verbose_name="Abteilungen",
        related_name="members",
    )

    # Generic relation to attachments
    attachments = GenericRelation("Attachment", related_query_name="member")

    # Bestandsdaten haben keinen Zeitpunkt, daher nullable.
    created_at = models.DateTimeField(auto_now_add=True, null=True, verbose_name="Erstellt am")
    updated_at = models.DateTimeField(auto_now=True, null=True, verbose_name="Aktualisiert am")

    def get_absolute_url(self):
        """
        Returns the URL to access a particular member instance.
        """
        return reverse("members:detail", kwargs={"pk": self.pk})

    def get_age(self):
        """
        Calculate the age of the member based on their birthday.
        Returns:
            int: The age of the member. If the birthday is not set, returns 0.
        """
        if not self.birthday:
            return 0

        born = self.birthday
        today = date.today()
        return today.year - born.year - ((today.month, today.day) < (born.month, born.day))

    def get_full_name(self):
        """
        Returns the full name of the member.
        Returns:
            str: The full name (firstname + lastname)
        """
        return f"{self.name} {self.lastname}".strip()

    def __str__(self):
        """Returns the string representation of the Member instance."""
        return self.name + " " + self.lastname
