from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

from jf_manager_backend.encrypted_fields import EncryptedJSONField


class SyncJob(models.Model):
    class Provider(models.TextChoices):
        SPOND = "spond", "Spond"
        HI_ORG = "hi_org", "Hi-Org"
        MPF = "mpf", "MPF (Connector)"

    class Scope(models.TextChoices):
        ORGANIZATION = "organization", "Organisation"
        DEPARTMENT = "department", "Abteilung"

    class RunMode(models.TextChoices):
        MANUAL = "manual", "Nur manuell"
        INTERVAL = "interval", "Intervall"

    class DeletionMode(models.TextChoices):
        REVIEW = "review", "Zur Prüfung markieren"
        AUTO_DELETE = "auto_delete", "Automatisch löschen"

    class SpondOperationMode(models.TextChoices):
        GROUPS_TO_GROUPS = "groups_to_groups", "Spond-Gruppen zu Gruppen"
        GROUPS_TO_DEPARTMENTS = "groups_to_departments", "Spond-Gruppen zu Abteilungen"
        MEMBERS_ONLY = "members_only", "Nur Mitglieder"

    name = models.CharField(max_length=200, verbose_name="Name")
    provider = models.CharField(max_length=30, choices=Provider.choices, verbose_name="Quelle")
    scope = models.CharField(max_length=20, choices=Scope.choices, default=Scope.ORGANIZATION, verbose_name="Geltung")
    department = models.ForeignKey(
        "departments.Department",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="sync_jobs",
        verbose_name="Abteilung",
    )
    run_mode = models.CharField(
        max_length=20, choices=RunMode.choices, default=RunMode.MANUAL, verbose_name="Ausführung"
    )
    interval_minutes = models.PositiveIntegerField(null=True, blank=True, verbose_name="Intervall (Minuten)")
    deletion_mode = models.CharField(
        max_length=20,
        choices=DeletionMode.choices,
        default=DeletionMode.REVIEW,
        verbose_name="Löschmodus",
    )
    enabled = models.BooleanField(default=True, verbose_name="Aktiv")
    config = models.JSONField(default=dict, blank=True, verbose_name="Konfiguration")
    credentials = EncryptedJSONField(default=dict, blank=True, verbose_name="Zugangsdaten")
    created_by = models.ForeignKey(
        "users.CustomUser",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_sync_jobs",
        verbose_name="Erstellt von",
    )
    last_run_at = models.DateTimeField(null=True, blank=True, verbose_name="Letzte Ausführung")
    next_run_at = models.DateTimeField(null=True, blank=True, verbose_name="Nächste Ausführung")
    last_success_at = models.DateTimeField(null=True, blank=True, verbose_name="Letzter Erfolg")
    last_error = models.TextField(blank=True, verbose_name="Letzter Fehler")
    last_tested_at = models.DateTimeField(null=True, blank=True, verbose_name="Zuletzt getestet")
    last_test_status = models.BooleanField(null=True, blank=True, verbose_name="Letztes Testergebnis")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Erstellt am")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Aktualisiert am")

    class Meta:
        verbose_name = "Synchronisationsjob"
        verbose_name_plural = "Synchronisationsjobs"
        ordering = ["name"]
        permissions = (
            ("run_syncjob", "Kann Synchronisationsjobs ausführen"),
            ("test_syncjob", "Kann Synchronisationsjobs testen"),
            ("garbage_collect_syncjob", "Kann Synchronisationsbereinigung ausführen"),
        )

    def __str__(self):
        return self.name

    def clean(self):
        errors = {}

        if self.scope == self.Scope.ORGANIZATION and self.department_id is not None:
            errors["department"] = "Organisationsweite Jobs dürfen keiner Abteilung zugeordnet sein."

        if self.scope == self.Scope.DEPARTMENT and self.department_id is None:
            errors["department"] = "Abteilungsgebundene Jobs benötigen eine Abteilung."

        if self.run_mode == self.RunMode.INTERVAL:
            if not self.interval_minutes:
                errors["interval_minutes"] = "Intervall-Jobs benötigen eine Intervallangabe."
        elif self.interval_minutes is not None:
            errors["interval_minutes"] = "Ein Intervall ist nur für Intervall-Jobs erlaubt."

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.full_clean()
        if self.run_mode == self.RunMode.INTERVAL and self.enabled and self.interval_minutes:
            base = self.last_run_at or timezone.now()
            self.next_run_at = base + timezone.timedelta(minutes=self.interval_minutes)
        elif self.run_mode == self.RunMode.MANUAL:
            self.next_run_at = None
        super().save(*args, **kwargs)


