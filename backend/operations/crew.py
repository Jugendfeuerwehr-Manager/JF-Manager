"""Kräfte am Einsatz: Abschnitte je Person, Sitzplan eines Fahrzeugs, Stärke."""

from django.db import transaction
from rest_framework.exceptions import ValidationError

from operations.models import OperationPerson

SEATS = (
    ("driver", "Maschinist"),
    ("leader", "Einheitsführung"),
    ("messenger", "Melder"),
    ("attack_1", "Angriff, Führung"),
    ("attack_2", "Angriff, Mitglied"),
    ("water_1", "Wasser, Führung"),
    ("water_2", "Wasser, Mitglied"),
    ("hose_1", "Schlauch, Führung"),
    ("hose_2", "Schlauch, Mitglied"),
)
SEAT_LABELS = dict(SEATS)
# Trupp, Staffel (ohne Melder und Schlauchtrupp), Gruppe
LAYOUTS = {
    3: ("driver", "leader", "attack_1"),
    6: ("driver", "leader", "attack_1", "attack_2", "water_1", "water_2"),
    9: tuple(key for key, _ in SEATS),
}


def seats_for(vehicle):
    """Sitzplätze nach der Besatzung am Fahrzeug (Stammdaten); ohne Angabe eine Gruppe."""
    try:
        crew = int((vehicle.details or {}).get("crew") or 9)
    except (TypeError, ValueError):
        crew = 9
    size = next((size for size in sorted(LAYOUTS) if crew <= size), 9)
    return [{"key": key, "label": SEAT_LABELS[key]} for key in LAYOUTS[size]]


def people_count(operation):
    return len({person.member_id for person in operation.people.all()})


def ensure_new_section(operation, member, *, additional):
    """Ein zweiter Abschnitt derselben Person nur ausdrücklich - sonst war es ein versehentlicher Doppeleintrag."""
    if additional or not operation.people.filter(member=member).exists():
        return
    raise ValidationError(
        {"member": "Die Person ist schon eingetragen. Für einen zweiten Abschnitt bitte „Weiterer Abschnitt“ wählen."}
    )


def _check_plan(operation_vehicle, plan, members):
    seats = {seat["key"] for seat in seats_for(operation_vehicle.vehicle)}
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
        name = f"{person.member.name} {person.member.lastname}".strip()
        raise ValidationError({"crew": f"{name} sitzt schon auf {person.vehicle.name}. Fahrzeugwechsel bestätigen."})


@transaction.atomic
def save_plan(operation, operation_vehicle, plan, members):
    """Sitzplan übernehmen: ``[{"seat", "member", "switched"?}]``. Wer fehlt, verlässt das Fahrzeug.

    Abschnitte mit bestätigtem Atemschutz bleiben immer stehen, sie sind ein Nachweis.
    """
    _check_plan(operation_vehicle, plan, members)
    _check_other_vehicle(operation, operation_vehicle, plan)
    current = {
        person.member_id: person
        for person in operation.people.filter(vehicle_id=operation_vehicle.vehicle_id).order_by("-pk")
    }
    wanted = {entry["member"]: entry["seat"] for entry in plan}
    leaving = operation.people.filter(vehicle_id=operation_vehicle.vehicle_id).exclude(member_id__in=wanted)
    if leaving.filter(confirmed_at__isnull=False).exists():
        raise ValidationError({"crew": "Eine Person mit bestätigtem Atemschutz lässt sich nicht entfernen."})
    leaving.delete()
    for member_id, seat in wanted.items():
        person = current.get(member_id) or OperationPerson(
            operation=operation, member_id=member_id, vehicle_id=operation_vehicle.vehicle_id
        )
        person.seat = seat
        person.place = OperationPerson.Place.VEHICLE
        person.task = SEAT_LABELS[seat][:30]
        person.save()
    for entry in plan:
        if entry.get("switched"):  # Fahrzeugwechsel: der alte Abschnitt endet, wenn das neue Fahrzeug ausrückt
            operation.people.filter(member_id=entry["member"], vehicle__isnull=False, ended_at__isnull=True).exclude(
                vehicle_id=operation_vehicle.vehicle_id
            ).update(ended_at=operation_vehicle.departed_at or operation.alarm_at)
