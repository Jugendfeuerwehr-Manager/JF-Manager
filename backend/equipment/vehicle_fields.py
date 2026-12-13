"""Fahrzeugdaten (MPF ``FZG_STAMM``) und Medizinprodukt-Angaben (``GMP_STAMM``) über die allgemeinen Stammdaten hinaus.

Gespeichert in ``Asset.details`` (nur bei Fahrzeugen und Medizinprodukten). Die Tank-PIN (``FZG_TANKPIN``) wird bewusst nie übernommen.
"""

# (Schlüssel, Bezeichnung, Spalte in MPF ohne Präfix, Art, max. Länge / Einheit, Abschnitt)
VEHICLE_FIELDS = [
    ("call_sign", "Funkrufname", "RUFNAME", "text", 30, "Einsatz"),
    ("crew", "Besatzung", "BESATZUNG", "int", None, "Einsatz"),
    ("licence", "Führerscheinklasse", "FUEHRERSCHEIN", "text", 15, "Einsatz"),
    ("fms_id", "FMS-Kennung", "FMS_ID", "text", 40, "Einsatz"),
    ("first_registration", "Erstzulassung", "ERSTZULASS_DAT", "date", None, "Zulassung"),
    ("chassis_maker", "Fahrgestell-Hersteller", "HERST_FAHRG", "text", 30, "Zulassung"),
    ("chassis_number", "Fahrgestellnummer", "FAHRG_NR", "text", 25, "Zulassung"),
    ("registration_doc", "Zulassungsbescheinigung II", "KFZ_BRIEF", "text", 25, "Zulassung"),
    ("registration_card", "Zulassungsbescheinigung I", "KFZ_SCHEIN", "text", 25, "Zulassung"),
    ("body_maker", "Aufbau-Hersteller", "HERST_AUFBAU", "text", 30, "Technik"),
    ("body_type", "Aufbau", "AUFBAU_TYP", "text", 30, "Technik"),
    ("power_kw", "Leistung (kW)", "LEISTUNG_KW", "text", 30, "Technik"),
    ("displacement", "Hubraum (cm³)", "HUBRAUM", "decimal", None, "Technik"),
    ("fuel", "Kraftstoff", "KRAFTSTOFF", "text", 25, "Technik"),
    ("drive", "Antrieb", "ANTRIEB", "text", 30, "Technik"),
    ("gearbox", "Getriebe", "GETRIEBE", "text", 30, "Technik"),
    ("empty_weight", "Leergewicht (kg)", "LEERGEWICHT", "decimal", None, "Maße"),
    ("total_weight", "Zul. Gesamtgewicht (kg)", "GESAMTGEWICHT", "decimal", None, "Maße"),
    ("length", "Länge (mm)", "LAENGE", "decimal", None, "Maße"),
    ("width", "Breite (mm)", "BREITE", "decimal", None, "Maße"),
    ("height", "Höhe (mm)", "HOEHE", "decimal", None, "Maße"),
    ("tyres_front", "Reifen vorne", "REIFEN_V", "text", 25, "Reifen & Batterie"),
    ("pressure_front", "Reifendruck vorne (bar)", "REIFEN_DRUCK_V", "decimal", None, "Reifen & Batterie"),
    ("tyres_rear", "Reifen hinten", "REIFEN_H", "text", 25, "Reifen & Batterie"),
    ("pressure_rear", "Reifendruck hinten (bar)", "REIFEN_DRUCK_H", "decimal", None, "Reifen & Batterie"),
    ("battery", "Batterie", "BATTERIE", "text", 25, "Reifen & Batterie"),
    ("colour_code", "Farbcode", "FARBCODE", "text", 25, "Technik"),
    ("fuel_card", "Tankkarte", "TANKKARTE", "text", 30, "Einsatz"),
]
KEYS = {key for key, *_ in VEHICLE_FIELDS}

# Medizinprodukte (MPF-Gruppe ``GMP``): Angaben für das Bestandsverzeichnis nach Medizinprodukte-Betreiberverordnung.
MEDICAL_FIELDS = [
    ("ce_number", "CE-Kennnummer (benannte Stelle)", "CE_NUMMER", "text", 4, "Medizinprodukt"),
    ("device_class", "Risikoklasse", "KLASSE", "text", 30, "Medizinprodukt"),
    ("norm", "Norm", "NORM", "text", 30, "Medizinprodukt"),
    ("umdns", "Nomenklatur (UMDNS)", "UMDNS", "text", 100, "Medizinprodukt"),
    ("firmware", "Firmware / Software", "FIRMWARE", "text", 30, "Medizinprodukt"),
    ("intended_use", "Verwendung", "VERWENDUNG", "text", 30, "Medizinprodukt"),
]
MEDICAL_GROUP = "GMP"


def fields_for(asset_or_code):
    """Zusatzfelder einer Gerätegruppe: Fahrzeuge bzw. Medizinprodukte, sonst keine."""
    code = (
        asset_or_code if isinstance(asset_or_code, str) else getattr(getattr(asset_or_code, "group", None), "code", "")
    )
    kind = "" if isinstance(asset_or_code, str) else getattr(getattr(asset_or_code, "group", None), "kind", "")
    if kind == "vehicle" or code == "FZG":
        return VEHICLE_FIELDS
    if (code or "").upper() == MEDICAL_GROUP:
        return MEDICAL_FIELDS
    return []


def clean_details(value, fields=None):
    """Nur bekannte Felder; Zahlen als Zahl, Datum als ISO-Text, leere Werte weg."""
    from datetime import date
    from decimal import Decimal, InvalidOperation

    from rest_framework.exceptions import ValidationError

    if not isinstance(value, dict):
        raise ValidationError("Weitere Daten müssen ein Objekt sein.")
    cleaned = {}
    spec = {key: (label, kind, size) for key, label, _col, kind, size, _sec in (fields or VEHICLE_FIELDS)}
    for key, raw in value.items():
        if key not in spec or raw in (None, ""):
            continue
        label, kind, size = spec[key]
        try:
            if kind == "int":
                cleaned[key] = int(raw)
            elif kind == "decimal":
                cleaned[key] = float(Decimal(str(raw).replace(",", ".")))
            elif kind == "date":
                cleaned[key] = date.fromisoformat(str(raw)[:10]).isoformat()
            else:
                text = str(raw).strip()
                if size and len(text) > size:
                    raise ValidationError(f"{label}: höchstens {size} Zeichen (wie in MPF).")
                cleaned[key] = text
        except (ValueError, InvalidOperation) as exc:
            raise ValidationError(f"{label}: „{raw}“ ist ungültig.") from exc
    return cleaned


def field_spec(fields=None):
    return [
        {"key": key, "label": label, "kind": kind, "max_length": size if kind == "text" else None, "section": section}
        for key, label, _col, kind, size, section in (VEHICLE_FIELDS if fields is None else fields)
    ]
