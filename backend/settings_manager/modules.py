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


MODULES = (
    Module(
        "equipment",
        "Geräte & PSA",
        "Nummerierte Geräte, Schutzausrüstung und Fahrzeuge mit Prüffristen, Prüfberichten und Tank-PIN.",
        ("/api/v1/equipment/", "/api/v1/catalogs/"),
    ),
    Module(
        "mp_feuer",
        "MP-FEUER-Anbindung",
        "Abgleich mit MP-FEUER über den Connector und Übernahme der MP-FEUER-Benutzer. "
        "Ausgeschaltet nimmt der JF Manager keine Connector-Verbindung mehr an.",
        ("/api/v1/sync-accounts/", "/api/v1/connector/"),
    ),
    Module(
        "annual_report",
        "Jahresmeldung",
        "Statistik-Jahresmeldung an den Verband (Jugendfeuerwehr).",
        ("/api/v1/membership/annual-reports/", "/api/v1/membership/statistics-profiles/"),
    ),
)
BY_KEY = {module.key: module for module in MODULES}


def is_enabled(key):
    """Unknown keys count as on; a preference that cannot be read never switches a module off."""
    try:
        return bool(global_preferences_registry.manager()[f"{SECTION}__{key}"])
    except Exception:
        return True


def enabled_modules():
    return {module.key: is_enabled(module.key) for module in MODULES}


def disabled_prefix(path):
    for module in MODULES:
        if path.startswith(module.api_prefixes) and not is_enabled(module.key):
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
