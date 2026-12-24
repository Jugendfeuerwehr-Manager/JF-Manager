"""„Meine Nachweise“: what a person holds, what their functions need, and the next course that helps."""

from django.utils import timezone

from participation import portal_views, service
from settings_manager.modules import is_enabled
from training.models import TrainingSession

from .api.filters import current_qualifications
from .evidence import EXPIRED, FUTURE, MISSING, SOON
from .models import EvidenceSubmission, FunctionRequirement, Qualification
from .readiness import People, person_state

NEXT_COURSES = 3


def _functions(member, people):
    if not is_enabled("readiness"):
        return []
    departments = member.departments.filter(is_active=True)
    rows = []
    for function in FunctionRequirement.objects.filter(department__in=departments).prefetch_related("types"):
        cells = [
            {"id": t.pk, "name": t.name, "is_medical": t.is_medical, **people.cell(member.pk, t.pk)}
            for t in sorted(function.types.all(), key=lambda t: (not t.expires, t.name))
        ]
        if all(cell["state"] == MISSING for cell in cells):
            continue
        rows.append({"id": function.pk, "name": function.name, "state": person_state(cells), "evidence": cells})
    return rows


def _courses(member, wanted):
    """Published courses for the open types that the person may see and is invited to."""
    if not wanted:
        return []
    now = timezone.now()
    sessions = (
        service.target_sessions_for(member)
        .filter(status=TrainingSession.Status.PUBLISHED, date__gte=timezone.localdate(), awards_type__in=wanted)
        .select_related("awards_type")
        .order_by("date", "start_time", "pk")
        .distinct()[:20]
    )
    upcoming = [s for s in sessions if service.session_start(s) > now]
    kinds = {s.pk: s.awards_type.name for s in upcoming}
    keys = ("id", "title", "date", "start_time", "place", "state", "limited", "free_places", "may_register", "version")
    items = portal_views.build_items(member, upcoming, now=now)[:NEXT_COURSES]
    return [{**{key: item[key] for key in keys}, "type": kinds[item["id"]]} for item in items]


def payload(member):
    """Everything here is about ``member`` alone, so medical records are included."""
    people = People([member], medical=True)
    functions = _functions(member, people)
    records = current_qualifications(Qualification.objects.filter(member=member)).select_related("type")
    evidence = [
        {
            "id": row.pk,
            "type": row.type_id,
            "name": row.type.name,
            "is_medical": row.type.is_medical,
            "acquired": row.date_acquired,
            **people.cell(member.pk, row.type_id),
        }
        for row in records.order_by("date_expires", "type__name")
    ]
    wanted = {
        cell.get("type", cell["id"])
        for cell in [*evidence, *(cell for function in functions for cell in function["evidence"])]
        if cell["state"] in (SOON, EXPIRED, MISSING, FUTURE)
    }
    return {
        "functions": functions,
        "evidence": evidence,
        "courses": _courses(member, wanted),
        "submissions": [
            {
                "id": row.pk,
                "name": row.type.name,
                "date_acquired": row.date_acquired,
                "submitted_at": row.submitted_at,
                "status": row.status,
                "reason": row.reason,
            }
            for row in EvidenceSubmission.objects.filter(member=member).select_related("type").order_by("-pk")[:10]
        ],
    }
