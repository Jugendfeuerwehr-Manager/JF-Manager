"""Answers of the staff themselves: yes or no per service (issue #57, E20).

``set_staff_response`` is the only place that writes ``StaffResponse``. The response deadline is
soft: a later answer is accepted and flagged ``late``. From the start of the service every answer is
frozen, also for planners (D8).
"""

from django.db import transaction
from django.utils import timezone

from training.models import TrainingSession

from .audience import asked_ids, taking_part_as_member
from .models import Registration, StaffResponse
from .service import (
    REASON_NOTE_MAX,
    ParticipationError,
    effective_defaults,
    offset_before,
    participation_for,
    session_start,
)


def staff_deadline(session, participation, defaults=None):
    start = session_start(session)
    if participation.staff_response_closes_at is not None:
        return min(participation.staff_response_closes_at, start)
    defaults = defaults or effective_defaults(session.department_id)
    return offset_before(start, defaults["staff_response_offset_h"])


def effective_reminders(participation, defaults):
    """``{"open": [hours], "start": [hours]}`` of the service or its defaults."""
    if participation.reminders is not None:
        return participation.reminders
    return {"open": defaults["reminders_open"], "start": defaults["reminders_start"]}


def response_snapshot(response):
    if response is None:
        return {"state": None, "version": 0}
    return {"state": response.state, "version": response.version}


def _check_open(session, now):
    if session.status == TrainingSession.Status.CANCELLED:
        raise ParticipationError("not_open", "Der Dienst wurde abgesagt.")
    if session.status != TrainingSession.Status.PUBLISHED:
        raise ParticipationError("not_open", "Der Dienst nimmt keine Rückmeldungen an.")
    if now >= session_start(session):
        raise ParticipationError("deadline_passed", "Der Dienst hat bereits begonnen; Rückmeldungen sind eingefroren.")


def _check_reason(state, category, note, *, required):
    if state not in StaffResponse.State.values:
        raise ParticipationError("invalid", "Unbekannte Rückmeldung.", status=400)
    if category and category not in Registration.Reason.values:
        raise ParticipationError("invalid", "Unbekannte Grundkategorie.", status=400)
    if len(note) > REASON_NOTE_MAX:
        raise ParticipationError("invalid", f"Der Kurztext darf höchstens {REASON_NOTE_MAX} Zeichen haben.", status=400)
    if required and state == StaffResponse.State.NO and not category:
        raise ParticipationError("reason_required", "Bitte einen Grund für die Absage auswählen.")


def set_staff_response(
    session_id, user_id, state, *, actor, reason_category="", reason_note="", version=None, now=None
):
    """Record the answer of ``user_id``. Returns ``(StaffResponse, changed)``."""
    now = now or timezone.now()
    category, note = reason_category or "", (reason_note or "").strip()
    own = actor is not None and actor.pk == user_id
    with transaction.atomic():
        session = TrainingSession.objects.select_for_update().get(pk=session_id)
        participation, _ = participation_for(session)
        defaults = effective_defaults(session.department_id)
        _check_open(session, now)
        # A planner may not know the reason; it is demanded only from the person itself.
        _check_reason(state, category, note, required=own and defaults["decline_reason_required"])
        response = StaffResponse.objects.select_for_update().filter(session=session, user_id=user_id).first()
        if response is None and user_id not in asked_ids(session, participation, defaults):
            raise ParticipationError("not_asked", "Diese Person wurde für den Dienst nicht gefragt.")
        if version is not None and version != (response.version if response else 0):
            raise ParticipationError(
                "stale", "Die Rückmeldung wurde inzwischen geändert.", status=409, current=response_snapshot(response)
            )
        if state == StaffResponse.State.YES:
            category = note = ""
        if response and (response.state, response.reason_category, response.reason_note) == (state, category, note):
            return response, False
        state_changed = response is None or response.state != state
        response = response or StaffResponse(session=session, user_id=user_id, version=0)
        response.state, response.reason_category, response.reason_note = state, category, note
        response.source = StaffResponse.Source.SELF if own else StaffResponse.Source.STAFF
        response.created_by = actor
        if state_changed:
            response.late = now > staff_deadline(session, participation, defaults)
            response.responded_at = now
        response.version += 1
        response.save()
        if state_changed:
            _announce(response, actor)
        return response, True


def _announce(response, actor):
    from .signals import staff_response_changed

    payload = {"response_id": response.pk, "actor_id": getattr(actor, "pk", None)}
    transaction.on_commit(lambda: staff_response_changed.send(sender=StaffResponse, **payload))


def responses_for(session, participation=None, defaults=None):
    """``({user_id: StaffResponse or None})`` of everybody asked or already answered."""
    responses = {response.user_id: response for response in StaffResponse.objects.filter(session=session)}
    taking_part = taking_part_as_member(session, set(responses))
    asked = asked_ids(session, participation, defaults)
    return {user_id: responses.get(user_id) for user_id in asked | (set(responses) - taking_part)}


def count_states(responses):
    states = [response.state if response else "open" for response in responses.values()]
    return {
        "yes": states.count(StaffResponse.State.YES),
        "no": states.count(StaffResponse.State.NO),
        "open": states.count("open"),
        "total": len(states),
    }
