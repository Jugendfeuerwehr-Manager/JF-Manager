"""Organisation name and colour for places outside the frontend (login page API, e-mails)."""

import re

DEFAULT_BRAND_COLOR = "#b91c1c"
DEFAULT_TITLE = "JF Manager"
LIGHT_TEXT, DARK_TEXT = "#ffffff", "#111827"


def brand_color(value):
    """Only a plain #rrggbb value reaches public pages and e-mails."""
    return value.lower() if isinstance(value, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", value) else DEFAULT_BRAND_COLOR


def _luminance(color):
    channels = [int(color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast(first, second):
    """WCAG contrast ratio of two #rrggbb colours."""
    low, high = sorted((_luminance(first), _luminance(second)))
    return (high + 0.05) / (low + 0.05)


def text_color_on(color):
    """White, or dark text where white would be hard to read (e.g. on a yellow brand colour)."""
    if contrast(color, LIGHT_TEXT) >= 4.5:
        return LIGHT_TEXT
    return max((LIGHT_TEXT, DARK_TEXT), key=lambda text: contrast(color, text))


def mail_branding():
    """Flat variables every mail layout and button can rely on."""
    from dynamic_preferences.registries import global_preferences_registry

    prefs = global_preferences_registry.manager()
    name = prefs["general__title"] or DEFAULT_TITLE
    color = brand_color(prefs["general__brand_color"])
    return {"site_name": name, "org": {"name": name, "color": color, "text_color": text_color_on(color)}}
