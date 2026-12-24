"""One course or exercise for many people: fill in once, everybody gets their own record. All or nothing."""

from datetime import timedelta

from dateutil.relativedelta import relativedelta
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from portal.self_records import own_member_ids

from . import access
from .models import Qualification
from .readiness import for_department, member_name

SERVICE_DAYS = 120
MAX_PEOPLE = 200


def expiry(kind, acquired):
    if kind.expires and kind.validity_period:
        return acquired + relativedelta(months=kind.validity_period)
    return None


def recent_services(user, department_id):
    """Service book entries of the last months whose attendance the user may read."""
    from servicebook.models import Service
    from training.visibility import visible_services

    if not access.may(user, "servicebook.view_attendance", department_id):
        return []
    since = timezone.now() - timedelta(days=SERVICE_DAYS)
    services = Service.objects.filter(department_id=department_id, start__gte=since, start__lte=timezone.now())
    return list(
        visible_services(user, services)
        .select_related("training_session")
        .prefetch_related("attendance_set")
        .order_by("-start")[:20]
    )


def candidates(user, department_id, kind):
    """Members with their present state for ``kind``; services with who attended."""
    people = for_department(user, department_id)
    own = own_member_ids(user)
    return {
        "people": [
            {
                "id": member.pk,
                "name": member_name(member),
                "own": member.pk in own,
                "current": people.cell(member.pk, kind.pk) if kind else None,
            }
            for member in people.members
        ],
        "services": [
            {
                "id": service.pk,
                "title": service.topic or "Dienst",
                "date": timezone.localdate(service.start),
                "place": service.place or "",
                "awards_type": service.training_session.awards_type_id if service.training_session else None,
                "present": [a.person_id for a in service.attendance_set.all() if a.state == "A"],
            }
            for service in recent_services(user, department_id)
        ],
    }


def _problem(user, member, kind, own, already):
    if member is None:
        return "Mitglied nicht gefunden."
    if not access.may_for_member(user, access.ADD, member):
        return "Keine Berechtigung für diese Person."
    if kind.is_medical and not access.may_for_member(user, access.HEALTH, member):
        return "Medizinische Nachweise darf nur erfassen, wer Gesundheitsangaben sehen darf."
    if member.pk in own:
        return "Eigene Nachweise erfasst eine andere Person (Vier-Augen-Prinzip)."
    if member.pk in already:
        return "Dieser Nachweis ist mit demselben Datum schon erfasst."
    return None


@transaction.atomic
def record(user, *, kind, acquired, people, expires=None, issued_by="", note=""):
    """``people``: ``[{"member": id, "passed": bool}]``. Any problem stops everything and names the person."""
    from members.models import Member

    ids = [row["member"] for row in people]
    if len(set(ids)) != len(ids):
        raise ValidationError({"people": "Eine Person ist doppelt ausgewählt."})
    members = Member.objects.prefetch_related("departments").in_bulk(ids)
    own = own_member_ids(user)
    already = set(
        Qualification.objects.filter(type=kind, member__in=ids, date_acquired=acquired).values_list(
            "member_id", flat=True
        )
    )
    problems = {}
    for pk in ids:
        problem = _problem(user, members.get(pk), kind, own, already)
        if problem:
            problems[str(pk)] = problem
    if problems:
        raise ValidationError(
            {"detail": "Nichts gespeichert. Bitte die markierten Personen prüfen.", "errors": problems}
        )
    until = expires or expiry(kind, acquired)
    # One by one: the MPF exchange listens to each saved record.
    return [
        Qualification.objects.create(
            type=kind,
            member=members[row["member"]],
            date_acquired=acquired,
            date_expires=until if row["passed"] else None,
            issued_by=issued_by,
            note=note,
            passed=row["passed"],
            created_by=user,
        )
        for row in people
    ]
