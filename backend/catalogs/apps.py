from django.apps import AppConfig


class CatalogsConfig(AppConfig):
    """Auswahllisten (Vorschlagswerte für Felder wie Bezeichnung, Typ, Aussonderungsgrund, Dienstgrad, Einheit).

    Entspricht den Vorgabelisten von MP-FEUER (``PAR_VORGABE``) und wird mit ihnen abgeglichen.
    """

    name = "catalogs"
    verbose_name = "Auswahllisten"
    default_auto_field = "django.db.models.BigAutoField"
