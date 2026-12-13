"""Bekannte Auswahllisten: Anzeigename, Bereich, wo sie verwendet werden und (bei Geräten) welches Feld eines Stücks.

Listen, die hier fehlen (neue in MPF), werden trotzdem gezeigt - mit ihrem Schlüssel als Namen.
"""

GROUPS = {
    "FZG": "Fahrzeuge",
    "KLD": "Schutzkleidung",
    "GAS": "Atemschutz",
    "GSO": "Sonstige Geräte",
    "GSL": "Schläuche",
    "GEL": "Elektrogeräte",
    "GFU": "Funkgeräte",
    "GMP": "Medizinprodukte",
}
# Spalte in MPF → Feld am Stück, Name, wo verwendet
ASSET_FIELDS = {
    "BEZEICHNUNG": ("name", "Bezeichnungen", "Neues Stück, Bearbeiten (Bezeichnung)"),
    "TYP": ("model", "Typen", "Neues Stück, Bearbeiten (Typ / Modell)"),
    "GRUPPE": ("category", "Kategorien", "Neues Stück, Bearbeiten (Kategorie)"),
    "AKTIV_GRUND": ("retired_reason", "Aussonderungsgründe", "Aussondern (Grund)"),
    "STATUS": ("status_note", "Statustexte", "Status eines Stücks"),
    "STANDORT": ("location", "Standorte", "Neues Stück, Bearbeiten (Standort)"),
}
OTHER = {
    "PER_DIENSTGRAD": ("Dienstgrade", "Personen", "Mitglied → Werdegang, Listen"),
    "PER_DIENSTSTELLUNG": ("Dienststellungen", "Personen", "Mitglied → Werdegang"),
    "PER_EINHEITEN": ("Einheiten", "Personen", "Mitglied → Einheiten"),
    "PER_FUNKTIONEN": ("Funktionen", "Personen", "Sonderaufgaben am Mitglied"),
    "PER_STATUS": ("Status", "Personen", "Mitglied"),
    "PER_AKTIV_GRUND": ("Austrittsgründe", "Personen", "Mitglied → Austritt"),
    "PER_WETTK_STATUS": ("Wettkampf-Ebenen", "Personen", "Leistungsabzeichen (Kreis, Land, Bund)"),
    "PM_ANREDE": ("Anreden", "Allgemein", "Mitglieder, Eltern"),
    "PM_BUNDESLAND": ("Bundesländer", "Allgemein", "Adressen"),
    "PM_FAMSTAND": ("Familienstand", "Allgemein", "Mitglieder"),
    "PM_LAND": ("Länder", "Allgemein", "Adressen"),
    "PM_STAATSANG": ("Staatsangehörigkeiten", "Allgemein", "Mitglieder"),
    "PM_PRUEFPFLICHT": ("Prüfpflichten", "Geräte & PSA", "Stück (Prüfpflicht)"),
    "EIN_ALARMGEBER": ("Alarmgeber", "Einsätze", "Einsatzbericht"),
    "EIN_LEITUNG": ("Einsatzleiter", "Einsätze", "Einsatzbericht"),
    "LIF_ZUSTELL_GRUPPE": ("Lieferanten-Gruppen", "Allgemein", "Adressen/Lieferanten"),
}
SECTION_ORDER = ["Geräte & PSA", "Personen", "Einsätze", "Allgemein", "Weitere"]


def describe(key: str) -> dict:
    key = key.upper()
    prefix, _, column = key.partition("_")
    if prefix in GROUPS and column in ASSET_FIELDS:
        field, label, used_in = ASSET_FIELDS[column]
        return {
            "key": key,
            "label": f"{label} – {GROUPS[prefix]}",
            "section": "Geräte & PSA",
            "used_in": used_in,
            "asset_group": prefix,
            "asset_field": field,
        }
    if key in OTHER:
        label, section, used_in = OTHER[key]
        return {
            "key": key,
            "label": label,
            "section": section,
            "used_in": used_in,
            "asset_group": None,
            "asset_field": None,
        }
    return {"key": key, "label": key, "section": "Weitere", "used_in": "", "asset_group": None, "asset_field": None}


def known_keys():
    keys = [f"{group}_{column}" for group in GROUPS for column in ASSET_FIELDS]
    return keys + list(OTHER)


def asset_usage(key: str, values):
    """Wie oft jeder Wert an Stücken vorkommt (nur Geräte-Listen); sonst leer."""
    info = describe(key)
    if not info["asset_field"]:
        return {}
    from django.db.models import Count

    from equipment.models import Asset

    field = info["asset_field"]
    rows = (
        Asset.objects.filter(group__code=info["asset_group"], **{f"{field}__in": list(values)})
        .values_list(field)
        .annotate(n=Count("pk"))
        .order_by()
    )
    return dict(rows)


def rename_on_assets(key: str, old: str, new: str) -> int:
    """Umbenennen auch an allen Stücken (einzeln gespeichert, damit der Abgleich mit MPF mitläuft)."""
    info = describe(key)
    if not info["asset_field"] or not old or old == new:
        return 0
    from equipment.models import Asset

    field = info["asset_field"]
    changed = 0
    for asset in Asset.objects.filter(group__code=info["asset_group"], **{field: old}):
        setattr(asset, field, new)
        asset.save(update_fields=[field, "updated_at"])
        changed += 1
    return changed
