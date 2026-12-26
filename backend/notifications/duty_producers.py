"""Notices for staff about their own services and for planners about the answers (PART-05.4, issue #57).

Everything a person hears about one service shares one inbox entry (``duty:<session>:<user>``), so
invitation, change and reminders do not pile up. Entries carry the session as object: a hidden
service disappears from the inbox once the person may no longer see it (``inbox.may_see``).
"""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.dispatch import receiver
from django.utils import timezone

from participation.signals import staff_asked, staff_response_changed, staff_session_changed

from .dispatch import common_context, queue_email, queue_push
from .inbox import notify
from .models import InboxItem, InboxRecipient
from .producers import (
    PLANNING,
    _date,
    _link,
    _moment,
    _session,
    _staff_mail,
    describe_schedule,
    staff_recipients,
)
from .push_text import session_push_text

User = get_user_model()


def duty_route(session):
    return f"/ich/dienste/{session.pk}"


def duty_key(session, user):
    return f"duty:{session.pk}:{user.pk}"


def answer_actions(user, session, *, state=None):
    """Buttons "Zusagen" and "Absagen" (each asks for confirmation, E12); only the other one after an answer."""
    route = duty_route(session)
    actions = []
    if state != "yes":
        url = _link(user, "staff_confirm", {"s": session.pk}, route)
        actions.append({"label": "Zusagen", "url": url, "style": "primary"})
    if state != "no":
        url = _link(user, "staff_decline", {"s": session.pk}, route)
        actions.append({"label": "Absagen", "url": url, "style": "secondary"})
    return actions


def tell_staff(kind, user, session, participation, *, title, push, extra, state=None, answerable=True, **options):
    """One notice to one staff account by inbox, e-mail and push."""
    route = duty_route(session)
    open_url = _link(user, "open", {"r": route}, route)
    actions = answer_actions(user, session, state=state) if answerable else []
    actions.append({"label": "Dienst ansehen", "url": open_url, "style": "secondary"})
    item = notify(
        kind=kind,
        category=InboxItem.Category.REGISTRATIONS,
        title=title,
        push_text=session_push_text(push, session, options.get("push_suffix", "")),
        push_expires_at=options.get("push_expires_at"),
        # The inbox is shown per department; without one the entry would be missing there.
        department=session.department_id,
        obj=session,
        recipients=[user],
        link=route,
        group_key=duty_key(session, user),
        counted=False,
    )
    withdraw = actions[-2]["url"] if answerable and state != "no" else ""
    context = {
        **common_context(
            user,
            open_url=open_url,
            withdraw_url=withdraw,
            withdraw_label="Absagen" if withdraw else "",
            actions=actions,
        ),
        "session": _session(session, participation),
        **extra,
    }
    queue_email(
        kind,
        user,
        context,
        event_key=options["event_key"],
        bundle_key=options.get("bundle_key", ""),
        delay=options.get("delay", timedelta(0)),
        explicit=True,
    )
    queue_push(user, item, "participation", explicit=True)


def _stamp():
    return timezone.now().strftime("%Y%m%d%H%M%S%f")


@receiver(staff_asked)
def on_staff_asked(sender, session, user_ids, reason, **kwargs):
    from participation.service import effective_defaults, participation_for
    from participation.staff_responses import staff_deadline

    participation, _ = participation_for(session)
    due = staff_deadline(session, participation, effective_defaults(session.department_id))
    extra = {"deadlines": {"response": _moment(due)}, "invitation": {"reason": reason}}
    push = "Bist du dabei?" if reason != "asked" else "Bitte um Rückmeldung"
    # The appointments of a series arrive together; they become one mail per person.
    series = str(session.series_uuid) if session.series_uuid and reason == "published" else ""
    stamp = _stamp()
    for user in User.objects.filter(pk__in=user_ids, is_active=True):
        tell_staff(
            "staff_invited",
            user,
            session,
            participation,
            title=f"Bist du dabei? {session.title} am {_date(session.date)}",
            push=push,
            extra=extra,
            event_key=f"staff_invited:{session.pk}:{stamp}:{user.pk}",
            bundle_key=f"staff_invited:{series}:{user.pk}" if series else "",
            delay=timedelta(minutes=2) if series else timedelta(0),
        )


@receiver(staff_session_changed)
def on_staff_session_changed(sender, session, kind, old, new, **kwargs):
    """Moved: everybody asked, the answer may no longer fit. Cancelled or new place: not who declined."""
    from participation.service import participation_for
    from participation.staff_responses import responses_for

    participation, _ = participation_for(session)
    change = {
        "kind": kind,
        "old": describe_schedule(old),
        "new": describe_schedule(new) if kind != "changed" else f"Ort: {new.get('place') or '–'}",
    }
    label = "Abgesagt" if kind == "cancelled" else "Geändert"
    responses = responses_for(session, participation)
    stamp = _stamp()
    for user in User.objects.filter(pk__in=responses, is_active=True):
        state = responses[user.pk].state if responses[user.pk] else None
        if state == "no" and kind != "moved":
            continue
        tell_staff(
            "staff_changed",
            user,
            session,
            participation,
            title=f"{label}: {session.title} ({_date(session.date)})",
            push=label,
            extra={"change": change, "answer": {"state": state or "open"}},
            state=state,
            answerable=kind != "cancelled",
            event_key=f"staff_changed:{session.pk}:{stamp}:{user.pk}",
        )


@receiver(staff_response_changed)
def on_staff_response_changed(sender, response_id, actor_id, **kwargs):
    """Planners: one bundled inbox entry per service; e-mail and push only when somebody declines."""
    from participation.models import StaffResponse
    from participation.staff_responses import count_states, responses_for
    from participation.staff_views import can_read_notes

    response = StaffResponse.objects.select_related("session", "user").filter(pk=response_id).first()
    if response is None:
        return
    session, person = response.session, response.user
    InboxRecipient.objects.filter(user=person, read_at__isnull=True, item__group_key=duty_key(session, person)).update(
        read_at=timezone.now()
    )
    inbox, mail = staff_recipients(session, actor_id)
    inbox = [user for user in inbox if user.pk not in (actor_id, person.pk)]
    mail = [user for user in mail if user.pk != person.pk]
    if not inbox:
        return
    counts = count_states(responses_for(session))
    route = f"/training/sessions/{session.pk}/plan"
    amount = f"{counts['yes']} zugesagt, {counts['no']} abgesagt, {counts['open']} offen"
    item = notify(
        kind="staff_response",
        category=InboxItem.Category.REGISTRATIONS,
        title=f"Betreuende: {amount} · {session.title}, {_date(session.date)}",
        push_text=session_push_text("Absage im Betreuungsteam", session, amount[0].upper() + amount[1:]),
        department=session.department_id,
        obj=session,
        permission=PLANNING,
        link=route,
        recipients=inbox,
        group_key=f"staff_response:session:{session.pk}",
    )
    if response.state != StaffResponse.State.NO:
        return
    reason = response.get_reason_category_display() if response.reason_category else ""
    for user in mail:
        entry = {
            "name": person.get_full_name() or person.username,
            # Only the chosen category and only for those who may read it (D4); never the free text.
            "reason": reason if can_read_notes(user, session) else "",
            "at": _moment(response.responded_at),
            "late": response.late,
        }
        _staff_mail(
            "staff_response",
            [user],
            session,
            item,
            route,
            "Rückmeldungen ansehen",
            {"entries": [entry], "counts": counts},
            event=f"staff_response:{response.pk}:{response.version}",
        )
