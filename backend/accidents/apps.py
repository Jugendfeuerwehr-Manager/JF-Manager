from django.apps import AppConfig


class AccidentsConfig(AppConfig):
    """Unfallmeldungen: Verletzungen aus Einsatz oder Dienst, verschlüsselt und nur mit eigenem Recht lesbar."""

    name = "accidents"
    verbose_name = "Unfallmeldungen"
    default_auto_field = "django.db.models.BigAutoField"
