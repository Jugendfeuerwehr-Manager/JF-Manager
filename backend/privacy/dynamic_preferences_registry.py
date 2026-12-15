from dynamic_preferences.preferences import Section
from dynamic_preferences.registries import global_preferences_registry
from dynamic_preferences.types import BooleanPreference, IntegerPreference

from privacy.retention_settings import RETENTIONS

privacy = Section("privacy")

for _retention in RETENTIONS:
    global_preferences_registry.register(
        type(
            f"Retention_{_retention.name}",
            (IntegerPreference,),
            {
                "section": privacy,
                "name": _retention.name,
                "verbose_name": _retention.label,
                "help_text": _retention.help_text,
                "default": _retention.default,
            },
        )
    )


@global_preferences_registry.register
class EncryptEntryNotes(BooleanPreference):
    """Issue #58: texts of internal entries encrypted at rest; entries for parents always are."""

    section = privacy
    name = "encrypt_entry_notes"
    verbose_name = "Texte interner Einträge verschlüsseln"
    help_text = (
        "Einträge, die Eltern sehen, sind immer verschlüsselt. Ausgeschaltet bleiben interne Einträge "
        "im Klartext und sind in der Suche auffindbar. Umschalten stellt bestehende Einträge im Hintergrund um."
    )
    default = True