class SyncRun(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Ausstehend"
        RUNNING = "running", "Läuft"
        SUCCEEDED = "succeeded", "Erfolgreich"
        FAILED = "failed", "Fehlgeschlagen"
        CANCELLED = "cancelled", "Abgebrochen"

    job = models.ForeignKey(SyncJob, on_delete=models.CASCADE, related_name="runs", verbose_name="Job")
    triggered_by = models.ForeignKey(
        "users.CustomUser",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sync_runs",
        verbose_name="Ausgelöst von",
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING, verbose_name="Status")
    trigger = models.CharField(max_length=30, default="manual", verbose_name="Auslöser")
    summary = models.JSONField(default=dict, blank=True, verbose_name="Zusammenfassung")
    imported_members = models.PositiveIntegerField(default=0, verbose_name="Importierte Mitglieder")
    imported_groups = models.PositiveIntegerField(default=0, verbose_name="Importierte Gruppen")
    updated_members = models.PositiveIntegerField(default=0, verbose_name="Aktualisierte Mitglieder")
    updated_groups = models.PositiveIntegerField(default=0, verbose_name="Aktualisierte Gruppen")
    flagged_for_review = models.PositiveIntegerField(default=0, verbose_name="Zur Prüfung markiert")
    deleted_objects = models.PositiveIntegerField(default=0, verbose_name="Gelöschte Objekte")
    started_at = models.DateTimeField(null=True, blank=True, verbose_name="Gestartet am")
    finished_at = models.DateTimeField(null=True, blank=True, verbose_name="Beendet am")
    error_message = models.TextField(blank=True, verbose_name="Fehlermeldung")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Erstellt am")

    class Meta:
        verbose_name = "Synchronisationslauf"
        verbose_name_plural = "Synchronisationsläufe"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.job} - {self.get_status_display()}"


class SyncBinding(models.Model):
    class ObjectType(models.TextChoices):
        MEMBER = "member", "Mitglied"
        GROUP = "group", "Gruppe"
        DEPARTMENT = "department", "Abteilung"
        PARENT = "parent", "Elternteil"
        QUALIFICATION_TYPE = "qualification_type", "Qualifikationstyp"
        QUALIFICATION = "qualification", "Qualifikation"
        ATTACHMENT = "attachment", "Anhang"
        SERVICE = "service", "Dienst/Übung"
        ASSET = "asset", "Gerät/PSA-Stück"
        ASSET_INSPECTION = "asset_inspection", "Geräteprüfung"
        INSPECTION_TYPE = "inspection_type", "Prüfart (Geräte)"
        MEMBER_EVENT = "member_event", "Werdegang-Eintrag"
        VALUE_LIST = "value_list", "Auswahllisten-Wert"
        VEHICLE_LOG = "vehicle_log", "Fahrzeug-Logbuch"
        CONTACT = "contact", "Adresse/Lieferant"
        PLACE = "place", "Ort"
        BRIEFING = "briefing", "Einweisung"
        AWARD_RULE = "award_rule", "Regel Ehrung/Beförderung"

    job = models.ForeignKey(SyncJob, on_delete=models.CASCADE, related_name="bindings", verbose_name="Job")
    object_type = models.CharField(max_length=20, choices=ObjectType.choices, verbose_name="Objekttyp")
    external_id = models.CharField(max_length=255, verbose_name="Externe ID")
    external_name = models.CharField(max_length=255, blank=True, verbose_name="Externer Name")
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE, verbose_name="Inhaltstyp")
    object_id = models.PositiveBigIntegerField(verbose_name="Objekt-ID")
    content_object = GenericForeignKey("content_type", "object_id")
    is_deleted_in_source = models.BooleanField(default=False, verbose_name="In Quelle gelöscht")
    pending_garbage_collection = models.BooleanField(default=False, verbose_name="Zur Bereinigung vorgemerkt")
    override_local_changes = models.BooleanField(default=False, verbose_name="Lokale Änderungen überschreiben")
    managed_fields = models.JSONField(default=list, blank=True, verbose_name="Gesteuerte Felder")
    last_seen_at = models.DateTimeField(null=True, blank=True, verbose_name="Zuletzt gesehen")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Erstellt am")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Aktualisiert am")

    class Meta:
        verbose_name = "Synchronisationsbindung"
        verbose_name_plural = "Synchronisationsbindungen"
        ordering = ["object_type", "external_name", "external_id"]
        constraints = [
            models.UniqueConstraint(fields=["job", "object_type", "external_id"], name="uniq_sync_binding_ext"),
            models.UniqueConstraint(
                fields=["job", "content_type", "object_id"],
                name="uniq_sync_binding_object",
            ),
        ]

    def __str__(self):
        return f"{self.get_object_type_display()}: {self.external_name or self.external_id}"


