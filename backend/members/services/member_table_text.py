"""Cell texts of the installation-dependent member columns in the Excel export."""

from datetime import date


def extra_field_text(value):
    if value is None:
        return ""
    if isinstance(value, bool):
        return "Ja" if value else "Nein"
    return value


def _day(value: date) -> str:
    return value.strftime("%d.%m.%Y")


def _with_expiry(text, row):
    if row["date_expires"] is None:
        return text
    if row["state"] == "expired":
        return f"{text} (abgelaufen am {_day(row['date_expires'])})"
    return f"{text} (bis {_day(row['date_expires'])})"


def qualification_text(column, rows):
    """``rows`` of ``qualification_overview``; ``None`` (no right) stays empty instead of "Nein"."""
    if rows is None:
        return ""
    if column == "qualifications":
        return ", ".join(_with_expiry(row["name"], row) for row in rows if row["held"])
    type_id = int(column.removeprefix("qualification."))
    row = next((row for row in rows if row["type"] == type_id), None)
    if row is None:
        return "Nein"
    return _with_expiry("Nein" if row["state"] == "expired" else "Ja", row)
