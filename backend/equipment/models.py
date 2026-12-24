"""Geräte & PSA - Einzelstücke mit Prüfpflicht.

Abgrenzung zur Kleiderkammer (``inventory``):

* Kleiderkammer: Mengen je Artikel, Größe und Lagerort (z. B. 12 Jugend-T-Shirts in M). Ausgabe und Rücknahme
  buchen Mengen, die Inventur zählt sie.
* Geräte & PSA: jedes Stück einzeln, mit Nummer/Barcode, Zuteilung (Person oder Fahrzeug/Geräteraum) und Prüfhistorie
  (z. B. Einsatzjacke Nr. 0175, Atemschutzmaske, Sprungpolster). Daraus entsteht die Fälligkeitsliste.
"""

from django.conf import settings
from django.db import models

from jf_manager_backend.encrypted_fields import StrictEncryptedCharField


class EquipmentGroup(models.Model):
    """Gerätegruppe (in MPF ein Modul: KLD, GAS, GSO, …)."""

    class Kind(models.TextChoices):
        PSA = "psa", "Persönliche Schutzausrüstung"
        DEVICE = "device", "Gerät"
        VEHICLE = "vehicle", "Fahrzeug"

    code = models.CharField(max_length=10, unique=True, verbose_name="Kürzel")
    name = models.CharField(max_length=100, verbose_name="Name")
    kind = models.CharField(max_length=10, choices=Kind.choices, default=Kind.DEVICE, verbose_name="Art")
    sort_order = models.PositiveSmallIntegerField(default=100, verbose_name="Reihenfolge")

    class Meta:
        verbose_name = "Gerätegruppe"
        verbose_name_plural = "Gerätegruppen"
        ordering = ["sort_order", "name"]

    def __str__(self):
        return self.name


class GroupAccess(models.Model):
    """Beschränkt eine Rolle (Django-Gruppe) auf einzelne Gerätegruppen - wie die Modulrechte in MPF.

    Hat eine Rolle keinen Eintrag, gelten ihre Geräterechte für alle Gerätegruppen. Hat sie Einträge, gelten sie nur
    für die gelisteten Gruppen, jeweils bis zur angegebenen Stufe (ansehen < prüfen < verwalten). Rechte mehrerer
    Rollen addieren sich.
    """

    class Level(models.IntegerChoices):
        VIEW = 1, "Ansehen"
        INSPECT = 2, "Prüfen"
        MANAGE = 3, "Verwalten"

    role = models.ForeignKey(
        "auth.Group", on_delete=models.CASCADE, related_name="equipment_access", verbose_name="Rolle"
    )
    group = models.ForeignKey(
        EquipmentGroup, on_delete=models.CASCADE, related_name="access", verbose_name="Gerätegruppe"
    )
    level = models.PositiveSmallIntegerField(choices=Level.choices, default=Level.VIEW, verbose_name="Stufe")

    class Meta:
        verbose_name = "Geräterecht je Gruppe"
        verbose_name_plural = "Geräterechte je Gruppe"
        constraints = [models.UniqueConstraint(fields=["role", "group"], name="unique_equipment_group_access")]

    def __str__(self):
        return f"{self.role} → {self.group.code}: {self.get_level_display()}"