# --- MPF-Connector -----------------------------------------------------------------------
# Ein Windows-Connector bei der Wehr verbindet sich ausgehend per WSS. Er weist sich mit einem
# Gerätezertifikat (mTLS) aus, das der Server beim Enrollment mit einer eigenen CA ausstellt.
# Das ist eine Maschinenidentität nur für die Connector-Endpunkte, keine Benutzeranmeldung.


class ConnectorDevice(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "Aktiv"
        REVOKED = "revoked", "Gesperrt"

    class SchemaState(models.TextChoices):
        UNKNOWN = "unknown", "Unbekannt"
        OK = "ok", "OK"
        WARNING = "warning", "Warnung"
        WRITE_STOPPED = "write_stopped", "Schreiben teilweise gestoppt"
        INCOMPATIBLE = "incompatible", "Schema inkompatibel"
        PAUSED = "paused", "Pausiert (Update läuft)"

    job = models.ForeignKey(SyncJob, on_delete=models.CASCADE, related_name="connector_devices", verbose_name="Job")
    name = models.CharField(max_length=200, verbose_name="Name")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE, verbose_name="Status")
    cert_fingerprint = models.CharField(max_length=64, unique=True, verbose_name="Zertifikat (SHA-256)")
    cert_serial = models.CharField(max_length=64, verbose_name="Seriennummer")
    cert_not_after = models.DateTimeField(verbose_name="Zertifikat gültig bis")
    protocol_version = models.PositiveIntegerField(null=True, blank=True, verbose_name="Protokollversion")
    connector_version = models.CharField(max_length=50, blank=True, verbose_name="Connector-Version")
    schema_state = models.CharField(
        max_length=20, choices=SchemaState.choices, default=SchemaState.UNKNOWN, verbose_name="Schema-Status"
    )
    schema_version = models.CharField(max_length=30, blank=True, verbose_name="MPF-DB-Version")
    schema_details = models.JSONField(default=list, blank=True, verbose_name="Schema-Befunde")
    last_seen_at = models.DateTimeField(null=True, blank=True, verbose_name="Zuletzt verbunden")
    last_acked_seq = models.PositiveBigIntegerField(default=0, verbose_name="Zuletzt bestätigtes Ereignis")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Erstellt am")

    class Meta:
        verbose_name = "Connector-Gerät"
        verbose_name_plural = "Connector-Geräte"
        ordering = ["job", "name"]

    def __str__(self):
        return f"{self.name} ({self.get_status_display()})"

    @property
    def accepts_writes(self):
        """Der Server schickt keine Schreib-Commands an Geräte mit inkompatiblem oder pausiertem Schema."""
        return self.schema_state not in {self.SchemaState.INCOMPATIBLE, self.SchemaState.PAUSED}


