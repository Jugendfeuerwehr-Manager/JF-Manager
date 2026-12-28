"""Expected participants per service, for lists of services (calendar, exercise list).

The numbers equal the ones on the page of the service (``staff_views.counts_for``). People and
their linked accounts are looked up once for all services instead of once per service.
"""

from servicebook.linked_people import staff_for_members

from .audience import asked_ids
from .models import Mode, Registration, SessionParticipation
from .service import SEATED, eligibility_for, participation_for
from .targeting import target_queryset
from .views import MAX_TARGET

WAITING = (Registration.State.WAITLISTED, Registration.State.APPLIED)


def _targets(sessions):
    """``{session_id: member ids}``; services with the same groups share one query."""
    known, targets = {}, {}
    for session in sessions:
        groups = tuple(sorted(group.pk for group in session.groups.all()))
        key = (session.restricted, session.department_id, groups)
        if key not in known:
            queryset = target_queryset(session)
            ordered = [] if queryset is None else queryset.order_by("lastname", "name", "pk")[:MAX_TARGET]
            known[key] = [member.pk for member in ordered]
        targets[session.pk] = known[key]
    return targets


def attendance_counts(sessions):
    """``{session_id: {mode, coming, open, waiting, places}}``.

    ``coming`` includes people without an answer where everybody is expected (opt-out); ``open``
    is the number of people without an answer who meet the requirements, as "Um Rückmeldung bitten"
    asks only them.
    """
    sessions = list(sessions)
    targets = _targets(sessions)
    registrations = {session.pk: {} for session in sessions}
    for session_id, member_id, state in Registration.objects.filter(session__in=sessions).values_list(
        "session_id", "member_id", "state"
    ):
        registrations[session_id][member_id] = state
    saved = {row.session_id: row for row in SessionParticipation.objects.filter(session__in=sessions)}
    links = staff_for_members({member_id for ids in targets.values() for member_id in ids})

    counts = {}
    for session in sessions:
        participation = saved.get(session.pk) or participation_for(session)[0]
        answers = registrations[session.pk]
        silent = [member_id for member_id in targets[session.pk] if member_id not in answers]
        if any(member_id in links for member_id in silent):
            asked = asked_ids(session, participation)
            silent = [member_id for member_id in silent if links.get(member_id) not in asked]
        unfit = {
            member_id for member_id, result in eligibility_for(session, participation, silent).items() if not result.ok
        }
        seated = sum(state in SEATED for state in answers.values())
        counts[session.pk] = {
            "mode": participation.mode,
            "coming": seated + (len(silent) if participation.mode == Mode.OPT_OUT else 0),
            "open": len(silent) - len(unfit),
            "waiting": sum(state in WAITING for state in answers.values()),
            "places": participation.max_participants,
        }
    return counts
