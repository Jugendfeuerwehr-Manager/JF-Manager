"""Einsätze und Einweisungen (MPF ``EIN_*`` und ``EIW_*``), dazu die Atemschutz-Dokumentation nach FwDV 7.

Ein Einsatz wird in Sekunden angelegt (Stichwort, Ort, Alarmzeit). Die Fahrzeugführung trägt am Tablet Besatzung,
Zeiten und Atemschutz ein (Fahrzeugbericht), Einsatzleitung oder Funkzentrale die Kräfte im Gerätehaus. Die
Einsatzleitung schreibt den Gesamtbericht, bestätigt den Atemschutz und schließt ab (Sperre wie ``EIN_SPERR_DATUM``).
Eingesetzte Geräte stehen danach als „nach Einsatz prüfen“ in der Fälligkeitsliste des Gerätewarts.

Welche Fragen ein Bericht stellt, steht in Vorlagen (``ReportTemplate``); laufende Berichte behalten ihre Version.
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
    # Zusätzlich zum Text: der Text bleibt für MPF und für Einsatzleitungen anderer Wehren
    leader_member = models.ForeignKey(
        "members.Member",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="led_operations",
        verbose_name="Einsatzleitung (Mitglied)",
    )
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
        permissions = [
            ("finalize_operation", "Einsätze abschließen und Atemschutz bestätigen"),
            ("write_vehicle_report", "Fahrzeugberichte schreiben"),
        ]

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
    # Fahrt im Fahrtenbuch, die beim Absenden des Fahrzeugberichts entsteht (nur eine je Fahrzeug und Einsatz)
    trip = models.ForeignKey(
        "equipment.VehicleLogEntry", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    notes = models.CharField(max_length=30, blank=True, default="", verbose_name="Bemerkung")

    class Meta:
        verbose_name = "Fahrzeug im Einsatz"
        verbose_name_plural = "Fahrzeuge im Einsatz"
        constraints = [models.UniqueConstraint(fields=["operation", "vehicle"], name="operation_vehicle_unique")]


class OperationPerson(models.Model):
    """Abschnitt einer Einsatzkraft (MPF ``EIN_PERS``) inkl. Atemschutz nach FwDV 7.

    Eine Person kann mehrere Abschnitte haben: zweiter Atemschutzeinsatz oder Fahrzeugwechsel. Gezählt wird je Person
    (``services.people_count``), nachgewiesen je Abschnitt.
    """

    class Place(models.TextChoices):
        VEHICLE = "vehicle", "Fahrzeug"
        STATION = "station", "Bereitschaft im Gerätehaus"
        CONTROL = "control", "Funkzentrale"
        SCENE = "scene", "Einsatzstelle, ohne Fahrzeug"

    operation = models.ForeignKey(Operation, on_delete=models.CASCADE, related_name="people")
    # Leer nur bei Ehemaligen: Beim Anonymisieren geht der Name an den Einsatz über (privacy.services.erasure)
    member = models.ForeignKey(
        "members.Member",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="operations",
        verbose_name="Mitglied",
    )
    person_name = models.CharField(max_length=200, blank=True, default="", verbose_name="Name (ehemaliges Mitglied)")
    vehicle = models.ForeignKey(
        "equipment.Asset", on_delete=models.SET_NULL, null=True, blank=True, related_name="+", verbose_name="Fahrzeug"
    )
    place = models.CharField(max_length=10, choices=Place.choices, default=Place.VEHICLE, verbose_name="Ort")
    seat = models.CharField(max_length=20, blank=True, default="", verbose_name="Sitzplatz")
    seat_label = models.CharField(max_length=30, blank=True, default="", verbose_name="Bezeichnung des Platzes")
    task = models.CharField(max_length=30, blank=True, default="", verbose_name="Aufgabe")
    started_at = models.DateTimeField(null=True, blank=True, verbose_name="Von")
    ended_at = models.DateTimeField(null=True, blank=True, verbose_name="Bis")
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
        ordering = ["pk"]
        indexes = [models.Index(fields=["operation", "member"], name="operation_person_idx")]


class OperationUnit(models.Model):
    """Fremde Einheit am Einsatz: nur Name und Stärke, keine Personalien."""

    operation = models.ForeignKey(Operation, on_delete=models.CASCADE, related_name="units")
    name = models.CharField(max_length=60, verbose_name="Einheit")
    leaders = models.PositiveSmallIntegerField(default=0, verbose_name="Führungskräfte")
    crew = models.PositiveSmallIntegerField(default=0, verbose_name="Mannschaft")
    respiratory = models.PositiveSmallIntegerField(default=0, verbose_name="davon unter Atemschutz")
    notes = models.CharField(max_length=60, blank=True, default="", verbose_name="Bemerkung")

    class Meta:
        verbose_name = "Fremde Einheit"
        verbose_name_plural = "Fremde Einheiten"
        ordering = ["pk"]


class OperationEquipment(models.Model):
    """Eingesetztes Gerät (MPF ``EIN_MAT``); danach „nach Einsatz prüfen“."""

    operation = models.ForeignKey(Operation, on_delete=models.CASCADE, related_name="equipment")
    asset = models.ForeignKey(
        "equipment.Asset", on_delete=models.PROTECT, related_name="operation_uses", verbose_name="Gerät"
    )
    # Fahrzeugbericht, der das Gerät genannt hat; ein anderer Bericht entfernt es nicht
    vehicle = models.ForeignKey(
        OperationVehicle, on_delete=models.SET_NULL, null=True, blank=True, related_name="equipment"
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
    """Änderung nach dem Abschluss (mit Begründung) - Nachvollziehbarkeit wie die MPF-Sperre."""

    operation = models.ForeignKey(Operation, on_delete=models.CASCADE, related_name="changes")
    at = models.DateTimeField(auto_now_add=True)
    by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    reason = models.CharField(max_length=200)
    fields = models.JSONField(default=list, blank=True)

    class Meta:
        ordering = ["-at"]


class ReportKind(models.TextChoices):
    VEHICLE = "vehicle", "Fahrzeugbericht"
    TOTAL = "total", "Gesamtbericht"


class ReportTemplate(models.Model):
    """Fragen eines Berichts. Gewählt wird nach Stichwort, dann Einsatzart, dann „Allgemein“ (``is_default``).

    Ohne Abteilung gilt die Vorlage für alle; eine Vorlage der Abteilung geht vor. ``draft`` ist die Arbeitsfassung,
    Berichte benutzen nur veröffentlichte, unveränderliche Versionen. ``name`` ist zugleich die Einsatzart.
    """

    department = models.ForeignKey(
        "departments.Department",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="report_templates",
        verbose_name="Abteilung",
    )
    kind = models.CharField(max_length=10, choices=ReportKind.choices, verbose_name="Bericht")
    name = models.CharField(max_length=30, verbose_name="Einsatzart")
    keywords = models.JSONField(default=list, blank=True, verbose_name="Alarmstichwörter")
    is_default = models.BooleanField(default=False, verbose_name="Allgemein, wenn nichts anderes passt")
    draft = models.JSONField(default=dict, blank=True, verbose_name="Arbeitsfassung")
    archived = models.BooleanField(default=False, verbose_name="Archiviert")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Berichtsvorlage"
        verbose_name_plural = "Berichtsvorlagen"
        ordering = ["kind", "name", "pk"]

    def __str__(self):
        return f"{self.name} ({self.get_kind_display()})"

    @property
    def current_version(self):
        return self.versions.order_by("-number").first()


class ReportTemplateVersion(models.Model):
    template = models.ForeignKey(ReportTemplate, on_delete=models.PROTECT, related_name="versions")
    number = models.PositiveIntegerField(verbose_name="Version")
    schema = models.JSONField(verbose_name="Fragen")
    published_at = models.DateTimeField(auto_now_add=True)
    published_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        verbose_name = "Version einer Berichtsvorlage"
        verbose_name_plural = "Versionen von Berichtsvorlagen"
        ordering = ["-number"]
        constraints = [models.UniqueConstraint(fields=["template", "number"], name="report_template_version_unique")]


class ReportTextBlock(models.Model):
    """Textbaustein für den Gesamtbericht, mit Platzhaltern wie ``{ort}`` oder dem Schlüssel einer Frage."""

    department = models.ForeignKey(
        "departments.Department",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="report_text_blocks",
        verbose_name="Abteilung",
    )
    title = models.CharField(max_length=60, verbose_name="Titel")
    text = models.TextField(verbose_name="Text")
    kinds = models.JSONField(default=list, blank=True, verbose_name="Einsatzarten")
    in_suggestion = models.BooleanField(default=False, verbose_name="Im vorgeschlagenen Bericht")
    sort_order = models.PositiveSmallIntegerField(default=100, verbose_name="Reihenfolge")

    class Meta:
        verbose_name = "Textbaustein"
        verbose_name_plural = "Textbausteine"
        ordering = ["sort_order", "title"]

    def __str__(self):
        return self.title


class SeatPlan(models.Model):
    """Sitzplan eines Fahrzeugtyps, z. B. Löschgruppenfahrzeug. Ohne Abteilung gilt er für die ganze Organisation."""

    department = models.ForeignKey(
        "departments.Department",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="seat_plans",
        verbose_name="Abteilung",
    )
    name = models.CharField(max_length=60, verbose_name="Name")
    seats = models.JSONField(verbose_name="Plätze")  # geprüft in operations.seats.clean_seats
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Sitzplan"
        verbose_name_plural = "Sitzpläne"
        ordering = ["name", "pk"]
        default_permissions = ("add", "change")

    def __str__(self):
        return self.name


class SeatPlanAssignment(models.Model):
    """Welcher Sitzplan für ein Fahrzeug gilt; ohne Eintrag entscheidet die Besatzung aus den Stammdaten."""

    vehicle = models.OneToOneField(
        "equipment.Asset", on_delete=models.CASCADE, related_name="seat_plan_assignment", verbose_name="Fahrzeug"
    )
    plan = models.ForeignKey(SeatPlan, on_delete=models.CASCADE, related_name="assignments", verbose_name="Sitzplan")

    class Meta:
        verbose_name = "Sitzplan am Fahrzeug"
        verbose_name_plural = "Sitzpläne an Fahrzeugen"
        default_permissions = ()


class OperationReport(models.Model):
    """Fahrzeug- oder Gesamtbericht eines Einsatzes.

    ``answers`` hält die Antworten je Vorlage (``{"<Vorlage>": {"<Frage>": Wert}}``): Wechselt die Einsatzart, bleiben
    die bisherigen Antworten erhalten. ``revision`` zählt jede Speicherung, damit zwei Geräte sich nicht unbemerkt
    überschreiben.
    """

    class Status(models.TextChoices):
        DRAFT = "draft", "Entwurf"
        SUBMITTED = "submitted", "Abgesendet"

    operation = models.ForeignKey(Operation, on_delete=models.CASCADE, related_name="reports")
    kind = models.CharField(max_length=10, choices=ReportKind.choices, verbose_name="Bericht")
    vehicle = models.ForeignKey(
        OperationVehicle, on_delete=models.CASCADE, null=True, blank=True, related_name="reports"
    )
    template_version = models.ForeignKey(
        ReportTemplateVersion, on_delete=models.PROTECT, null=True, blank=True, related_name="reports"
    )
    answers = models.JSONField(default=dict, blank=True, verbose_name="Antworten")
    text = models.TextField(blank=True, default="", verbose_name="Anmerkung")
    # Gemeldete Mängel und fehlende Stücke; beim Absenden werden daraus Aufträge der Werkstatt
    problems = models.JSONField(default=list, blank=True, verbose_name="Mängel und Fehlendes")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT, verbose_name="Status")
    revision = models.PositiveIntegerField(default=0)
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    submitted_at = models.DateTimeField(null=True, blank=True, verbose_name="Abgesendet am")
    reminded_at = models.DateTimeField(null=True, blank=True, verbose_name="Zuletzt erinnert")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Einsatzbericht"
        verbose_name_plural = "Einsatzberichte"
        ordering = ["pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["operation"], condition=models.Q(kind="total"), name="operation_total_report_unique"
            ),
            models.UniqueConstraint(
                fields=["vehicle"], condition=models.Q(kind="vehicle"), name="operation_vehicle_report_unique"
            ),
        ]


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


class OperationConfirmation(models.Model):
    """Einsatzbestätigung, die per E-Mail an ein Mitglied ging: Zeiten und Versandstand, nicht das Dokument selbst."""

    class Status(models.TextChoices):
        PENDING = "pending", "wartet auf Versand"
        SENDING = "sending", "wird gesendet"
        SENT = "sent", "gesendet"
        FAILED = "failed", "nicht gesendet"

    operation = models.ForeignKey(Operation, on_delete=models.CASCADE, related_name="confirmations")
    member = models.ForeignKey("members.Member", on_delete=models.CASCADE, related_name="operation_confirmations")
    template = models.ForeignKey(
        "documents.DocumentTemplate", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    template_name = models.CharField(max_length=150, blank=True, default="", verbose_name="Vorlage")
    started_at = models.DateTimeField(verbose_name="Beginn")
    ended_at = models.DateTimeField(verbose_name="Ende")
    extra_minutes = models.PositiveSmallIntegerField(default=0, verbose_name="Aufschlag (Minuten)")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING, verbose_name="Status")
    error = models.CharField(max_length=200, blank=True, default="", verbose_name="Fehler")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Erstellt am")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    sent_at = models.DateTimeField(null=True, blank=True, verbose_name="Gesendet am")

    class Meta:
        verbose_name = "Einsatzbestätigung"
        verbose_name_plural = "Einsatzbestätigungen"
        ordering = ["-created_at", "-pk"]
        default_permissions = ()
