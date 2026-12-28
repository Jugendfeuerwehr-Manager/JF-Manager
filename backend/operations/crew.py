"""Kräfte am Einsatz: Abschnitte je Person, Sitzplan eines Fahrzeugs, Stärke."""

from django.db import transaction
from rest_framework.exceptions import ValidationError

from operations.models import OperationPerson
from operations.seats import STANDARD_LABELS, seats_for

FORMER = "Ehemaliges Mitglied"


def seats_on(line):
    """Plätze eines Fahrzeugs im Einsatz. Besetzte Plätze bleiben, auch wenn der Sitzplan sich inzwischen geändert hat."""
    seats = [dict(seat) for seat in seats_for(line.vehicle)]
    known = {seat["key"] for seat in seats}
    last = max(seat["row"] for seat in seats) + 1
    for person in line.operation.people.filter(vehicle_id=line.vehicle_id).exclude(seat="").order_by("pk"):
        if person.seat in known:
            continue
        known.add(person.seat)
        seats.append({"key": person.seat, "label": seat_label(person), "row": last, "respiratory": False})
    return seats


def seat_label(person):
    return person.seat_label or STANDARD_LABELS.get(person.seat, "")


def person_name(person):
    """Name am Einsatz; er bleibt auch, wenn das Mitglied inzwischen anonymisiert ist."""
    if person.member_id is None:
        return person.person_name or FORMER
    return f"{person.member.name} {person.member.lastname}".strip()


def person_key(person):
    return person.member_id or person.person_name


def people_count(operation):
    return len({person_key(person) for person in operation.people.all()})


def ensure_new_section(operation, member, *, additional):
    """Ein zweiter Abschnitt derselben Person nur ausdrücklich - sonst war es ein versehentlicher Doppeleintrag."""
    if additional or not operation.people.filter(member=member).exists():
        return
    raise ValidationError(
        {"member": "Die Person ist schon eingetragen. Für einen zweiten Abschnitt bitte „Weiterer Abschnitt“ wählen."}
    )


def _check_plan(seats, plan, members):
    used_seats, used_members = set(), set()
    for entry in plan:
        if entry["seat"] not in seats or entry["seat"] in used_seats:
            raise ValidationError({"crew": "Diesen Sitzplatz gibt es nicht oder er ist doppelt besetzt."})
        if entry["member"] not in members:
            raise ValidationError({"crew": "Diese Person kann hier nicht eingetragen werden."})
        if entry["member"] in used_members:
            raise ValidationError({"crew": "Eine Person kann nur auf einem Platz sitzen."})
        used_seats.add(entry["seat"])
        used_members.add(entry["member"])


def _check_other_vehicle(operation, operation_vehicle, plan):
    """Wer schon auf einem anderen Fahrzeug sitzt, braucht dort eine Zeit „Bis“, sonst zählt die Person doppelt."""
    busy = operation.people.filter(
        member_id__in=[entry["member"] for entry in plan], vehicle__isnull=False, ended_at__isnull=True
    ).exclude(vehicle_id=operation_vehicle.vehicle_id)
    person = busy.select_related("member", "vehicle").first()
    if person is not None and not all(entry.get("switched") for entry in plan if entry["member"] == person.member_id):
        name = person_name(person)
        raise ValidationError({"crew": f"{name} sitzt schon auf {person.vehicle.name}. Fahrzeugwechsel bestätigen."})


@transaction.atomic
def save_plan(operation, operation_vehicle, plan, members):
    """Sitzplan übernehmen: ``[{"seat", "member", "switched"?}]``. Wer fehlt, verlässt das Fahrzeug.

    Abschnitte mit bestätigtem Atemschutz bleiben immer stehen, sie sind ein Nachweis.
    """
    labels = {seat["key"]: seat["label"] for seat in seats_on(operation_vehicle)}
    _check_plan(labels, plan, members)
    _check_other_vehicle(operation, operation_vehicle, plan)
    current = {
        person.member_id: person
        for person in operation.people.filter(vehicle_id=operation_vehicle.vehicle_id, member__isnull=False).order_by(
            "-pk"
        )
    }
    wanted = {entry["member"]: entry["seat"] for entry in plan}
    # Ehemalige (ohne Mitglied) kennt das Tablet nicht als Person; ihre Abschnitte bleiben stehen
    linked = operation.people.filter(vehicle_id=operation_vehicle.vehicle_id, member__isnull=False)
    leaving = linked.exclude(member_id__in=wanted)
    if leaving.filter(confirmed_at__isnull=False).exists():
        raise ValidationError({"crew": "Eine Person mit bestätigtem Atemschutz lässt sich nicht entfernen."})
    leaving.delete()
    for member_id, seat in wanted.items():
        person = current.get(member_id) or OperationPerson(
            operation=operation, member_id=member_id, vehicle_id=operation_vehicle.vehicle_id
        )
        person.seat = seat
        person.place = OperationPerson.Place.VEHICLE
        person.seat_label = person.task = labels[seat]
        person.save()
    for entry in plan:
        if entry.get("switched"):  # Fahrzeugwechsel: der alte Abschnitt endet, wenn das neue Fahrzeug ausrückt
            operation.people.filter(member_id=entry["member"], vehicle__isnull=False, ended_at__isnull=True).exclude(
                vehicle_id=operation_vehicle.vehicle_id
            ).update(ended_at=operation_vehicle.departed_at or operation.alarm_at)
