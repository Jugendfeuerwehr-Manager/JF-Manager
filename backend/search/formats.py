"""How providers write dates and long texts."""

from datetime import datetime

from django.utils import timezone
from django.utils.formats import date_format
from django.utils.text import Truncator

TEXT_LENGTH = 200


def day(value):
    if not value:
        return ""
    if isinstance(value, datetime):
        value = timezone.localtime(value)
    return date_format(value, "d.m.Y")


def appointment(start, end=None):
    """Weekday, date and time span of two datetimes."""
    start = timezone.localtime(start)
    text = date_format(start, "D, d.m.Y, H:i")
    if end is None:
        return f"{text} Uhr"
    end = timezone.localtime(end)
    if end.date() == start.date():
        return f"{text}–{date_format(end, 'H:i')} Uhr"
    return f"{text} bis {date_format(end, 'D, d.m.Y, H:i')} Uhr"


def excerpt(text):
    return Truncator(" ".join((text or "").split())).chars(TEXT_LENGTH)


def joined(*parts):
    return " · ".join(str(part) for part in parts if part)
