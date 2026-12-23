"""Texts of push messages (NOTIF-03, issue #57).

A lock screen may be read by anybody: these texts carry the title and the time of a service, never
a person's name. Inbox titles do contain names, so they must not be used for push. The organisation
can leave the title out (``service__push_show_title``), because staff type it freely.
"""

from django.utils import timezone

WEEKDAYS = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]
MAX_LENGTH = 300


def show_titles():
    from dynamic_preferences.registries import global_preferences_registry

    return bool(global_preferences_registry.manager()["service__push_show_title"])


def _describe(title, day, clock):
    when = f"{WEEKDAYS[day.weekday()]} {day:%d.%m.}" + (f", {clock:%H:%M} Uhr" if clock else "")
    title = (title or "").strip()
    return f"{title} · {when}" if title and show_titles() else when


def session_push_text(lead, session, suffix=""):
    """``Bitte um Rückmeldung: Dienstabend · Mi 13.01., 19:00 Uhr``; ``suffix`` is a further sentence."""
    lead = lead if lead.endswith("?") else f"{lead}:"
    text = f"{lead} {_describe(session.title, session.date, session.start_time)}"
    return (f"{text}. {suffix}" if suffix else text)[:MAX_LENGTH]


def service_push_text(service):
    start = timezone.localtime(service.start)
    return f"Dienst angelegt oder geändert: {_describe(service.topic, start.date(), start.time())}"[:MAX_LENGTH]
