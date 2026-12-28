"""Automatic reminders (NOTIF-04, issue #57), queued by the notification worker once a minute.

Two series per service, each a list of hours before its anchor:

* ``open``, before the response deadline: people who have not answered yet (staff who are asked;
  members in services with registration or assignment). Services with "Abmeldung" have no open
  answers, everybody is expected.
* ``start``, before the service begins: people who are coming.

Nothing is sent at night: a time inside the quiet hours moves to one hour before they begin, never
later. Hours are counted on the UTC timeline, so 24 hours stay 24 hours across a daylight-saving
change. If the worker was down, only the latest missed reminder is sent and only up to
``CATCH_UP`` late. Times before the service was published, moved or configured count as done.
"""

import logging
from datetime import datetime, timedelta

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.utils import timezone

from members.models import Member
from participation.models import Mode, ParticipationDefaults, Registration, SessionParticipation, StaffResponse
from participation.service import (
    deadlines,
    effective_defaults,
    eligibility_for,
    has_rule,
    offset_before,
    participation_for,
)
from participation.staff_responses import effective_reminders, responses_for, staff_deadline
from training.models import TrainingSession

from .duty_producers import duty_key, tell_staff
from .models import InboxItem, ReminderDispatch
from .producers import _date, _moment, _participant_mail, accounts_for_member

logger = logging.getLogger("security.notifications")
User = get_user_model()
OPEN, START = ReminderDispatch.Series.OPEN, ReminderDispatch.Series.START
CATCH_UP = timedelta(hours=12)
COMING = {Mode.OPT_IN: Registration.State.REGISTERED, Mode.ASSIGNMENT: Registration.State.ASSIGNED}


# ----------------------------------------------------------------------------- when
def _quiet_start(moment, quiet_from, quiet_until):
    """Begin of the quiet hours ``moment`` lies in, or None."""
    local = timezone.localtime(moment)
    clock = local.time()
    if quiet_from == quiet_until:
        return None
    if quiet_from < quiet_until:
        inside, day = quiet_from <= clock < quiet_until, local.date()
    elif clock >= quiet_from:
        inside, day = True, local.date()
    else:
        inside, day = clock < quiet_until, local.date() - timedelta(days=1)
    return timezone.make_aware(datetime.combine(day, quiet_from)) if inside else None


def due_times(anchor, hours, defaults):
    """The moments to remind before ``anchor``, moved out of the quiet hours."""
    times = set()
    for offset in hours:
        moment = offset_before(anchor, offset)
        quiet = _quiet_start(moment, defaults["quiet_from"], defaults["quiet_until"])
        times.add(quiet - timedelta(hours=1) if quiet else moment)
    return sorted(times)


def _latest_due(anchor, hours, defaults, floor, now):
    if now >= anchor:
        return None
    due = [at for at in due_times(anchor, hours, defaults) if floor < at <= now and now - at <= CATCH_UP]
    return max(due, default=None)


# ----------------------------------------------------------------------------- sending
def _once(session, user, member, series, due_at, send):
    """Record and queue together; a second worker fails on the unique constraint and sends nothing."""
    try:
        with transaction.atomic():
            ReminderDispatch.objects.create(session=session, user=user, member=member, series=series, due_at=due_at)
            send()
    except IntegrityError:
        return 0
    return 1


def _done(session, series, due_at):
    rows = ReminderDispatch.objects.filter(session=session, series=series, due_at=due_at)
    return set(rows.values_list("user_id", "member_id"))


def _remind_staff(session, participation, defaults, series, due_at, anchor):
    responses = responses_for(session, participation, defaults)
    if series == OPEN:
        user_ids = {user_id for user_id, response in responses.items() if response is None}
        title, push = "Rückmeldung offen", "Rückmeldung offen"
        options = {"push_suffix": f"Bitte bis {_moment(anchor)}", "state": None}
        extra = {"deadlines": {"response": _moment(anchor)}, "participation": {"mode": participation.mode}}
    else:
        yes = StaffResponse.State.YES
        # Whoever agreed after this moment does not need to be reminded of it.
        user_ids = {pk for pk, row in responses.items() if row and row.state == yes and row.responded_at <= due_at}
        title, push = "Erinnerung", "Du hast zugesagt"
        options = {"state": yes}
        extra = {"deadlines": {"cancellation": ""}, "participation": {"mode": participation.mode}}
    done = {user_id for user_id, _member in _done(session, series, due_at)}
    sent = 0
    for user in User.objects.filter(pk__in=user_ids - done, is_active=True):
        # Just asked or told about a change: that notice already did the job.
        if InboxItem.objects.filter(group_key=duty_key(session, user), updated_at__gt=due_at).exists():
            continue

        def send(user=user):
            tell_staff(
                f"reminder_{series}",
                user,
                session,
                participation,
                title=f"{title}: {session.title} am {_date(session.date)}",
                push=push,
                extra=extra,
                event_key=f"reminder:{series}:{session.pk}:{due_at:%Y%m%d%H%M}:{user.pk}",
                push_expires_at=anchor,
                **options,
            )

        sent += _once(session, user, None, series, due_at, send)
    return sent


