"""Optional modules an organisation can switch off (CFG-MOD).

Fire-brigade-specific areas are not useful for every organisation, e.g. a sports club. A switched-off module
disappears from the interface and its API answers 404, so it is really off rather than only hidden. The data stays in
the database; switching the module on again shows it unchanged.
"""

from dataclasses import dataclass

from django.http import JsonResponse
from dynamic_preferences.registries import global_preferences_registry

SECTION = "modules"


@dataclass(frozen=True)
class Module:
    key: str
    label: str
    help: str
    api_prefixes: tuple[str, ...]
    default: bool = True


MODULES = (
    Module(
        "equipment",
        "Geräte & PSA",
        "Nummerierte Geräte, Schutzausrüstung und Fahrzeuge mit Prüffristen, Prüfberichten und Tank-PIN.",
        ("/api/v1/equipment/", "/api/v1/catalogs/"),
    ),
    Module(
        "operations",
        "Einsätze",
        "Einsätze anlegen, Kräfte buchen sich am Handy selbst ein, die Einsatzleitung bestätigt Atemschutz und "
        "schließt ab.",
        ("/api/v1/operations/",),
    ),
    Module(
        "briefings",
        "Einweisungen",
        "Unterweisungen mit Wiederholungsdatum und Rückmeldung der Teilnehmenden.",
        ("/api/v1/operations/briefings/",),
    ),
    Module(
        "awards",
        "Ehrungen & Beförderungen",
        "Wer in einem Jahr für eine Ehrung oder Beförderung fällig ist – nach den Regeln aus MPF.",
        ("/api/v1/awards/",),
    ),
    Module(
        "contacts",
        "Adressbuch",
        "Behörden, Firmen, Hersteller, Prüfstellen und Lieferanten – auch als Auswahl für Hersteller und Lieferant "
        "bei Geräten.",
        ("/api/v1/contacts/",),
    ),
    Module(
        "mpf",
        "MPF-Anbindung",
        "Abgleich mit MPF über den Connector und Übernahme der MPF-Benutzer. "
        "Ausgeschaltet nimmt der JF Manager keine Connector-Verbindung mehr an.",
        ("/api/v1/sync-accounts/", "/api/v1/connector/"),
    ),
    Module(
        "annual_report",
        "Jahresmeldung",
        "Statistik-Jahresmeldung an den Verband (Jugendfeuerwehr).",
        ("/api/v1/membership/annual-reports/", "/api/v1/membership/statistics-profiles/"),
    ),
    Module(
        "pdf_annotations",
        "PDF-Markierungen",
        "PDF-Dokumente in der Vorschau markieren und kommentieren – nur für Personen, die das Dokument ändern dürfen. "
        "Gespeichert wird als bearbeitete Kopie oder als neue Version; frühere Versionen bleiben erhalten.",
        (),
        default=False,
    ),
)
BY_KEY = {module.key: module for module in MODULES}


def is_enabled(key):
    """A preference that cannot be read falls back to the module's default (unknown keys count as on)."""
    try:
        return bool(global_preferences_registry.manager()[f"{SECTION}__{key}"])
    except Exception:
        module = BY_KEY.get(key)
        return module.default if module else True


def enabled_modules():
    return {module.key: is_enabled(module.key) for module in MODULES}


def owning_module(path):
    """The module whose most specific API prefix matches, e.g. /operations/briefings/ belongs to the briefings
    module even though it also starts with the operations prefix."""
    best, length = None, -1
    for module in MODULES:
        for prefix in module.api_prefixes:
            if path.startswith(prefix) and len(prefix) > length:
                best, length = module, len(prefix)
    return best


def disabled_prefix(path):
    module = owning_module(path)
    if module is not None and not is_enabled(module.key):
        return module
    return None


class ModuleSwitchMiddleware:
    """Answers 404 for the API of a switched-off module."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path.startswith("/api/v1/"):
            module = disabled_prefix(request.path)
            if module is not None:
                return JsonResponse(
                    {"detail": f"Das Modul „{module.label}“ ist ausgeschaltet.", "code": "module_disabled"},
                    status=404,
                )
        return self.get_response(request)
