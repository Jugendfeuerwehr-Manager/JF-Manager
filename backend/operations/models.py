"""Einsätze und Einweisungen (MPF ``EIN_*`` und ``EIW_*``), dazu die Atemschutz-Dokumentation nach FwDV 7.

Ein Einsatz wird am Handy in Sekunden angelegt (Stichwort, Ort, Alarmzeit), Kräfte buchen sich selbst ein, die
Einsatzleitung bestätigt und schließt ab (Sperre wie ``EIN_SPERR_DATUM``). Eingesetzte Geräte stehen danach als
„nach Einsatz prüfen“ in der Fälligkeitsliste des Gerätewarts.
"""

from django.conf import settings
from django.db import models


class Operation(models.Model):
    class Status(models.TextChoices):
        OPEN = "open", "Laufend / in Bearbeitung"
        FINALIZED = "finalized", "Abgeschlossen"

    department = models.ForeignKey(
        "departments.Department", on_delete=models.PROTECT, related_name="operations", verbose_name="Abteilung"
    )
    number = models.CharField(max_length=15, blank=True, default="", verbose_name="Einsatznummer")
    category = models.CharField(max_length=60, blank=True, default="", verbose_name="Kategorie")
    kind = models.CharField(max_length=30, blank=True, default="", verbose_name="Einsatzart")
    keyword = models.CharField(max_length=30, blank=True, default="", verbose_name="Alarmstichwort")
    alarmed_by = models.CharField(max_length=30, blank=True, default="", verbose_name="Alarmierung durch")
    leader = models.CharField(max_length=30, blank=True, default="", verbose_name="Einsatzleitung")
    emergency_call_at = models.DateTimeField(null=True, blank=True, verbose_name="Notruf eingegangen")
    alarm_at = models.DateTimeField(verbose_name="Alarm")
    ended_at = models.DateTimeField(null=True, blank=True, verbose_name="Ende")
    place_object = models.CharField(max_length=60, blank=True, default="", verbose_name="Objekt")
    street = models.CharField(max_length=60, blank=True, default="", verbose_name="Straße")
    postal_code = models.CharField(max_length=5, blank=True, default="", verbose_name="PLZ")
    city = models.CharField(max_length=60, blank=True, default="", verbose_name="Ort")
    district = models.CharField(max_length=60, blank=True, default="", verbose_name="Ortsteil")
    place_note = models.TextField(blank=True, default="", verbose_name="Ortszusatz")
    latitude = models.FloatField(null=True, blank=True, verbose_name="Breite")
    longitude = models.FloatField(null=True, blank=True, verbose_name="Länge")
    situation = models.CharField(max_length=30, blank=True, default="", verbose_name="Lage")
    cause = models.CharField(max_length=30, blank=True, default="", verbose_name="Ursache")
    course = models.CharField(max_length=30, blank=True, default="", verbose_name="Verlauf")
    weather = models.CharField(max_length=30, blank=True, default="", verbose_name="Wettereinfluss")
    report = models.TextField(blank=True, default="", verbose_name="Bericht")
    rescued_people = models.PositiveSmallIntegerField(null=True, blank=True, verbose_name="Gerettete Personen")
    injured_people = models.PositiveSmallIntegerField(null=True, blank=True, verbose_name="Verletzte")
    dead_people = models.PositiveSmallIntegerField(null=True, blank=True, verbose_name="Tote")
    rescued_animals = models.PositiveSmallIntegerField(null=True, blank=True, verbose_name="Gerettete Tiere")
    notes = models.TextField(blank=True, default="", verbose_name="Bemerkung")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.OPEN, verbose_name="Status")
    finalized_at = models.DateTimeField(null=True, blank=True, verbose_name="Abgeschlossen am")
    finalized_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="Abgeschlossen von",
    )
    self_check_in = models.BooleanField(
        default=True,
        verbose_name="Selbst einbuchen erlaubt",
        help_text="Mitglieder der Abteilung können sich selbst eintragen",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="Angelegt von",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Einsatz"
        verbose_name_plural = "Einsätze"
        ordering = ["-alarm_at", "-pk"]
        permissions = [("finalize_operation", "Einsätze abschließen und Atemschutz bestätigen")]

    def __str__(self):
        return f"{self.number or self.pk} {self.keyword or self.kind}".strip()

    @property
    def is_locked(self):
        return self.status == self.Status.FINALIZED


class OperationVehicle(models.Model):
    operation = models.ForeignKey(Operation, on_delete=models.CASCADE, related_name="vehicles")
    vehicle = models.ForeignKey(
        "equipment.Asset", on_delete=models.PROTECT, related_name="operations", verbose_name="Fahrzeug"
    )
    departed_at = models.DateTimeField(null=True, blank=True, verbose_name="Ausgerückt")
    arrived_at = models.DateTimeField(null=True, blank=True, verbose_name="An Einsatzstelle")
    left_at = models.DateTimeField(null=True, blank=True, verbose_name="Von Einsatzstelle")
    returned_at = models.DateTimeField(null=True, blank=True, verbose_name="Eingerückt")
    kilometres = models.DecimalField(max_digits=7, decimal_places=1, null=True, blank=True, verbose_name="Kilometer")
    notes = models.CharField(max_length=30, blank=True, default="", verbose_name="Bemerkung")

    class Meta:
        verbose_name = "Fahrzeug im Einsatz"
        verbose_name_plural = "Fahrzeuge im Einsatz"
        constraints = [models.UniqueConstraint(fields=["operation", "vehicle"], name="operation_vehicle_unique")]


class OperationPerson(models.Model):
    """Einsatzkraft (MPF ``EIN_PERS``) inkl. Atemschutz nach FwDV 7."""

    operation = models.ForeignKey(Operation, on_delete=models.CASCADE, related_name="people")
    member = models.ForeignKey(
        "members.Member", on_delete=models.PROTECT, related_name="operations", verbose_name="Mitglied"
    )
    vehicle = models.ForeignKey(
        "equipment.Asset", on_delete=models.SET_NULL, null=True, blank=True, related_name="+", verbose_name="Fahrzeug"
    )
    task = models.CharField(max_length=30, blank=True, default="", verbose_name="Aufgabe")
    started_at = models.DateTimeField(null=True, blank=True, verbose_name="Von")
    ended_at = models.DateTimeField(null=True, blank=True, verbose_name="Bis")
    self_checked_in = models.BooleanField(default=False, verbose_name="Selbst eingebucht")
    # Atemschutz (FwDV 7)
    respiratory = models.BooleanField(default=False, verbose_name="Unter Atemschutz")
    breathing_apparatus = models.ForeignKey(
        "equipment.Asset",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="Pressluftatmer",
    )
    mask = models.ForeignKey(
        "equipment.Asset", on_delete=models.SET_NULL, null=True, blank=True, related_name="+", verbose_name="Maske"
    )
    respiratory_minutes = models.PositiveSmallIntegerField(
        null=True, blank=True, verbose_name="Einsatzzeit unter Atemschutz (min)"
    )
    pressure_start = models.PositiveSmallIntegerField(null=True, blank=True, verbose_name="Druck Beginn (bar)")
    pressure_end = models.PositiveSmallIntegerField(null=True, blank=True, verbose_name="Druck Ende (bar)")
    confirmed_at = models.DateTimeField(null=True, blank=True, verbose_name="Bestätigt am")
    confirmed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="Bestätigt von",
    )
    notes = models.CharField(max_length=30, blank=True, default="", verbose_name="Bemerkung")

    class Meta:
        verbose_name = "Einsatzkraft"
        verbose_name_plural = "Einsatzkräfte"
        constraints = [models.UniqueConstraint(fields=["operation", "member"], name="operation_person_unique")]