class InspectionType(models.Model):
    """Prüfart einer Gerätegruppe (MPF ``PAR_PRUEF``) mit optionalem Intervall."""

    class Unit(models.TextChoices):
        DAY = "day", "Tag(e)"
        WEEK = "week", "Woche(n)"
        MONTH = "month", "Monat(e)"
        YEAR = "year", "Jahr(e)"

    class Kind(models.TextChoices):
        INSPECTION = "inspection", "Prüfung"
        CLEANING = "cleaning", "Reinigung"
        REPAIR = "repair", "Reparatur"

    group = models.ForeignKey(
        EquipmentGroup, on_delete=models.CASCADE, related_name="inspection_types", verbose_name="Gerätegruppe"
    )
    code = models.CharField(max_length=20, verbose_name="Kurzname")
    name = models.CharField(max_length=100, verbose_name="Bezeichnung")
    kind = models.CharField(max_length=12, choices=Kind.choices, default=Kind.INSPECTION, verbose_name="Art")
    interval_value = models.PositiveSmallIntegerField(null=True, blank=True, verbose_name="Intervall")
    interval_unit = models.CharField(
        max_length=5, choices=Unit.choices, blank=True, default="", verbose_name="Intervall-Einheit"
    )
    # Prüfvorlage (MPF PAR_PRUEF_WERTE_L2): [{"position", "label", "kind": numeric|boolean|text, "unit",
    # "min", "max", "decimals"}]
    checklist = models.JSONField(default=list, blank=True, verbose_name="Prüfpunkte")
    # Nur im JF Manager (MPF kennt keine Artikel): leer = für alle Artikel der Gerätegruppe geeignet
    articles = models.ManyToManyField(
        "Article", blank=True, related_name="inspection_types", verbose_name="Geeignet für Artikel"
    )

    class Meta:
        verbose_name = "Prüfart"
        verbose_name_plural = "Prüfarten"
        ordering = ["group__sort_order", "name"]
        constraints = [models.UniqueConstraint(fields=["group", "code"], name="inspectiontype_unique_code")]

    def __str__(self):
        return self.name

    @property
    def interval_label(self):
        if not self.interval_value or not self.interval_unit:
            return ""
        return f"{self.interval_value} {self.get_interval_unit_display()}"