def _members_to_remind(session, participation, series, due_at, now, opens_at):
    from participation.audience import members_asked_as_staff
    from participation.targeting import target_queryset

    rows = {row.member_id: row for row in Registration.objects.filter(session=session)}
    expected = participation.mode == Mode.OPT_OUT
    if series == OPEN and (expected or (opens_at is not None and now < opens_at)):
        return []
    if series == START and not expected:
        state = COMING[participation.mode]
        ids = {pk for pk, row in rows.items() if row.state == state and row.state_changed_at <= due_at}
        return list(Member.objects.filter(pk__in=ids))
    targets = target_queryset(session)
    if targets is None:
        return []
    members = [
        member
        for member in targets
        if member.pk not in rows or (expected and rows[member.pk].state == Registration.State.REGISTERED)
    ]
    as_staff = members_asked_as_staff(session, [member.pk for member in members], participation)
    members = [member for member in members if member.pk not in as_staff]
    if has_rule(participation):
        results = eligibility_for(session, participation, [member.pk for member in members])
        members = [member for member in members if results[member.pk].ok]
    return members


def _member_action(participation, series, member, relation, may_cancel):
    child = relation == "child"
    if series == OPEN:
        verb = "bewerben" if participation.mode == Mode.ASSIGNMENT else "anmelden"
        return ("register", f"{member.name} {verb}" if child else verb.capitalize())
    if may_cancel:
        return ("cancel", f"{member.name} abmelden" if child else "Abmelden")
    return ("unsubscribe", "Keine Erinnerungen vor dem Dienst")


def _remind_members(session, participation, defaults, series, due_at, anchor, now):
    if not participation.portal_visible or session.restricted:
        return 0
    limits = deadlines(session, participation, defaults)
    may_cancel = now <= limits.cancellation_closes_at
    if series == OPEN:
        lead, push, dates = "Rückmeldung offen für", "Rückmeldung offen", {"response": _moment(anchor)}
    else:
        dates = {"cancellation": _moment(limits.cancellation_closes_at) if may_cancel else ""}
        lead, push = "Erinnerung für", "Erinnerung"
    done = _done(session, series, due_at)
    sent = 0
    for member in _members_to_remind(session, participation, series, due_at, now, limits.opens_at):
        for user, relation in accounts_for_member(member):
            if (user.pk, member.pk) in done:
                continue

            def send(user=user, relation=relation, member=member):
                _participant_mail(
                    f"reminder_{series}",
                    user,
                    relation,
                    member,
                    session,
                    participation,
                    title=f"{lead} {member.name}: {session.title} am {_date(session.date)}",
                    push=push,
                    extra={"deadlines": dates, "participation": {"mode": participation.mode}},
                    withdraw=_member_action(participation, series, member, relation, may_cancel),
                    event_key=f"reminder:{series}:{session.pk}:{due_at:%Y%m%d%H%M}:{user.pk}:{member.pk}",
                    inbox_key=f"reminder:{session.pk}:{user.pk}:{member.pk}",
                    push_expires_at=anchor,
                )

            sent += _once(session, user, member, series, due_at, send)
    return sent


# ----------------------------------------------------------------------------- worker
def _remind_session(session, participation, defaults, floor, now):
    hours = effective_reminders(participation, defaults)
    limits = deadlines(session, participation, defaults)
    sent = 0
    for series, anchor, send in (
        (OPEN, staff_deadline(session, participation, defaults), _remind_staff),
        (START, limits.start, _remind_staff),
        (OPEN, limits.registration_closes_at, _remind_members),
        (START, limits.start, _remind_members),
    ):
        due_at = _latest_due(anchor, hours.get(series.value, []), defaults, floor, now)
        if due_at is None:
            continue
        extra = (now,) if send is _remind_members else ()
        sent += send(session, participation, defaults, series, due_at, anchor, *extra)
    return sent


def _configured_at(department_id):
    """When the defaults that apply to the department were last changed."""
    rows = dict(ParticipationDefaults.objects.values_list("department_id", "updated_at"))
    return rows.get(department_id) or rows.get(None)


def run_due_reminders(now=None):
    """Queue every reminder that is due; returns how many. Safe to run in several workers."""
    now = now or timezone.now()
    sessions = TrainingSession.objects.filter(
        status=TrainingSession.Status.PUBLISHED, date__gte=timezone.localdate(now)
    ).select_related("department")
    rows = {row.session_id: row for row in SessionParticipation.objects.filter(session__in=sessions)}
    settings, sent = {}, 0
    for session in sessions:
        department_id = session.department_id
        if department_id not in settings:
            settings[department_id] = (effective_defaults(department_id), _configured_at(department_id))
        defaults, configured_at = settings[department_id]
        participation = rows.get(session.pk)
        hours = effective_reminders(participation or SessionParticipation(), defaults)
        if not any(hours.values()) or _quiet_start(now, defaults["quiet_from"], defaults["quiet_until"]):
            continue
        # A change makes earlier moments obsolete instead of sending them late.
        changed = [session.reminders_from, configured_at, participation.updated_at if participation else None]
        floor = max([at for at in changed if at is not None], default=session.created_at)
        try:
            sent += _remind_session(session, participation or participation_for(session)[0], defaults, floor, now)
        except Exception:  # one broken service must not silence all others
            logger.exception("reminder failed session=%s", session.pk)
    return sent