class OperationEquipment(models.Model):
    """Eingesetztes Gerät (MPF ``EIN_MAT``); danach „nach Einsatz prüfen“."""

    operation = models.ForeignKey(Operation, on_delete=models.CASCADE, related_name="equipment")
    asset = models.ForeignKey(
        "equipment.Asset", on_delete=models.PROTECT, related_name="operation_uses", verbose_name="Gerät"
    )
    quantity = models.DecimalField(max_digits=7, decimal_places=2, default=1, verbose_name="Anzahl")
    check_requested = models.BooleanField(default=True, verbose_name="Nach Einsatz prüfen")
    notes = models.CharField(max_length=30, blank=True, default="", verbose_name="Bemerkung")

    class Meta:
        verbose_name = "Eingesetztes Gerät"
        verbose_name_plural = "Eingesetzte Geräte"
        constraints = [models.UniqueConstraint(fields=["operation", "asset"], name="operation_equipment_unique")]


class DiaryEntry(models.Model):
    """Einsatztagebuch (MPF ``EIN_TBUCH``)."""

    operation = models.ForeignKey(Operation, on_delete=models.CASCADE, related_name="diary")
    at = models.DateTimeField(verbose_name="Zeit")
    sender = models.CharField(max_length=30, blank=True, default="", verbose_name="Absender")
    recipient = models.CharField(max_length=30, blank=True, default="", verbose_name="Empfänger")
    message = models.TextField(verbose_name="Meldung")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        verbose_name = "Tagebucheintrag"
        verbose_name_plural = "Einsatztagebuch"
        ordering = ["at", "pk"]


