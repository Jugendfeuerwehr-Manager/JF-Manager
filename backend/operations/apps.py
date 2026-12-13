from django.apps import AppConfig


class OperationsConfig(AppConfig):
    """Einsätze (mit Atemschutz-Dokumentation nach FwDV 7) und Einweisungen."""

    name = "operations"
    verbose_name = "Einsätze und Einweisungen"
    default_auto_field = "django.db.models.BigAutoField"
