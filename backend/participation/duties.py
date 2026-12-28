"""The services one staff account is asked for (issue #57): own list, detail and calendar feed."""

from datetime import timedelta

from django.db.models import Exists, OuterRef, Q
from django.utils import timezone

from departments.role_assignments import scoped_permission
from servicebook.linked_people import members_for_staff
from training.models import TrainingSession

from .audience import audience_q, wants_staff_answers
from .changes import ACTIVE
from .models import Registration, SessionParticipation, StaffResponse
from .service import effective_defaults, participation_for, session_start, target_sessions_for
from .staff_responses import count_states, responses_for, staff_deadline

SHOWN = (TrainingSession.Status.PUBLISHED, TrainingSession.Status.CANCELLED, TrainingSession.Status.COMPLETED)


class Duty:
    """One service together with the answer of the account."""

    def __init__(self, session, participation, defaults, response, asked):
        self.session, self.participation, self.defaults = session, participation, defaults
        self.response, self.asked = response, asked
        self.start = session_start(session)
        self.closes_at = staff_deadline(session, participation, defaults)

    @property
    def state(self):
        return self.response.state if self.response else "open"

    def may_answer(self, now):
        return self.session.status == TrainingSession.Status.PUBLISHED and now < self.start


def duties_for(user, sessions):
    """``[Duty]`` for the part of ``sessions`` where ``user`` is asked or has answered (few queries)."""
    answered = Exists(StaffResponse.objects.filter(session=OuterRef("pk"), user=user))
    mine = audience_q(user)
    sessions = list(
        sessions.filter(status__in=SHOWN)
        .filter(mine | Q(answered))
        .annotate(selected=Exists(TrainingSession.objects.filter(mine, pk=OuterRef("pk"))))
        .select_related("department", "servicebook_entry")
        .order_by("date", "start_time", "pk")
    )
    ids = [session.pk for session in sessions]
    rows = {row.session_id: row for row in SessionParticipation.objects.filter(session_id__in=ids)}
    responses = {row.session_id: row for row in StaffResponse.objects.filter(session_id__in=ids, user=user)}
    member_id = members_for_staff([user.pk]).get(user.pk)
    taking_part = set()
    if member_id:  # takes part as a participant: not asked as staff as well
        taking_part = set(
            Registration.objects.filter(session_id__in=ids, member_id=member_id, state__in=ACTIVE).values_list(
                "session_id", flat=True
            )
        )
    defaults, result = {}, []
    for session in sessions:
        if session.pk in taking_part:
            continue
        if session.department_id not in defaults:
            defaults[session.department_id] = effective_defaults(session.department_id)
        values = defaults[session.department_id]
        participation = rows.get(session.pk) or participation_for(session)[0]
        asked = session.selected and wants_staff_answers(participation, values)
        response = responses.get(session.pk)
        if not asked and response is None:
            continue
        result.append(Duty(session, participation, values, response, asked))
    return result


def upcoming_duties(user, until=None, now=None):
    """Not yet started; a cancelled service only stays for people who had answered."""
    now = now or timezone.now()
    sessions = TrainingSession.objects.filter(date__gte=timezone.localdate(now))
    if until is not None:
        sessions = sessions.filter(date__lte=until)
    return [
        duty
        for duty in duties_for(user, sessions)
        if duty.start > now and (duty.session.status != TrainingSession.Status.CANCELLED or duty.response)
    ]


def open_member_sessions(user, duties, now=None):
    """Services that still need the own answer of ``user`` as a linked member, not as staff.

    Same list and rules as "Mein Bereich"; a service in ``duties`` is only asked for once. Services
    where taking part is the default ("Abmeldung") need no answer and are left out.
    """
    from portal.people import portal_self

    from .portal_views import DEFAULT_WINDOW_DAYS, MAX_SESSIONS, build_items

    member = portal_self(user)
    if member is None:
        return []
    now = now or timezone.now()
    today = timezone.localdate(now)
    sessions = (
        target_sessions_for(member)
        .filter(
            status=TrainingSession.Status.PUBLISHED,
            date__gte=today,
            date__lte=today + timedelta(days=DEFAULT_WINDOW_DAYS),
        )
        .exclude(pk__in=[duty.session.pk for duty in duties])
        .order_by("date", "start_time", "pk")
        .distinct()[:MAX_SESSIONS]
    )
    upcoming = [session for session in sessions if session_start(session) > now]
    return [
        {
            **{key: item[key] for key in ("id", "title", "date", "start_time", "end_time", "place")},
            "closes_at": item["deadlines"]["registration_closes_at"],
        }
        for item in build_items(member, upcoming, now=now)
        if item["state"] == "no_response" and item["may_register"]
    ]


def duty_or_none(user, session_id):
    found = duties_for(user, TrainingSession.objects.filter(pk=session_id))
    return found[0] if found else None


def duty_payload(duty, now=None):
    now = now or timezone.now()
    session, response = duty.session, duty.response
    entry = getattr(session, "servicebook_entry", None)
    return {
        "id": session.pk,
        "title": session.title,
        "date": session.date,
        "start_time": session.start_time,
        "end_time": session.end_time,
        "place": session.location,
        "department": {"id": session.department_id, "name": session.department.name} if session.department_id else None,
        "session_status": session.status,
        "restricted": session.restricted,
        "service_id": entry.pk if entry else None,
        "state": duty.state,
        "reason_category": response.reason_category if response else "",
        "reason_note": response.reason_note if response else "",
        "late": bool(response and response.late),
        "version": response.version if response else 0,
        "closes_at": duty.closes_at,
        "overdue": response is None and now > duty.closes_at,
        "may_answer": duty.may_answer(now),
        "reason_required": duty.defaults["decline_reason_required"],
    }


def duty_detail(user, duty, now=None):
    """Names of colleagues only for accounts that may see the exercise; everybody asked sees the numbers."""
    from django.contrib.auth import get_user_model

    session = duty.session
    responses = responses_for(session, duty.participation, duty.defaults)
    may_open = scoped_permission(user, "training.view_trainingsession", session.department_id)
    people = None
    if may_open:
        accounts = get_user_model().objects.filter(pk__in=responses).order_by("last_name", "first_name", "username")
        people = [
            {
                "id": account.pk,
                "name": account.get_full_name() or account.username,
                "state": responses[account.pk].state if responses[account.pk] else "open",
            }
            for account in accounts
        ]
    return {
        **duty_payload(duty, now),
        "public_note": duty.participation.public_note,
        "description": session.description,
        "counts": count_states(responses),
        "people": people,
        "may_open_plan": may_open,
    }