class OperationChange(models.Model):
    """Änderung nach dem Abschluss (mit Begründung) – Nachvollziehbarkeit wie die MPF-Sperre."""

    operation = models.ForeignKey(Operation, on_delete=models.CASCADE, related_name="changes")
    at = models.DateTimeField(auto_now_add=True)
    by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    reason = models.CharField(max_length=200)
    fields = models.JSONField(default=list, blank=True)

    class Meta:
        ordering = ["-at"]


class Briefing(models.Model):
    """Einweisung/Unterweisung (MPF ``EIW_STAMM``) mit Wiederholungsdatum."""

    department = models.ForeignKey(
        "departments.Department", on_delete=models.PROTECT, related_name="briefings", verbose_name="Abteilung"
    )
    number = models.CharField(max_length=15, blank=True, default="", verbose_name="Nummer")
    title = models.CharField(max_length=50, verbose_name="Titel")
    kind = models.CharField(max_length=30, blank=True, default="", verbose_name="Art")
    topic = models.TextField(blank=True, default="", verbose_name="Thema / Inhalt")
    starts_at = models.DateTimeField(verbose_name="Beginn")
    ends_at = models.DateTimeField(null=True, blank=True, verbose_name="Ende")
    repeat_on = models.DateField(null=True, blank=True, verbose_name="Wiederholung fällig am")
    leader = models.CharField(max_length=30, blank=True, default="", verbose_name="Leitung")
    place = models.CharField(max_length=60, blank=True, default="", verbose_name="Ort")
    report = models.TextField(blank=True, default="", verbose_name="Protokoll")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Einweisung"
        verbose_name_plural = "Einweisungen"
        ordering = ["-starts_at", "-pk"]

    def __str__(self):
        return self.title


class BriefingParticipant(models.Model):
    """Teilnahme mit Rückmeldung (MPF ``EIW_PERS``: RUECK_JA/RUECK_NEIN/RUECK_TEXT)."""

    class Answer(models.TextChoices):
        OPEN = "", "offen"
        YES = "yes", "verstanden"
        NO = "no", "Rückfrage"

    briefing = models.ForeignKey(Briefing, on_delete=models.CASCADE, related_name="participants")
    member = models.ForeignKey("members.Member", on_delete=models.CASCADE, related_name="briefings")
    attended = models.BooleanField(default=True, verbose_name="Teilgenommen")
    answer = models.CharField(max_length=3, choices=Answer.choices, blank=True, default="", verbose_name="Rückmeldung")
    answer_text = models.CharField(max_length=255, blank=True, default="", verbose_name="Rückmeldung (Text)")
    answered_at = models.DateTimeField(null=True, blank=True, verbose_name="Rückmeldung am")

    class Meta:
        verbose_name = "Teilnahme an Einweisung"
        verbose_name_plural = "Teilnahmen an Einweisungen"
        constraints = [models.UniqueConstraint(fields=["briefing", "member"], name="briefing_participant_unique")]


class BriefingMaterial(models.Model):
    """In der Einweisung behandeltes Gerät (MPF ``EIW_MAT``)."""

    briefing = models.ForeignKey(Briefing, on_delete=models.CASCADE, related_name="materials")
    asset = models.ForeignKey("equipment.Asset", on_delete=models.CASCADE, related_name="briefings")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["briefing", "asset"], name="briefing_material_unique")]
