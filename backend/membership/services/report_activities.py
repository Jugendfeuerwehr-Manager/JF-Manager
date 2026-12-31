"""Activities of the DJF annual report: the portal pages "Aktivitäten" and "Aktivitäten Anzahl".

The numbers come from the services (``report_category``, ``report_topics``). A value entered by hand
always wins, because not every group keeps a service book.
"""

from datetime import timedelta

from django.db.models import Count, Q
from django.utils import timezone

from servicebook.models import GROUP_EVENINGS, Attendance, ReportCategory, ReportTopic
from servicebook.report_services import department_report_services

#: Questions no single service answers.
SITUATION_ROWS = [
    ("too_many_applicants", "Sonstiges: JF hat mehr Interessierte, als sie aufnehmen kann"),
    ("too_few_members", "Sonstiges: JF hat Nachwuchssorgen"),
    ("too_few_supervisors", "Sonstiges: JF hat zu wenig Betreuer:innen"),
    ("own_speaker", "Sonstiges: JF hat einen eigenen Sprecher:in"),
]
ANSWER_ROWS = [*ReportTopic.choices, *SITUATION_ROWS]

COUNT_ROWS = [
    *((category.value, f"Anzahl Gruppenabende pro Jahr / {category.label}") for category in GROUP_EVENINGS),
    ("duration", "Durchschn. Dauer je Gruppenabend in Minuten"),
    ("preparation", "Durchschn. Dauer Vorbereitung/Nachbereitung je Gruppenabend in Minuten"),
    ("supervisors_per_evening", "Durchschn. Anzahl der Betreuer:innen je Gruppenabend"),
    ("day_events", "Anzahl Tagesveranstaltungen pro Jahr / Sonderveranstaltungen"),
    (
        "other_hours",
        "Anzahl der Stunden für sonstige Arbeit auf dieser Ebene inkl. Betreuer:innen bzw. Stellvertreter:innen",
    ),
]


def _average(values):
    values = list(values)
    return round(sum(values) / len(values)) if values else None


def _days(service):
    """Calendar days of a service; one that ends at midnight does not reach into the next day."""
    first = timezone.localtime(service.start).date()
    last = max(first, timezone.localtime(service.end - timedelta(microseconds=1)).date())
    return {first + timedelta(days=offset) for offset in range((last - first).days + 1)}


def _counts(department, services):
    evenings = [service for service in services if service.report_category in GROUP_EVENINGS]
    counts = {
        category.value: sum(service.report_category == category for service in evenings) for category in GROUP_EVENINGS
    }
    counts["duration"] = _average((service.end - service.start).total_seconds() / 60 for service in evenings)
    # At a service of the whole organisation the team of every department is recorded together.
    counts["supervisors_per_evening"] = _average(
        service.team for service in evenings if service.team and service.department_id == department.pk
    )
    events = [_days(service) for service in services if service.report_category == ReportCategory.DAY_EVENT]
    counts["day_events"] = len(set().union(*events))
    return counts


def compute_activities(department, year):
    """What the services say, before any value entered by hand."""
    services = list(
        department_report_services(department, year).annotate(
            team=Count("staff_attendances", filter=Q(staff_attendances__state=Attendance.STATES[0][0]))
        )
    )
    counts = _counts(department, services)
    topics = {key: sum(key in service.report_topics for service in services) for key in ReportTopic.values}
    return {
        "activities": [
            {"key": key, "label": label, "services": topics.get(key), "computed": True if topics.get(key) else None}
            for key, label in ANSWER_ROWS
        ],
        "activity_counts": [{"key": key, "label": label, "computed": counts.get(key)} for key, label in COUNT_ROWS],
        "unassigned_services": sum(not service.report_category for service in services),
    }


def _with_value(rows, entered):
    result = []
    for row in rows:
        manual = entered.get(row["key"])
        result.append({**row, "manual": manual, "value": row["computed"] if manual is None else manual})
    return result


def apply_manual(data, manual):
    """Put the entered values over the computed ones; ``value`` is what belongs into the portal."""
    data["manual"] = manual
    data["activities"] = _with_value(data["activities"], manual.get("answers") or {})
    data["activity_counts"] = _with_value(data["activity_counts"], manual.get("counts") or {})
    data["open"] = {
        "services": data["unassigned_services"],
        "activities": sum(row["value"] is None for row in data["activities"]),
        "activity_counts": sum(row["value"] is None for row in data["activity_counts"]),
        "supervisors": int(not (manual.get("supervisors") or {}).get("total")),
        "under_27": int(manual.get("under_27") is None),
    }
    return data
