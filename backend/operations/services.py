"""Abläufe rund um Einsätze: Geräte zur Prüfung vormerken, abschließen, Atemschutz-Nachweise."""

from django.db import transaction
from django.utils import timezone

from equipment.inspections import AFTER_USE_CODE
from equipment.models import Asset, AssetInspection, InspectionType
from equipment.services import recompute
from operations.models import Operation, OperationPerson

CHECK_CODE = AFTER_USE_CODE
CHECK_TITLE = "Nach Einsatz prüfen"


def assets_to_check(operation):
    """Eingesetzte Geräte (mit Vormerkung) und alle benutzten Pressluftatmer und Masken."""
    ids = set(operation.equipment.filter(check_requested=True).values_list("asset_id", flat=True))
    for person in operation.people.filter(respiratory=True):
        ids.update(filter(None, [person.breathing_apparatus_id, person.mask_id]))
    return ids


def request_checks(operation, day=None):
    """„Nach Einsatz prüfen“ als geplanten Termin am Stück (steht damit in der Fälligkeitsliste des Gerätewarts).

    Ein schon offener Termin wird nicht verdoppelt. Der Termin bleibt im JF Manager (geplante Termine gehen nicht nach MPF).
    """
    day = day or timezone.localdate()
    ids = assets_to_check(operation)
    open_ids = set(
        AssetInspection.objects.filter(
            asset_id__in=ids, code=CHECK_CODE, result=AssetInspection.Result.PLANNED
        ).values_list("asset_id", flat=True)
    )
    created = []
    for asset in Asset.objects.filter(pk__in=ids - open_ids).exclude(status=Asset.Status.RETIRED):
        created.append(
            AssetInspection(
                asset=asset,
                kind=InspectionType.Kind.INSPECTION,
                code=CHECK_CODE,
                title=CHECK_TITLE,
                date=day,
                result=AssetInspection.Result.PLANNED,
                notes=f"Einsatz {operation}",
            )
        )
    AssetInspection.objects.bulk_create(created)
    recompute([a.asset_id for a in created])
    return len(created)


def confirm_respiratory(operation, user, person_ids=None):
    people = operation.people.filter(respiratory=True, confirmed_at__isnull=True)
    if person_ids is not None:
        people = people.filter(pk__in=person_ids)
    return people.update(confirmed_at=timezone.now(), confirmed_by=user)


def open_respiratory(operation):
    """Atemschutzabschnitte, die noch niemand bestätigt hat. Jeder zählt als Nachweis, darum einzeln bestätigen."""
    return operation.people.filter(respiratory=True, confirmed_at__isnull=True)


def finalize(operation, user):
    with transaction.atomic():
        operation.status = Operation.Status.FINALIZED
        operation.finalized_at = timezone.now()
        operation.finalized_by = user
        operation.ended_at = operation.ended_at or timezone.now()
        operation.save()
        checks = request_checks(operation)
    return checks


def respiratory_record(member):
    """Bestätigte Atemschutz-Einsätze eines Mitglieds (Belastungsnachweis), neueste zuerst."""
    rows = (
        OperationPerson.objects.filter(member=member, respiratory=True, confirmed_at__isnull=False)
        .select_related("operation", "breathing_apparatus")
        .order_by("-operation__alarm_at")
    )
    return [
        {
            "operation": p.operation_id,
            "date": p.operation.alarm_at.date().isoformat(),
            "title": str(p.operation),
            "minutes": p.respiratory_minutes,
            "apparatus": p.breathing_apparatus.name if p.breathing_apparatus_id else "",
        }
        for p in rows
    ]