class Article(models.Model):
    """Artikel: Basisdaten, die viele Stücke teilen (z. B. „Atemluftflasche 6 l 300 bar“) - nur im JF Manager.

    MPF kennt nur Einzelstücke. Deshalb werden die geteilten Felder (``SHARED_FIELDS``) beim Speichern in jedes Stück
    des Artikels geschrieben; jedes Stück bleibt so vollständig in MPF. Was sich je Stück unterscheidet (Nummer,
    Barcode, Größe, Baujahr, Ort), steht nur am Stück.
    """

    SHARED_FIELDS = ("name", "model", "manufacturer", "category", "max_washes")

    group = models.ForeignKey(
        EquipmentGroup, on_delete=models.PROTECT, related_name="articles", verbose_name="Gerätegruppe"
    )
    name = models.CharField(max_length=100, verbose_name="Bezeichnung")
    model = models.CharField(max_length=100, blank=True, default="", verbose_name="Typ/Modell")
    manufacturer = models.CharField(max_length=100, blank=True, default="", verbose_name="Hersteller")
    category = models.CharField(max_length=100, blank=True, default="", verbose_name="Kategorie")
    description = models.TextField(blank=True, default="", verbose_name="Beschreibung")
    max_washes = models.PositiveSmallIntegerField(null=True, blank=True, verbose_name="Aussonderung nach Wäschen")
    retire_after_years = models.PositiveSmallIntegerField(
        null=True, blank=True, verbose_name="Aussonderung nach Jahren"
    )
    # Bild = eines der Dokumente am Artikel (Anhänge, nur im JF Manager; z. B. Foto, Konformitätserklärung)
    image = models.ForeignKey(
        "members.Attachment", on_delete=models.SET_NULL, null=True, blank=True, related_name="+", verbose_name="Bild"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Artikel"
        verbose_name_plural = "Artikel"
        ordering = ["group__sort_order", "name", "model"]

    def __str__(self):
        return " ".join(filter(None, [self.name, self.model]))


class AssetSet(models.Model):
    """Set (Bundle): mehrere Stücke, die immer zusammen ausgegeben und geprüft werden (z. B. Loop-System).

    Nur im JF Manager. Jedes Stück bleibt einzeln (auch in MPF); Ausgabe, Rücknahme, Verladen, Einlagern und
    Prüfungen gelten auf Wunsch für alle Stücke des Sets.
    """

    name = models.CharField(max_length=100, verbose_name="Name")
    barcode = models.CharField(max_length=60, blank=True, default="", db_index=True, verbose_name="Barcode")
    notes = models.TextField(blank=True, default="", verbose_name="Bemerkung")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Set"
        verbose_name_plural = "Sets"
        ordering = ["name", "pk"]

    def __str__(self):
        return self.name


class Asset(models.Model):
    """Ein Einzelstück: Einsatzjacke, Atemschutzmaske, Leiter, Fahrzeug …"""

    class Status(models.TextChoices):
        READY = "ready", "Einsatzbereit"
        DEFECT = "defect", "Defekt"
        WORKSHOP = "workshop", "In der Werkstatt"
        RETIRED = "retired", "Ausgesondert"

    group = models.ForeignKey(
        EquipmentGroup, on_delete=models.PROTECT, related_name="assets", verbose_name="Gerätegruppe"
    )
    department = models.ForeignKey(
        "departments.Department",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assets",
        verbose_name="Abteilung",
    )
    article = models.ForeignKey(
        Article, on_delete=models.SET_NULL, null=True, blank=True, related_name="assets", verbose_name="Artikel"
    )
    bundle = models.ForeignKey(
        AssetSet, on_delete=models.SET_NULL, null=True, blank=True, related_name="members", verbose_name="Set"
    )
    number = models.CharField(max_length=30, blank=True, default="", db_index=True, verbose_name="Nummer")
    name = models.CharField(max_length=100, verbose_name="Bezeichnung")
    model = models.CharField(max_length=100, blank=True, default="", verbose_name="Typ/Modell")
    category = models.CharField(max_length=100, blank=True, default="", verbose_name="Kategorie")
    manufacturer = models.CharField(max_length=100, blank=True, default="", verbose_name="Hersteller")
    # Adressbuch (MPF *_HERSTELLER_INDEX → ADR_STAMM, *_LIEFERANT_INDEX → LIF_STAMM)
    manufacturer_contact = models.ForeignKey(
        "contacts.Contact",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="manufactured_assets",
        verbose_name="Hersteller (Adressbuch)",
    )
    supplier_contact = models.ForeignKey(
        "contacts.Contact",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="supplied_assets",
        verbose_name="Lieferant (Adressbuch)",
    )
    serial_number = models.CharField(max_length=60, blank=True, default="", verbose_name="Seriennummer")
    size = models.CharField(max_length=30, blank=True, default="", verbose_name="Größe")
    barcode = models.CharField(max_length=60, blank=True, default="", db_index=True, verbose_name="Barcode")
    barcode2 = models.CharField(max_length=60, blank=True, default="", verbose_name="Barcode 2")
    inventory_number = models.CharField(
        max_length=60, blank=True, default="", db_index=True, verbose_name="Inventarnummer"
    )
    plate = models.CharField(max_length=20, blank=True, default="", verbose_name="Kennzeichen")
    status = models.CharField(
        max_length=10, choices=Status.choices, default=Status.READY, db_index=True, verbose_name="Status"
    )
    status_note = models.CharField(max_length=60, blank=True, default="", verbose_name="Statustext")
    condition = models.CharField(max_length=60, blank=True, default="", verbose_name="Zustand")
    location = models.CharField(max_length=100, blank=True, default="", verbose_name="Standort")
    # Lagerplatz = Lagerort der Inventarverwaltung; aus dem Standort-Text abgeleitet (equipment/locations.py)
    storage_location = models.ForeignKey(
        "inventory.StorageLocation",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="equipment_assets",
        verbose_name="Lagerplatz",
    )
    vehicle = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="loaded_assets",
        limit_choices_to={"group__kind": EquipmentGroup.Kind.VEHICLE},
        verbose_name="Fahrzeug",
    )
    compartment = models.CharField(max_length=30, blank=True, default="", verbose_name="Geräteraum")
    member = models.ForeignKey(
        "members.Member",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assets",
        verbose_name="Zugeteilt an",
    )
    assigned_since = models.DateField(null=True, blank=True, verbose_name="Zugeteilt seit")
    built_year = models.PositiveSmallIntegerField(null=True, blank=True, verbose_name="Baujahr")
    purchase_date = models.DateField(null=True, blank=True, verbose_name="Kaufdatum")
    in_service_since = models.DateField(null=True, blank=True, verbose_name="In Dienst seit")
    retire_by = models.DateField(null=True, blank=True, verbose_name="Aussonderung spätestens")
    retired_at = models.DateField(null=True, blank=True, verbose_name="Ausgesondert am")
    retired_reason = models.CharField(max_length=30, blank=True, default="", verbose_name="Aussonderungsgrund")
    wash_count = models.PositiveSmallIntegerField(null=True, blank=True, verbose_name="Wäschen")
    max_washes = models.PositiveSmallIntegerField(null=True, blank=True, verbose_name="Aussonderung nach Wäschen")
    notes = models.TextField(blank=True, default="", verbose_name="Bemerkung")
    # Fahrzeugdaten (Funkrufname, Fahrgestell, Maße …) - siehe equipment.vehicle_fields
    details = models.JSONField(default=dict, blank=True, verbose_name="Weitere Daten")
    # Tank-PIN (MPF FZG_TANKPIN): verschlüsselt gespeichert, nur für Berechtigte und nur auf Abruf sichtbar
    fuel_pin = StrictEncryptedCharField(max_length=10, blank=True, default="", verbose_name="Tank-PIN")
    # Neuanlage „wie Stück X“: Vorlage (auch für die Übernahme der MPF-Merkmale beim Anlegen dort)
    copied_from = models.ForeignKey(
        "self", on_delete=models.SET_NULL, null=True, blank=True, related_name="+", verbose_name="Angelegt wie"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Gerät/PSA-Stück"
        verbose_name_plural = "Geräte & PSA"
        ordering = ["group__sort_order", "name", "number"]
        indexes = [models.Index(fields=["group", "status"])]

    def __str__(self):
        return f"{self.name} {self.number}".strip()

    def save(self, *args, **kwargs):
        update_fields = kwargs.get("update_fields")
        if update_fields is None or "location" in update_fields:
            from equipment.locations import match

            location_id = match(self.location)
            if location_id != self.storage_location_id:
                self.storage_location_id = location_id
                if update_fields is not None:
                    kwargs["update_fields"] = {*update_fields, "storage_location"}
        super().save(*args, **kwargs)

    @property
    def is_vehicle(self):
        return self.group.kind == EquipmentGroup.Kind.VEHICLE

    @property
    def place_label(self):
        """Wo das Stück ist - so, wie man es sucht: Person, Fahrzeug/Geräteraum oder Standort."""
        if self.member_id:
            return f"bei {self.member.get_full_name()}"
        if self.vehicle_id:
            return " · ".join(filter(None, [self.vehicle.name, self.compartment]))
        return self.location or ""


class InspectionReport(models.Model):
    """Prüfbericht eines Dienstleisters (PDF), aus dem Prüfungen mehrerer Stücke übernommen wurden."""

    file = models.FileField(upload_to="equipment/reports/%Y/%m/", verbose_name="Datei")
    name = models.CharField(max_length=255, verbose_name="Name")
    sha1 = models.CharField(max_length=40, blank=True, default="", db_index=True)
    text = models.TextField(blank=True, default="", verbose_name="Ausgelesener Text")
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Prüfbericht"
        verbose_name_plural = "Prüfberichte"
        ordering = ["-uploaded_at"]

    def __str__(self):
        return self.name


class AssetInspection(models.Model):
    """Ein Prüf-, Reinigungs- oder Reparatureintrag. ``planned`` = offener Prüftermin (Fälligkeit)."""

    class Result(models.TextChoices):
        PLANNED = "planned", "Geplant"
        PASSED = "passed", "Bestanden"
        FAILED = "failed", "Nicht bestanden"

    asset = models.ForeignKey(Asset, on_delete=models.CASCADE, related_name="inspections", verbose_name="Stück")
    type = models.ForeignKey(
        InspectionType,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="inspections",
        verbose_name="Prüfart",
    )
    kind = models.CharField(
        max_length=12, choices=InspectionType.Kind.choices, default=InspectionType.Kind.INSPECTION, verbose_name="Art"
    )
    code = models.CharField(max_length=20, blank=True, default="", verbose_name="Kurzname")
    title = models.CharField(max_length=100, blank=True, default="", verbose_name="Bezeichnung")
    date = models.DateField(db_index=True, verbose_name="Datum")
    result = models.CharField(max_length=8, choices=Result.choices, default=Result.PASSED, verbose_name="Ergebnis")
    valid_until = models.DateField(null=True, blank=True, verbose_name="Gültig bis")
    performed_by = models.CharField(max_length=60, blank=True, default="", verbose_name="Geprüft von")
    place = models.CharField(max_length=100, blank=True, default="", verbose_name="Prüfstelle")
    # Prüfstelle aus dem Adressbuch (MPF *_PRUEF_ORT_INDEX → ADR_STAMM)
    place_contact = models.ForeignKey(
        "contacts.Contact",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="inspections",
        verbose_name="Prüfstelle (Adressbuch)",
    )
    notes = models.TextField(blank=True, default="", verbose_name="Bemerkung")
    # Messwerte (MPF *_PRUEF_WERTE_L2): [{"position", "label", "kind", "unit", "min", "max", "value", "ok"}]
    measurements = models.JSONField(default=list, blank=True, verbose_name="Messwerte")
    report = models.ForeignKey(
        InspectionReport,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="inspections",
        verbose_name="Prüfbericht",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Prüfeintrag"
        verbose_name_plural = "Prüfeinträge"
        ordering = ["-date", "-pk"]

    def __str__(self):
        return f"{self.title or self.code} {self.date:%d.%m.%Y}"


class InspectionSchedule(models.Model):
    """Materialisierte Fälligkeit je Stück und Prüfart; neu berechnet, sobald sich Stück oder Prüfungen ändern."""

    asset = models.ForeignKey(Asset, on_delete=models.CASCADE, related_name="schedules")
    type = models.ForeignKey(InspectionType, on_delete=models.SET_NULL, null=True, blank=True, related_name="schedules")
    code = models.CharField(max_length=20, blank=True, default="")
    title = models.CharField(max_length=100, blank=True, default="")
    due_date = models.DateField(db_index=True)
    last_date = models.DateField(null=True, blank=True)
    last_result = models.CharField(max_length=8, blank=True, default="")
    source = models.ForeignKey(AssetInspection, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")

    class Meta:
        verbose_name = "Fälligkeit"
        verbose_name_plural = "Fälligkeiten"
        ordering = ["due_date"]
        constraints = [models.UniqueConstraint(fields=["asset", "code"], name="inspectionschedule_unique_code")]

    def __str__(self):
        return f"{self.asset} - {self.title or self.code} {self.due_date:%d.%m.%Y}"


# --- Werkstätten -----------------------------------------------------------------------------------------


class Workshop(models.Model):
    """Werkstatt (z. B. Kleiderkammer, Atemschutz, KFZ, Gerätewart): eine Sicht auf den Bestand mit eigenen Stationen.

    Zuständig ist eine Werkstatt für die Stücke ihrer Artikel und, wo kein Artikel zugeordnet ist, ihrer Gerätegruppen.
    Nur im JF Manager; in MPF wirken die Stationen über den Status der Stücke und die erfassten Prüfungen.
    """

    name = models.CharField(max_length=60, unique=True, verbose_name="Name")
    description = models.CharField(max_length=200, blank=True, default="", verbose_name="Beschreibung")
    icon = models.CharField(max_length=40, blank=True, default="pi pi-wrench", verbose_name="Symbol")
    sort_order = models.PositiveSmallIntegerField(default=100, verbose_name="Reihenfolge")
    groups = models.ManyToManyField(EquipmentGroup, blank=True, related_name="workshops", verbose_name="Gerätegruppen")
    articles = models.ManyToManyField(Article, blank=True, related_name="workshops", verbose_name="Artikel")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Werkstatt"
        verbose_name_plural = "Werkstätten"
        ordering = ["sort_order", "name"]

    def __str__(self):
        return self.name


class WorkshopStation(models.Model):
    """Station im Ablauf einer Werkstatt (Spalte), z. B. „Annahme“, „Reinigen“, „Prüfen“, „Freigabe“."""

    workshop = models.ForeignKey(Workshop, on_delete=models.CASCADE, related_name="stations", verbose_name="Werkstatt")
    name = models.CharField(max_length=40, verbose_name="Name")
    sort_order = models.PositiveSmallIntegerField(default=100, verbose_name="Reihenfolge")
    # Arbeitsplanung: fällige Prüfungen der nächsten N Tage erscheinen automatisch als Auftrag in dieser Station
    auto_due_days = models.PositiveSmallIntegerField(null=True, blank=True, verbose_name="Fällige Prüfungen (Tage)")
    # Status, den ein Stück beim Hineinlegen bekommt (geht als Status nach MPF); leer = unverändert
    asset_status = models.CharField(
        max_length=10, choices=Asset.Status.choices, blank=True, default="", verbose_name="Status des Stücks"
    )
    is_done = models.BooleanField(default=False, verbose_name="Erledigt")

    class Meta:
        verbose_name = "Station"
        verbose_name_plural = "Stationen"
        ordering = ["workshop", "sort_order", "pk"]

    def __str__(self):
        return f"{self.workshop}: {self.name}"


class WorkOrder(models.Model):
    """Auftrag: ein Stück in einer Werkstatt, auf einer Station - aus Rücklauf, Mangel, Fälligkeit oder von Hand."""

    class Source(models.TextChoices):
        MANUAL = "manual", "Von Hand"
        DUE = "due", "Fällige Prüfung"
        RETURN = "return", "Rücklauf"
        DEFECT = "defect", "Mangel"
        MISSING = "missing", "Fehlt"
        RECALL = "recall", "Rückruf"

    workshop = models.ForeignKey(Workshop, on_delete=models.CASCADE, related_name="orders", verbose_name="Werkstatt")
    station = models.ForeignKey(
        WorkshopStation, on_delete=models.PROTECT, related_name="orders", verbose_name="Station"
    )
    asset = models.ForeignKey(Asset, on_delete=models.CASCADE, related_name="work_orders", verbose_name="Stück")
    source = models.CharField(max_length=10, choices=Source.choices, default=Source.MANUAL, verbose_name="Herkunft")
    title = models.CharField(max_length=120, blank=True, default="", verbose_name="Anlass")
    notes = models.TextField(blank=True, default="", verbose_name="Bemerkung")
    inspection_code = models.CharField(max_length=20, blank=True, default="", verbose_name="Prüfart")
    # Termin der Werkstatt, frei wählbar; die Frist der Prüfung steht getrennt in ``due_date``
    planned_for = models.DateField(null=True, blank=True, db_index=True, verbose_name="Geplant für")
    due_date = models.DateField(null=True, blank=True, verbose_name="Frist")
    # Letzte bestandene Prüfung dieser Prüfart beim Anlegen: Erst eine neuere erledigt den Auftrag
    last_passed_on = models.DateField(null=True, blank=True, verbose_name="Zuletzt bestanden")
    # Ersatz während der Reparatur: das Ersatzstück übernimmt den Platz des Originals, bis zurückgetauscht wird
    replacement = models.ForeignKey(
        Asset, on_delete=models.SET_NULL, null=True, blank=True, related_name="replaces", verbose_name="Ersatz"
    )
    origin_vehicle = models.ForeignKey(
        Asset, on_delete=models.SET_NULL, null=True, blank=True, related_name="+", verbose_name="Fahrzeug vor Tausch"
    )
    origin_compartment = models.CharField(max_length=30, blank=True, default="", verbose_name="Geräteraum vor Tausch")
    swapped_back_at = models.DateTimeField(null=True, blank=True, verbose_name="Zurückgetauscht")
    position = models.PositiveIntegerField(default=0, verbose_name="Position")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    moved_at = models.DateTimeField(auto_now_add=True)
    closed_at = models.DateTimeField(null=True, blank=True, db_index=True, verbose_name="Abgeschlossen")

    class Meta:
        verbose_name = "Auftrag"
        verbose_name_plural = "Aufträge"
        ordering = ["position", "planned_for", "created_at"]

    def __str__(self):
        return f"{self.asset} @ {self.station}"


class MissingItem(models.Model):
    """Fehlendes Stück der Beladung. Solange es offen ist, gilt das Fahrzeug als unvollständig."""

    vehicle = models.ForeignKey(Asset, on_delete=models.CASCADE, related_name="missing_items", verbose_name="Fahrzeug")
    asset = models.ForeignKey(Asset, on_delete=models.CASCADE, related_name="missing_reports", verbose_name="Stück")
    reported_at = models.DateTimeField(auto_now_add=True, verbose_name="Gemeldet am")
    reported_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    note = models.CharField(max_length=120, blank=True, default="", verbose_name="Bemerkung")
    order = models.ForeignKey(
        WorkOrder,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="missing_items",
        verbose_name="Auftrag",
    )
    resolved_at = models.DateTimeField(null=True, blank=True, verbose_name="Erledigt am")

    class Meta:
        verbose_name = "Fehlendes Stück"
        verbose_name_plural = "Fehlende Stücke"
        ordering = ["-reported_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["asset"], condition=models.Q(resolved_at__isnull=True), name="missing_item_open_unique"
            )
        ]


class CylinderFill(models.Model):
    """Füllprotokoll einer Atemluftflasche: wer hat wann auf welchen Druck gefüllt."""

    asset = models.ForeignKey(Asset, on_delete=models.CASCADE, related_name="fills", verbose_name="Flasche")
    filled_at = models.DateTimeField(verbose_name="Gefüllt am")
    pressure = models.PositiveSmallIntegerField(verbose_name="Fülldruck (bar)")
    filled_by = models.CharField(max_length=60, blank=True, default="", verbose_name="Gefüllt von")
    visual_ok = models.BooleanField(default=True, verbose_name="Sichtprüfung in Ordnung")
    notes = models.CharField(max_length=120, blank=True, default="", verbose_name="Bemerkung")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Flaschenfüllung"
        verbose_name_plural = "Füllprotokoll"
        ordering = ["-filled_at", "-pk"]


class AssetLogEntry(models.Model):
    """Zuteilungsprotokoll eines Stücks (MPF ``<G>_PROTO``): Zuteilung/Rückgabe an Person oder Fahrzeug.

    Spiegel aus MPF (nur lesen). Ausgaben und Rücknahmen im JF Manager schreibt der Connector selbst als
    Protokollzeilen nach MPF; beim nächsten Lesen erscheinen sie hier.
    """

    class Kind(models.TextChoices):
        ASSIGN = "assign", "Zuteilung"
        RETURN = "return", "Rückgabe"
        OTHER = "other", "Eintrag"

    asset = models.ForeignKey(Asset, on_delete=models.CASCADE, related_name="log_entries")
    external_id = models.CharField(max_length=60, unique=True)
    date = models.DateField(null=True, blank=True)
    kind = models.CharField(max_length=8, choices=Kind.choices, default=Kind.OTHER)
    category = models.CharField(max_length=60, blank=True, default="")
    text = models.CharField(max_length=200, blank=True, default="", verbose_name="Buchungstext")
    info = models.TextField(blank=True, default="")
    hdz = models.CharField(max_length=5, blank=True, default="", verbose_name="Handzeichen")
    recorded_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "Zuteilungsprotokoll"
        verbose_name_plural = "Zuteilungsprotokoll"
        ordering = ["-date", "-recorded_at", "-pk"]

    def __str__(self):
        return f"{self.asset} {self.get_kind_display()} {self.date}"


class VehicleLogEntry(models.Model):
    """Fahrtenbuch, Tankbuch, Betriebsstunden und Mängel eines Fahrzeugs.

    In MPF je Art eine Tabelle: ``FZG_FAHRT``, ``FZG_TANK``, ``FZG_BETRIEB``, ``FZG_MANGEL`` (beidseitig abgeglichen).
    Felder gelten je nach Art: ``purpose`` ist Anlass (Fahrt), Bezeichnung (Betriebsstunden) bzw. der Mangel selbst;
    ``driver`` ist Fahrer/in bzw. wer den Mangel gemeldet hat; ``category`` ist Kategorie bzw. Mangelart.
    """

    class Kind(models.TextChoices):
        TRIP = "trip", "Fahrt"
        FUEL = "fuel", "Tanken"
        HOURS = "hours", "Betriebsstunden"
        DEFECT = "defect", "Mangel"

    vehicle = models.ForeignKey(Asset, on_delete=models.CASCADE, related_name="vehicle_log", verbose_name="Fahrzeug")
    kind = models.CharField(max_length=10, choices=Kind.choices, verbose_name="Art")
    date = models.DateField(verbose_name="Datum")
    time_from = models.TimeField(null=True, blank=True, verbose_name="Uhrzeit von")
    time_to = models.TimeField(null=True, blank=True, verbose_name="Uhrzeit bis")
    purpose = models.CharField(max_length=120, blank=True, default="", verbose_name="Anlass / Bezeichnung")
    category = models.CharField(max_length=60, blank=True, default="", verbose_name="Kategorie / Mangelart")
    driver = models.CharField(max_length=80, blank=True, default="", verbose_name="Fahrer/in bzw. gemeldet von")
    origin = models.CharField(max_length=50, blank=True, default="", verbose_name="Start")
    destination = models.CharField(max_length=50, blank=True, default="", verbose_name="Ziel")
    km_start = models.PositiveIntegerField(null=True, blank=True, verbose_name="km Beginn")
    km_end = models.PositiveIntegerField(null=True, blank=True, verbose_name="km Ende / km-Stand")
    liters = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True, verbose_name="Liter")
    cost = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True, verbose_name="Kosten (EUR)")
    fuel_type = models.CharField(max_length=25, blank=True, default="", verbose_name="Kraftstoff")
    place = models.CharField(max_length=60, blank=True, default="", verbose_name="Tankstelle")
    receipt = models.CharField(max_length=15, blank=True, default="", verbose_name="Beleg-Nr.")
    hours_start = models.DecimalField(
        max_digits=8, decimal_places=1, null=True, blank=True, verbose_name="Betriebsstunden Beginn"
    )
    hours = models.DecimalField(max_digits=8, decimal_places=1, null=True, blank=True, verbose_name="Betriebsstunden")
    responsible = models.CharField(max_length=30, blank=True, default="", verbose_name="Zuständig")
    due_date = models.DateField(null=True, blank=True, verbose_name="Erledigen bis")
    urgent = models.BooleanField(default=False, verbose_name="Dringend")
    state_text = models.CharField(max_length=30, blank=True, default="", verbose_name="Bearbeitungsstand")
    resolved = models.BooleanField(default=False, verbose_name="Behoben")
    notes = models.TextField(blank=True, default="", verbose_name="Bemerkung / Erläuterung")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Fahrzeug-Logbucheintrag"
        verbose_name_plural = "Fahrzeug-Logbuch"
        ordering = ["-date", "-pk"]
