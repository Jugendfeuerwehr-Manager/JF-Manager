from dynamic_preferences.preferences import Section
from dynamic_preferences.registries import global_preferences_registry
from dynamic_preferences.types import BooleanPreference

from settings_manager.modules import MODULES, SECTION

modules = Section(SECTION)

# One switch per optional module; existing features on by default, new opt-in features (e.g. PDF annotations) off.
for _module in MODULES:
    global_preferences_registry.register(
        type(
            f"Module_{_module.key}",
            (BooleanPreference,),
            {
                "section": modules,
                "name": _module.key,
                "default": _module.default,
                "verbose_name": _module.label,
                "required": False,
            },
        )
    )