class EnrollmentToken(models.Model):
    """Einmal-Kopplungscode für einen Connector; gespeichert wird nur der Hash."""

    job = models.ForeignKey(SyncJob, on_delete=models.CASCADE, related_name="enrollment_tokens", verbose_name="Job")
    token_hash = models.CharField(max_length=64, unique=True, verbose_name="Hash")
    expires_at = models.DateTimeField(verbose_name="Gültig bis")
    used_at = models.DateTimeField(null=True, blank=True, verbose_name="Verwendet am")
    device = models.OneToOneField(
        ConnectorDevice, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="Gerät"
    )
    created_by = models.ForeignKey(
        "users.CustomUser", on_delete=models.SET_NULL, null=True, blank=True, verbose_name="Erstellt von"
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Erstellt am")

    class Meta:
        verbose_name = "Kopplungscode"
        verbose_name_plural = "Kopplungscodes"
        ordering = ["-created_at"]

    def is_usable(self, now=None):
        now = now or timezone.now()
        return self.used_at is None and self.expires_at > now


class SyncOutboxEvent(models.Model):
    """Transaktionaler Ausgang: Änderungen im JF Manager, die der Connector noch bestätigen muss."""

    class Operation(models.TextChoices):
        UPSERT = "upsert", "Anlegen/Ändern"
        DELETE = "delete", "Löschen"

    job = models.ForeignKey(SyncJob, on_delete=models.CASCADE, related_name="outbox_events", verbose_name="Job")
    object_type = models.CharField(max_length=20, choices=SyncBinding.ObjectType.choices, verbose_name="Objekttyp")
    object_id = models.PositiveBigIntegerField(verbose_name="Objekt-ID")
    external_id = models.CharField(max_length=255, blank=True, verbose_name="Externe ID")
    operation = models.CharField(max_length=10, choices=Operation.choices, verbose_name="Operation")
    payload = models.JSONField(default=dict, blank=True, verbose_name="Daten")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Erstellt am")
    acked_at = models.DateTimeField(null=True, blank=True, verbose_name="Bestätigt am")
    result = models.JSONField(default=dict, blank=True, verbose_name="Ergebnis")

    class Meta:
        verbose_name = "Sync-Ausgangsereignis"
        verbose_name_plural = "Sync-Ausgangsereignisse"
        ordering = ["id"]
        indexes = [models.Index(fields=["job", "acked_at", "id"], name="outbox_job_pending")]


class ConnectorInbox(models.Model):
    """Bereits verarbeitete Nachrichten des Connectors (Idempotenz bei Wiederholung)."""

    job = models.ForeignKey(SyncJob, on_delete=models.CASCADE, related_name="connector_inbox", verbose_name="Job")
    msg_id = models.CharField(max_length=64, verbose_name="Nachrichten-ID")
    response = models.JSONField(default=dict, blank=True, verbose_name="Antwort")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Erstellt am")

    class Meta:
        verbose_name = "Connector-Eingang"
        verbose_name_plural = "Connector-Eingang"
        constraints = [models.UniqueConstraint(fields=["job", "msg_id"], name="uniq_connector_inbox_msg")]


class ConnectorSession(models.Model):
    """Eine Verbindung des Connectors: Beginn, Ende und Grund - daraus ergeben sich die Zeiten ohne Verbindung."""

    device = models.ForeignKey(
        ConnectorDevice, on_delete=models.CASCADE, related_name="sessions", verbose_name="Connector"
    )
    connected_at = models.DateTimeField(db_index=True, verbose_name="Verbunden ab")
    disconnected_at = models.DateTimeField(null=True, blank=True, verbose_name="Getrennt um")
    close_code = models.IntegerField(null=True, blank=True, verbose_name="Code")
    reason = models.CharField(max_length=120, blank=True, default="", verbose_name="Grund")

    class Meta:
        verbose_name = "Connector-Verbindung"
        verbose_name_plural = "Connector-Verbindungen"
        ordering = ["-connected_at"]


class SyncConflict(models.Model):
    """Feld, das auf beiden Seiten unterschiedlich geändert wurde (Richtlinie „zur Prüfung“).

    Der Connector meldet seine offenen Konflikte; die Entscheidung fällt im JF Manager und der Connector setzt sie beim
    nächsten Abgleich um (er schreibt den gewählten Wert auf die andere Seite und übernimmt ihn als neue Basis).
    """

    class Decision(models.TextChoices):
        NONE = "", "Offen"
        MPF = "mpf", "Wert aus MPF"
        JFM = "jfm", "Wert aus dem JF Manager"

    job = models.ForeignKey(SyncJob, on_delete=models.CASCADE, related_name="conflicts", verbose_name="Job")
    device = models.ForeignKey(ConnectorDevice, on_delete=models.CASCADE, related_name="conflicts")
    local_id = models.BigIntegerField(verbose_name="Nummer im Connector")
    entity = models.CharField(max_length=40, verbose_name="Art")
    external_id = models.CharField(max_length=120, verbose_name="Externe ID")
    field = models.CharField(max_length=60, verbose_name="Feld")
    base = models.TextField(blank=True, default="", verbose_name="Letzter gemeinsamer Stand")
    mpf_value = models.TextField(blank=True, default="", verbose_name="Wert in MPF")
    jfm_value = models.TextField(blank=True, default="", verbose_name="Wert im JF Manager")
    detected_at = models.DateTimeField(verbose_name="Erkannt")
    decision = models.CharField(
        max_length=3, choices=Decision.choices, blank=True, default="", verbose_name="Entscheidung"
    )
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    decided_at = models.DateTimeField(null=True, blank=True)
    resolved_at = models.DateTimeField(null=True, blank=True, db_index=True, verbose_name="Erledigt")

    class Meta:
        verbose_name = "Konflikt"
        verbose_name_plural = "Konflikte"
        ordering = ["-detected_at"]
        constraints = [models.UniqueConstraint(fields=["device", "local_id"], name="uniq_sync_conflict_local")]


class ExternalAccount(models.Model):
    """Benutzerkonto aus dem Fremdsystem (MPF ``BEN_STAMM``) mit seinen Rechten - Grundlage für den Vorschlag
    „Konto und Rollen im JF Manager“. Passwörter werden nie übertragen.

    Erweiterungen von Rechten werden erst nach Freigabe (``approved_*``) wirksam; Einschränkungen und Sperren wirken
    sofort auf die Rollen, die aus diesem Konto stammen (``RoleGrant.source = mpf``).
    """

    job = models.ForeignKey(SyncJob, on_delete=models.CASCADE, related_name="accounts", verbose_name="Job")
    external_id = models.CharField(max_length=100, verbose_name="Externe ID")
    username = models.CharField(max_length=150, blank=True, verbose_name="Benutzername (Quelle)")
    number = models.CharField(max_length=30, blank=True, verbose_name="Benutzer-Nr.")
    short_sign = models.CharField(max_length=10, blank=True, verbose_name="Handzeichen")
    first_name = models.CharField(max_length=100, blank=True, verbose_name="Vorname")
    last_name = models.CharField(max_length=100, blank=True, verbose_name="Nachname")
    email = models.EmailField(blank=True, verbose_name="E-Mail (Quelle)")
    is_admin = models.BooleanField(default=False, verbose_name="Administrator in der Quelle")
    is_active_source = models.BooleanField(default=True, verbose_name="In der Quelle aktiv")
    uses_directory = models.BooleanField(default=False, verbose_name="Anmeldung über Verzeichnisdienst")
    rights = models.JSONField(default=list, blank=True, verbose_name="Rechte (Quelle)")
    modules = models.JSONField(default=dict, blank=True, verbose_name="Freigeschaltete Module je Abteilung")
    profiles = models.JSONField(default=list, blank=True, verbose_name="Rechteprofile")
    source_hash = models.CharField(max_length=64, blank=True, verbose_name="Prüfsumme Quelle")
    user = models.OneToOneField(
        "users.CustomUser",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="external_account",
        verbose_name="Benutzer im JF Manager",
    )
    member = models.ForeignKey(
        "members.Member", null=True, blank=True, on_delete=models.SET_NULL, related_name="+", verbose_name="Person"
    )
    user_created = models.BooleanField(default=False, verbose_name="Benutzer aus dieser Quelle angelegt")
    approved_rights = models.JSONField(default=dict, blank=True, verbose_name="Freigegebene Rechte")
    approved_at = models.DateTimeField(null=True, blank=True, verbose_name="Freigegeben am")
    approved_by = models.ForeignKey(
        "users.CustomUser",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
        verbose_name="Freigegeben von",
    )
    last_seen_at = models.DateTimeField(default=timezone.now, verbose_name="Zuletzt gesehen")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Fremdkonto"
        verbose_name_plural = "Fremdkonten"
        ordering = ["last_name", "first_name", "username"]
        constraints = [models.UniqueConstraint(fields=["job", "external_id"], name="unique_external_account")]

    def __str__(self):
        name = f"{self.first_name} {self.last_name}".strip()
        return name or self.username or self.external_id
