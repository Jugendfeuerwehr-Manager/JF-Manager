"""Fälligkeiten berechnen - nach derselben Regel wie MP-FEUER.

MP-FEUER legt beim Abschluss einer Prüfung den nächsten Termin als offenen Eintrag an (``OK = 0`` ohne Handzeichen).
Darum gilt je Stück und Prüfart der jüngste Eintrag:

* offen (geplant) oder nicht bestanden → fällig an dessen Datum,
* bestanden mit „gültig bis“ → fällig an diesem Datum,
* bestanden ohne „gültig bis“ → Intervall der Prüfart ab Prüfdatum, sonst keine Fälligkeit (z. B. „nach Gebrauch“).

Ausgesonderte Stücke haben keine Fälligkeiten.
"""

import calendar
from datetime import date, timedelta

from django.db import transaction

from .models import Asset, AssetInspection, InspectionSchedule, InspectionType

BUCKETS = (
    ("overdue", "Überfällig"),
    ("7", "In 7 Tagen"),
    ("30", "In 30 Tagen"),
    ("90", "In 90 Tagen"),
    ("later", "Später"),
)


def add_interval(start: date, value: int, unit: str) -> date:
    if unit == InspectionType.Unit.DAY:
        return start + timedelta(days=value)
    if unit == InspectionType.Unit.WEEK:
        return start + timedelta(weeks=value)
    months = value * 12 if unit == InspectionType.Unit.YEAR else value
    year, month = divmod(start.month - 1 + months, 12)
    year += start.year
    month += 1
    return date(year, month, min(start.day, calendar.monthrange(year, month)[1]))


def next_due(latest: AssetInspection) -> date | None:
    if latest.result != AssetInspection.Result.PASSED:
        return latest.date
    if latest.valid_until:
        return latest.valid_until
    inspection_type = latest.type
    if inspection_type and inspection_type.interval_value and inspection_type.interval_unit:
        return add_interval(latest.date, inspection_type.interval_value, inspection_type.interval_unit)
    return None


def _schedule_key(inspection):
    """Prüfart wie in MP-FEUER ohne Beachtung von Groß-/Kleinschreibung („hu“ = „HU“)."""
    code = (inspection.code or "").strip().upper()
    return code or (f"type:{inspection.type_id}" if inspection.type_id else "")


def recompute(asset_ids):
    """Fälligkeiten der angegebenen Stücke neu aufbauen (idempotent, eine Transaktion)."""
    asset_ids = list(set(asset_ids))
    if not asset_ids:
        return
    with transaction.atomic():
        InspectionSchedule.objects.filter(asset_id__in=asset_ids).delete()
        active = set(
            Asset.objects.filter(pk__in=asset_ids).exclude(status=Asset.Status.RETIRED).values_list("pk", flat=True)
        )
        latest, last_passed = {}, {}
        inspections = (
            AssetInspection.objects.filter(asset_id__in=active, kind=InspectionType.Kind.INSPECTION)
            .select_related("type")
            .order_by("asset_id", "date", "pk")
        )
        for inspection in inspections:
            key = (inspection.asset_id, _schedule_key(inspection))
            latest[key] = inspection
            if inspection.result == AssetInspection.Result.PASSED:
                last_passed[key] = inspection.date
        rows = []
        for (asset_id, key), inspection in latest.items():
            due = next_due(inspection)
            if due is None:
                continue
            rows.append(
                InspectionSchedule(
                    asset_id=asset_id,
                    type_id=inspection.type_id,
                    code=key[:20],
                    title=inspection.title
                    or (inspection.type.name if inspection.type else inspection.code)
                    or "Prüfung",
                    due_date=due,
                    last_date=last_passed.get((asset_id, key)),
                    last_result=inspection.result,
                    source=inspection,
                )
            )
        InspectionSchedule.objects.bulk_create(rows, batch_size=500)


def bucket_for(due: date, today: date) -> str:
    days = (due - today).days
    if days < 0:
        return "overdue"
    if days <= 7:
        return "7"
    if days <= 30:
        return "30"
    if days <= 90:
        return "90"
    return "later"


def bucket_range(bucket: str, today: date):
    """Datumsfilter für einen Fälligkeitsbereich (kumulativ: „30 Tage“ enthält „7 Tage“, nicht aber Überfälliges)."""
    if bucket == "overdue":
        return {"due_date__lt": today}
    if bucket in {"7", "30", "90"}:
        return {"due_date__gte": today, "due_date__lte": today + timedelta(days=int(bucket))}
    if bucket == "later":
        return {"due_date__gt": today + timedelta(days=90)}
    return {}


def recompute_all():
    ids = list(Asset.objects.values_list("pk", flat=True))
    for start in range(0, len(ids), 500):
        recompute(ids[start : start + 500])
