"""Ablösung (Phase J): welche MPF-Module im JF Manager führend sind.

Liste in ``SyncJob.config["leading_modules"]``. Der Connector fragt sie ab (Lese-Aktion ``leading_modules``), setzt die
Rechte in MPF entsprechend und meldet das Ergebnis (``leading_applied``), das im Admin-Bereich angezeigt wird.
"""

from django.utils import timezone

from .rights_map import EQUIPMENT_MODULES

MODULES = [
    ("PER", "Personen (Einsatzabteilung)"),
    ("JUG", "Jugendfeuerwehr"),
    ("KIN", "Kinderfeuerwehr"),
    ("UPE", "Übungen Einsatzabteilung"),
    ("UJU", "Übungen Jugend"),
    ("UKI", "Übungen Kinder"),
    ("KLD", "Kleiderkammer"),
    ("GAS", "Atemschutz"),
    ("GSO", "Sonstige Geräte"),
    ("GSL", "Schläuche"),
    ("GEL", "Elektrische Geräte"),
    ("GFU", "Funkgeräte"),
    ("GMP", "Medizinprodukte"),
    ("FZG", "Fahrzeuge"),
    ("ADR", "Adressen"),
    ("LIF", "Lieferanten"),
    ("EIW", "Einweisungen"),
]
_KNOWN = {code for code, _ in MODULES} | set(EQUIPMENT_MODULES)


def clean_modules(value):
    if not isinstance(value, list):
        return []
    return sorted({str(v).strip().upper() for v in value if str(v).strip().upper() in _KNOWN})


def leading_modules(job):
    return {"modules": (job.config or {}).get("leading_modules", [])}


def report_applied(job, payload):
    """Ergebnis des Connectors: je Modul Anzahl gesetzter Rechte und betroffener Benutzer."""
    applied = {
        str(code).upper(): {"rows": int(info.get("rows", 0)), "users": int(info.get("users", 0))}
        for code, info in (payload.get("modules") or {}).items()
        if isinstance(info, dict)
    }
    job.config = {**(job.config or {}), "leading_applied": {"modules": applied, "at": timezone.now().isoformat()}}
    job.save(update_fields=["config", "updated_at"])
    return {"ok": True}
