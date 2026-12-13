from django.apps import AppConfig


class ContactsConfig(AppConfig):
    """Adressbuch (Firmen, Behörden, Hersteller, Prüfstellen, Lieferanten) und Orte.

    Entspricht ``ADR_STAMM``/``LIF_STAMM``/``PAR_ORT`` in MPF und wird mit ihnen abgeglichen.
    """

    name = "contacts"
    verbose_name = "Adressbuch"
    default_auto_field = "django.db.models.BigAutoField"
