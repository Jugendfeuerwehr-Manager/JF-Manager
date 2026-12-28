"""Auswertung der Einsätze eines Jahres und Aufstellung für den Kostenersatz (ohne Namen)."""

from collections import Counter
from datetime import timedelta

from django.db.models import Prefetch
from django.utils import timezone

from operations.crew import people_count, person_key
from operations.models import Operation, OperationPerson


def _hours(delta):
    return round(delta.total_seconds() / 3600, 2)


def _line_times(operation):
    """Zeitraum je Fahrzeug; ohne Statuszeiten gilt der Einsatz selbst."""
    return {
        line.vehicle_id: (line.departed_at or operation.alarm_at, line.returned_at or operation.ended_at)
        for line in operation.vehicles.all()
    }


def _merged(spans):
    """Überlappende Abschnitte einer Person nur einmal zählen."""
    total, end = timedelta(0), None
    for start, stop in sorted(spans):
        if end is not None and start < end:
            start = end
        if stop > start:
            total += stop - start
            end = stop
    return total


def person_hours(operation):
    """``{Person: Dauer}``; Abschnitte ohne Ende zählen nicht."""
    times, spans = _line_times(operation), {}
    for person in operation.people.all():
        start, stop = times.get(person.vehicle_id, (operation.alarm_at, operation.ended_at))
        start, stop = person.started_at or start, person.ended_at or stop
        if start and stop:
            spans.setdefault(person_key(person), []).append((start, stop))
    return {member_id: _merged(rows) for member_id, rows in spans.items()}


def year_statistics(operations, year):
    rows = list(
        operations.filter(alarm_at__year=year).prefetch_related(
            "vehicles", Prefetch("people", queryset=OperationPerson.objects.only(*_PERSON_FIELDS))
        )
    )
    kinds, months, by_kind_hours = Counter(), Counter(), Counter()
    people_hours, respiratory = timedelta(0), 0
    for operation in rows:
        kind = operation.kind or "Ohne Einsatzart"
        hours = sum(person_hours(operation).values(), timedelta(0))
        kinds[kind] += 1
        by_kind_hours[kind] += hours.total_seconds()
        months[timezone.localtime(operation.alarm_at).month] += 1
        people_hours += hours
        respiratory += sum(1 for person in operation.people.all() if person.respiratory)
    return {
        "year": year,
        "operations": len(rows),
        "person_hours": _hours(people_hours),
        "respiratory_uses": respiratory,
        "people_rescued": sum(operation.rescued_people or 0 for operation in rows),
        "kinds": [
            {"kind": kind, "count": count, "person_hours": _hours(timedelta(seconds=by_kind_hours[kind]))}
            for kind, count in kinds.most_common()
        ],
        "months": [{"month": month, "count": months[month]} for month in range(1, 13)],
    }


_PERSON_FIELDS = ("operation_id", "member_id", "person_name", "vehicle_id", "started_at", "ended_at", "respiratory")


def _stamp(value):
    return f"{timezone.localtime(value):%d.%m.%Y %H:%M}" if value else ""


def _number(value):
    return f"{value:.2f}".replace(".", ",")


def cost_rows(operation: Operation):
    """Zeilen ``[Art, Bezeichnung, Von, Bis, Menge, Einheit]``. Bewertet und berechnet wird außerhalb."""
    yield ["Art", "Bezeichnung", "Von", "Bis", "Menge", "Einheit"]
    for line in operation.vehicles.all():
        start, stop = line.departed_at or operation.alarm_at, line.returned_at or operation.ended_at
        hours = _number(_hours(stop - start)) if stop else ""
        yield ["Fahrzeug", line.vehicle.name, _stamp(start), _stamp(stop), hours, "Stunden"]
        if line.kilometres is not None:
            yield ["Strecke", line.vehicle.name, "", "", _number(line.kilometres), "km"]
    hours = person_hours(operation)
    total = _number(_hours(sum(hours.values(), timedelta(0))))
    yield ["Einsatzkräfte", f"{people_count(operation)} Personen", "", "", total, "Stunden"]
    for unit in operation.units.all():
        yield ["Fremde Einheit", unit.name, "", "", unit.leaders + unit.crew, "Personen"]
    for used in operation.equipment.all():
        yield ["Gerät", used.asset.name, "", "", _number(used.quantity), "Stück"]
