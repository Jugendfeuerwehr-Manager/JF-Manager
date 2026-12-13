from django.apps import AppConfig


class AwardsConfig(AppConfig):
    """Ehrungen und Beförderungen: Regeln (aus MPF) und Liste der fälligen Mitglieder."""

    name = "awards"
    verbose_name = "Ehrungen und Beförderungen"
    default_auto_field = "django.db.models.BigAutoField"
