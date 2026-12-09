from django.apps import AppConfig


class EquipmentConfig(AppConfig):
    """Geräte & PSA: nummerierte Einzelstücke mit Prüfpflicht.

    Bewusst getrennt von der Kleiderkammer (``inventory``): dort zählen Mengen je Artikel/Größe/Lagerort,
    hier jedes Stück mit Nummer, Zuteilung und Prüfhistorie.
    """

    name = "equipment"
    verbose_name = "Geräte & PSA"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self):
        from equipment import signals  # noqa: F401 - Lagerplätze folgen den Lagerorten des Inventars
