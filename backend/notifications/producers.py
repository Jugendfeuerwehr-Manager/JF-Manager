"""Turn participation events into inbox entries, e-mails and push (NOTIF-01.5b).

Affected people (E16, E19) are reached through their portal accounts: the own
member account and parent accounts that still see the child (minor or
extended). Responsible staff (D10) are the creator of the planned service and
the leaders of its service-book entry (inbox, e-mail and push); everyone with
the planning right in the department gets the inbox entry only.

Registrations, applications and cancellations (NOTIF-02) reach every staff
recipient of the inbox entry, superusers included, by e-mail and push as well;
the person who recorded the change gets neither.
"""

from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.dispatch import receiver
from django.utils import timezone

from participation.signals import (
    eligibility_conflict,
    place_freed,
    registration_changed,
    response_requested,
    session_changed,
    session_published,
)

from .dispatch import common_context, queue_email, queue_push
from .inbox import complete_tasks, notify, staff_with_permission
from .models import InboxItem
from .push_text import WEEKDAYS, session_push_text

User = get_user_model()
PLANNING = "training.can_manage_training"
STAFF_MAIL_DELAY = timedelta(minutes=5)  # registrations of one service arriving close together share a mail
STATE_LABELS = {
    "registered": "angemeldet",
    "waitlisted": "auf der Warteliste",
    "applied": "beworben",
    "assigned": "zugeteilt",
}


# ----------------------------------------------------------------------------- formatting
def _date(day):
    return f"{WEEKDAYS[day.weekday()]} {day:%d.%m.%Y}" if day else ""


def _time(session):
    if not session.start_time:
        return ""
    end = f"–{session.end_time:%H:%M}" if session.end_time else ""
    return f"{session.start_time:%H:%M}{end} Uhr"


def _moment(value):
    if not value:
        return ""
    local = timezone.localtime(value)
    return f"{WEEKDAYS[local.weekday()]} {local:%d.%m.}, {local:%H:%M} Uhr"


def _session(session, participation=None):
    return {
        "title": session.title,
        "date": _date(session.date),
        "time": _time(session),
        "place": session.location or "",
        "public_note": participation.public_note if participation else "",
    }


def describe_schedule(values):
    day = values.get("date")
    text = _date(day) if hasattr(day, "weekday") else str(day or "")
    start = values.get("start_time")
    return f"{text}, {start:%H:%M} Uhr" if hasattr(start, "hour") else text


def _frontend(path):
    return f"{settings.FRONTEND_URL.rstrip('/')}{path}"


def _link(user, action, objects, route, expires_at=None):
    """Signed quick-action link (NOTIF-01.4); ``route`` documents the target for readers."""
    from .actions import make_link

    return make_link(user, action, objects, expires_at)


# ----------------------------------------------------------------------------- people
def accounts_for_member(member):
    """[(user, relation)] of active portal accounts acting for ``member``."""
    from portal.models import AccountLink
    from portal.people import visible_children

    result = []
    links = AccountLink.objects.select_related("user", "parent").filter(
        status=AccountLink.Status.CONFIRMED, user__is_active=True, user__account_kind="portal"
    )
    for link in links.filter(member=member):
        result.append((link.user, "self"))
    for link in links.filter(parent__children=member).distinct():
        if visible_children(link.parent).filter(pk=member.pk).exists():
            result.append((link.user, "child"))
    return result


def responsibles(session):
    """(primary, all): primary get e-mail and push, all get the inbox entry (D10)."""
    primary = set()
    if session.created_by_id:
        primary.add(session.created_by_id)
    entry = getattr(session, "servicebook_entry", None)
    if entry is not None:
        primary |= set(entry.operations_manager.values_list("pk", flat=True))
    primary_users = list(User.objects.filter(pk__in=primary, is_active=True, account_kind="staff"))
    everyone = {u.pk for u in primary_users} | set(
        staff_with_permission(PLANNING, session.department_id).values_list("pk", flat=True)
    )
    return primary_users, list(User.objects.filter(pk__in=everyone))


def staff_recipients(session, actor_id=None):
    """(inbox, mail): everyone addressed in the inbox; mail and push skip the acting person (NOTIF-02)."""
    _primary, everyone = responsibles(session)
    return everyone, [user for user in everyone if user.pk != actor_id]


def _person_label(member, relation):
    return member.name if relation == "child" else "dich"


# ----------------------------------------------------------------------------- portal side (E16, E19)
def _participant_mail(
    kind,
    user,
    relation,
    member,
    session,
    participation,
    *,
    title,
    push,
    extra,
    withdraw,
    event_key,
    bundle_key="",
    inbox_key="",
    push_expires_at=None,
):
    """``push`` introduces the push text; it must not contain a name."""
    route = f"/portal/termine/{session.pk}"
    open_url = _link(user, "open", {"r": route}, route)
    withdraw_action, withdraw_label = withdraw
    # Registry keys (NOTIF-01.4): participation actions take session "s" and member "m", unsubscribe the kind "k".
    objects = {"k": kind} if withdraw_action == "unsubscribe" else {"s": session.pk, "m": member.pk}
    withdraw_url = _link(user, withdraw_action, objects, route)
    actions = [{"label": "Termin ansehen", "url": open_url, "style": "secondary"}]
    if withdraw_action != "unsubscribe":
        actions.append({"label": withdraw_label, "url": withdraw_url, "style": "primary"})
    context = {
        **common_context(
            user, open_url=open_url, withdraw_url=withdraw_url, withdraw_label=withdraw_label, actions=actions
        ),
        "person": {"first_name": member.name},
        "session": _session(session, participation),
        **extra,
    }
    group = bundle_key or inbox_key or None
    item = notify(
        kind=kind,
        category=InboxItem.Category.PARTICIPATION,
        title=title,
        push_text=session_push_text(push, session),
        recipients=[user],
        link=route,
        group_key=group,
        push_expires_at=push_expires_at,
        counted=not inbox_key,
    )
    queue_email(
        kind,
        user,
        context,
        event_key=event_key,
        bundle_key=bundle_key,
        delay=timedelta(minutes=2) if bundle_key else timedelta(0),
    )
    queue_push(user, item, "participation")


def _withdraw_for(state, member, relation):
    name = f"{member.name} abmelden" if relation == "child" else "Abmelden"
    if state == "waitlisted":
        return ("waitlist_leave", "Von der Warteliste abmelden")
    if state == "applied":
        return ("withdraw", "Bewerbung zurückziehen")
    if state in {"registered", "assigned"}:
        return ("cancel", name)
    return None


@receiver(session_published)
def on_session_published(sender, session, **kwargs):
    from participation.audience import members_asked_as_staff
    from participation.eligibility import evaluate_members
    from participation.service import deadlines, has_rule, participation_for
    from participation.views import target_members

    participation, _ = participation_for(session)
    if not participation.portal_visible:
        return
    members = list(target_members(session) or [])
    as_staff = members_asked_as_staff(session, [m.pk for m in members], participation)
    members = [m for m in members if m.pk not in as_staff]  # one person, one question (issue #57)
    if has_rule(participation):
        results = evaluate_members(participation.eligibility, [m.pk for m in members], session.date)
        members = [m for m in members if results[m.pk].ok]  # no invitation for people who cannot take part (E19)
    due = deadlines(session, participation)
    series = str(session.series_uuid) if getattr(session, "series_uuid", None) else ""
    extra = {
        "series": {"title": "", "dates": []},
        "deadlines": {
            "registration": _moment(due.registration_closes_at),
            "cancellation": _moment(due.cancellation_closes_at),
        },
        "participation": {"mode": participation.mode},
    }
    for member in members:
        for user, relation in accounts_for_member(member):
            if participation.mode == "opt_out":
                withdraw = ("cancel", f"{member.name} abmelden" if relation == "child" else "Abmelden")
            else:
                withdraw = ("unsubscribe", "Keine Mitteilungen über neue Dienste")
            bundle = f"session_published:{series}:{user.pk}:{member.pk}" if series else ""
            _participant_mail(
                "session_published",
                user,
                relation,
                member,
                session,
                participation,
                title=f"Neuer Termin für {member.name}: {session.title} am {_date(session.date)}",
                push="Neuer Termin",
                extra=extra,
                withdraw=withdraw,
                event_key=f"session_published:{session.pk}:{user.pk}:{member.pk}",
                bundle_key=bundle,
            )


@receiver(response_requested)
def on_response_requested(sender, session, member_ids, **kwargs):
    """Staff ask target people without a response (NOTIF-02.3): notice, e-mail and push with a quick action."""
    from members.models import Member
    from participation.service import deadlines, participation_for

    participation, _ = participation_for(session)
    due = deadlines(session, participation)
    extra = {
        "deadlines": {
            "registration": _moment(due.registration_closes_at),
            "cancellation": _moment(due.cancellation_closes_at),
        },
        "participation": {"mode": participation.mode},
    }
    stamp = timezone.now().strftime("%Y%m%d%H%M%S")
    for member in Member.objects.filter(pk__in=member_ids):
        for user, relation in accounts_for_member(member):
            if participation.mode == "opt_out":
                withdraw = ("cancel", f"{member.name} abmelden" if relation == "child" else "Abmelden")
            else:
                verb = "bewerben" if participation.mode == "assignment" else "anmelden"
                withdraw = ("register", f"{member.name} {verb}" if relation == "child" else verb.capitalize())
            _participant_mail(
                "response_requested",
                user,
                relation,
                member,
                session,
                participation,
                title=f"Bitte um Rückmeldung für {member.name}: {session.title} am {_date(session.date)}",
                push="Bitte um Rückmeldung",
                extra=extra,
                withdraw=withdraw,
                event_key=f"response_requested:{session.pk}:{stamp}:{user.pk}:{member.pk}",
            )


@receiver(session_changed)
def on_session_changed(sender, session, kind, old, new, member_ids, **kwargs):
    from members.models import Member
    from participation.models import Registration
    from participation.service import participation_for

    participation, _ = participation_for(session)
    states = dict(Registration.objects.filter(session=session).values_list("member_id", "state"))

    change = {
        "kind": kind,
        "old": describe_schedule(old),
        "new": describe_schedule(new) if kind != "changed" else f"Ort: {new.get('place') or '–'}",
    }
    label = "Abgesagt" if kind == "cancelled" else "Geändert"
    stamp = timezone.now().strftime("%Y%m%d%H%M%S")
    for member in Member.objects.filter(pk__in=member_ids):
        for user, relation in accounts_for_member(member):
            withdraw = _withdraw_for(
                states.get(member.pk, "registered" if participation.mode == "opt_out" else ""), member, relation
            )
            if kind == "cancelled" or withdraw is None:
                withdraw = ("unsubscribe", "Keine Mitteilungen über geänderte Dienste")
            _participant_mail(
                "session_changed",
                user,
                relation,
                member,
                session,
                participation,
                title=f"{label}: {session.title} ({_date(session.date)})",
                push=label,
                extra={"change": change},
                withdraw=withdraw,
                event_key=f"session_changed:{session.pk}:{stamp}:{user.pk}:{member.pk}",
            )


# ----------------------------------------------------------------------------- registrations
@receiver(registration_changed)
def on_registration_changed(
    sender, registration_id, session_id, member_id, from_state, to_state, actor_id, via, **kwargs
):
    from participation.models import Registration
    from participation.service import participation_for, waitlist_position

    registration = Registration.objects.select_related("session", "member").filter(pk=registration_id).first()
    if registration is None:
        return
    session, member = registration.session, registration.member
    participation, _ = participation_for(session)
    stamp = registration.state_changed_at.strftime("%Y%m%d%H%M%S%f") if registration.state_changed_at else "0"
    if via != "system":
        _staff_registration(registration, session, member, participation, stamp, from_state, to_state, actor_id)
    if to_state == "waitlisted" and from_state != "waitlisted":
        for user, relation in accounts_for_member(member):
            _participant_mail(
                "waitlist_placed",
                user,
                relation,
                member,
                session,
                participation,
                title=f"Warteliste: {session.title} ({_date(session.date)})",
                push="Auf der Warteliste",
                extra={
                    "waitlist": {
                        "position": waitlist_position(registration) or 0,
                        "slot": registration.preferred_slot.label if registration.preferred_slot_id else "",
                        "auto": participation.waitlist_mode == "auto",
                    }
                },
                withdraw=("waitlist_leave", "Von der Warteliste abmelden"),
                event_key=f"waitlist_placed:{registration_id}:{stamp}:{user.pk}",
            )
    elif from_state == "waitlisted" and to_state == "registered":
        from participation.service import deadlines

        due = deadlines(session, participation)
        for user, relation in accounts_for_member(member):
            _participant_mail(
                "waitlist_promoted",
                user,
                relation,
                member,
                session,
                participation,
                title=f"{member.name} ist nachgerückt: {session.title}",
                push="Nachgerückt",
                extra={"deadlines": {"cancellation": _moment(due.cancellation_closes_at)}},
                withdraw=("cancel", f"{member.name} abmelden" if relation == "child" else "Abmelden"),
                event_key=f"waitlist_promoted:{registration_id}:{stamp}:{user.pk}",
            )
    elif to_state in ("assigned", "not_selected") and via != "system":
        _assignment_mail(registration, session, member, participation, stamp, from_state)
    elif to_state == "cancelled" and via != "system":
        _staff_cancellation(registration, session, member, participation, stamp, actor_id)


def _assignment_mail(registration, session, member, participation, stamp, from_state):
    """E16: published assignment or a later single change (assigned / not selected)."""
    assigned = registration.state == "assigned"
    if not assigned and from_state == "not_selected":
        return
    slot = registration.slot.label if assigned and registration.slot_id else ""
    open_for_backfill = bool(getattr(participation, "assignment_keep_open", False))
    for user, relation in accounts_for_member(member):
        if assigned:
            withdraw = ("cancel", f"{member.name} abmelden" if relation == "child" else "Abmelden")
        else:
            withdraw = ("unsubscribe", "Keine weiteren Nachrichten zu diesem Dienst")
        label = "Zugeteilt" if assigned else "Nicht berücksichtigt"
        _participant_mail(
            "assign_published",
            user,
            relation,
            member,
            session,
            participation,
            title=f"{label}: {session.title} ({_date(session.date)})" + (f" · {slot}" if slot else ""),
            push=label,
            extra={
                "assignment": {
                    "result": registration.state,
                    "slot": slot,
                    "open_for_backfill": open_for_backfill,
                }
            },
            withdraw=withdraw,
            event_key=f"assign_published:{registration.pk}:{stamp}:{user.pk}",
        )


@receiver(place_freed)
def on_place_freed(sender, session_id, slot_label, waiting, **kwargs):
    """Manual waiting list or assignment: task "Platz frei, Warteliste prüfen" (E5, slot_free_manual)."""
    from training.models import TrainingSession

    session = TrainingSession.objects.filter(pk=session_id).first()
    if session is None:
        return
    primary, everyone = responsibles(session)
    if not everyone:
        return
    route = f"/training/sessions/{session.pk}/plan"
    where = f" ({slot_label})" if slot_label else ""
    item = notify(
        kind="slot_free_manual",
        category=InboxItem.Category.STAFFING,
        item_type=InboxItem.ItemType.TASK,
        title=f"Platz frei{where} – Warteliste prüfen · {session.title}, {_date(session.date)}",
        push_text=session_push_text("Platz frei, Warteliste prüfen", session),
        department=session.department_id,
        obj=session,
        permission=PLANNING,
        link=route,
        recipients=everyone,
    )
    stamp = timezone.now().strftime("%Y%m%d%H%M%S%f")
    for user in primary:
        open_url = _link(user, "open", {"r": route}, route)
        context = {
            **common_context(
                user, open_url=open_url, actions=[{"label": "Platz besetzen", "url": open_url, "style": "primary"}]
            ),
            "session": _session(session),
            "slot": {"label": slot_label},
            "waitlist": waiting,
        }
        queue_email(
            "slot_free_manual",
            user,
            context,
            event_key=f"slot_free_manual:{session.pk}:{stamp}:{user.pk}",
            explicit=True,
        )
        queue_push(user, item, "participation", explicit=True)


def _staff_mail(kind, users, session, item, route, label, extra, *, event):
    """E-mail (bundled per service and person) and push to staff recipients (NOTIF-02)."""
    for user in users:
        open_url = _link(user, "open", {"r": route}, route)
        context = {
            **common_context(user, open_url=open_url, actions=[{"label": label, "url": open_url, "style": "primary"}]),
            "session": _session(session),
            **extra,
        }
        queue_email(
            kind,
            user,
            context,
            event_key=f"{event}:{user.pk}",
            bundle_key=f"{kind}:{session.pk}:{user.pk}",
            delay=STAFF_MAIL_DELAY,
            explicit=True,
        )
        queue_push(user, item, "participation", explicit=True)


def _staff_registration(registration, session, member, participation, stamp, from_state, to_state, actor_id):
    """Registration (also waitlist or a cancellation taken back) and application for staff (NOTIF-02).

    Applications open one task per service ("Bewerbungen zuteilen"); it is done once the
    assignment was published or nobody applies any more. Registrations are a bundled notice.
    """
    from participation.models import Registration

    decided = to_state in ("assigned", "not_selected")
    if (
        from_state == "applied"
        and to_state != "applied"
        and (decided or not Registration.objects.filter(session=session, state="applied").exists())
    ):
        complete_tasks(obj=session, kind="reg_received", by=User.objects.filter(pk=actor_id).first())
    if to_state not in ("registered", "waitlisted", "applied") or from_state in ("registered", "waitlisted"):
        return  # moving up, staff seating a waiting person or no new registration at all
    inbox, mail = staff_recipients(session, actor_id)
    if not inbox:
        return
    route = f"/training/sessions/{session.pk}/plan"
    states = list(Registration.objects.filter(session=session).values_list("state", flat=True))
    counts = {state: states.count(state) for state in ("registered", "waitlisted", "applied", "assigned")}
    when = f"{session.title}, {_date(session.date)}"
    if to_state == "applied":
        title = f"Bewerbungen zuteilen ({counts['applied']} offen) · {when}"
        push_text = session_push_text(f"Bewerbungen zuteilen ({counts['applied']} offen)", session)
        item = _open_task(session, "reg_received", title, push_text)
        if item is None:
            item = notify(
                kind="reg_received",
                category=InboxItem.Category.REGISTRATIONS,
                item_type=InboxItem.ItemType.TASK,
                title=title,
                push_text=push_text,
                department=session.department_id,
                obj=session,
                permission=PLANNING,
                link=route,
                recipients=inbox,
            )
        else:
            _readdress(item, inbox)
        label = "Zuteilen"
    else:
        registered = counts["registered"] + counts["waitlisted"]
        amount = f"{registered} Anmeldung{'en' if registered != 1 else ''}"
        item = notify(
            kind="reg_received",
            category=InboxItem.Category.REGISTRATIONS,
            title=f"{amount} · {when}",
            push_text=session_push_text(amount, session),
            department=session.department_id,
            obj=session,
            permission=PLANNING,
            link=route,
            recipients=inbox,
            group_key=f"reg_received:session:{session.pk}",
        )
        label = "Meldungen ansehen"
    slot = registration.preferred_slot if to_state != "registered" else registration.slot
    entry = {
        "name": member.get_full_name(),
        "state": STATE_LABELS.get(to_state, to_state),
        "slot": slot.label if slot is not None else "",
        "at": _moment(registration.state_changed_at),
        "by_staff": registration.source == Registration.Source.STAFF,
    }
    _staff_mail(
        "reg_received",
        mail,
        session,
        item,
        route,
        label,
        {"entries": [entry], "counts": counts},
        event=f"reg_received:{registration.pk}:{stamp}",
    )


def _open_task(session, kind, title, push_text):
    """The open task of ``kind`` for ``session``, moved up with a new title, or None."""
    from django.db.models import F

    task = InboxItem.objects.filter(
        item_type=InboxItem.ItemType.TASK,
        task_state=InboxItem.TaskState.OPEN,
        kind=kind,
        object_type="training.trainingsession",
        object_id=session.pk,
    ).first()
    if task is None:
        return None
    InboxItem.objects.filter(pk=task.pk).update(
        count=F("count") + 1, title=title[:200], push_text=push_text, updated_at=timezone.now()
    )
    task.refresh_from_db()
    return task


def _readdress(item, users):
    """Mark ``item`` unread again for its recipients and add new ones."""
    from .models import InboxRecipient

    InboxRecipient.objects.filter(item=item).update(read_at=None, hidden_at=None)
    existing = set(InboxRecipient.objects.filter(item=item).values_list("user_id", flat=True))
    InboxRecipient.objects.bulk_create([InboxRecipient(item=item, user=u) for u in users if u.pk not in existing])


def _staff_cancellation(registration, session, member, participation, stamp, actor_id=None):
    from participation.models import Registration
    from participation.service import effective_defaults, session_start

    cancelled = Registration.objects.filter(session=session, state="cancelled").count()
    inbox, mail = staff_recipients(session, actor_id)
    if not inbox:
        return
    amount = f"{cancelled} Abmeldung{'en' if cancelled != 1 else ''}"
    title = f"{amount} · {session.title}, {_date(session.date)}"
    route = f"/training/sessions/{session.pk}/plan"
    item = notify(
        kind="reg_cancelled",
        category=InboxItem.Category.REGISTRATIONS,
        title=title,
        push_text=session_push_text(amount, session),
        department=session.department_id,
        obj=session,
        permission=PLANNING,
        link=route,
        recipients=inbox,
        group_key=f"reg_cancelled:session:{session.pk}",
    )
    seated = Registration.objects.filter(session=session).exclude(state="cancelled").count()
    urgent_hours = effective_defaults(session.department_id).get("urgent_notice_h") or 48
    start = session_start(session)
    missing = []
    if start is not None and start - timezone.now() <= timedelta(hours=urgent_hours):
        missing = _staffing_missing(session, participation)
    if missing:
        notify(
            kind="staffing_at_risk",
            category=InboxItem.Category.STAFFING,
            item_type=InboxItem.ItemType.TASK,
            title=f"Mindestbesetzung gefährdet · {session.title}, {_date(session.date)}",
            push_text=session_push_text("Mindestbesetzung gefährdet", session),
            department=session.department_id,
            obj=session,
            permission=PLANNING,
            link=route,
            recipients=inbox,
        )
    extra = {
        "cancellations": [
            {
                # Data minimisation: first name and initial, never the (possibly health-related) reason.
                "name": f"{member.name} {member.lastname[:1]}.".strip() if member.lastname else member.name,
                "at": _moment(registration.state_changed_at),
            }
        ],
        "counts": {"expected": seated, "cancelled": cancelled},
        "staffing": {"missing": missing},
    }
    _staff_mail(
        "reg_cancelled",
        mail,
        session,
        item,
        route,
        "Meldungen ansehen",
        extra,
        event=f"reg_cancelled:{registration.pk}:{stamp}",
    )


def _staffing_missing(session, participation):
    """Positions below their minimum (PART-04.1), ``[{label, count}]``."""
    from participation import slots
    from participation.models import Registration
    from participation.service import SEATED

    positions = slots.slots_for(participation)
    held = slots.held_by_slot(Registration.objects.filter(session=session, state__in=SEATED).only("slot_id"))
    result = slots.staffing(participation, positions, held, seated=sum(held.values()))
    return result["missing"] if result else []


@receiver(eligibility_conflict)
def on_eligibility_conflict(sender, session, registration_ids, **kwargs):
    from participation.models import Registration

    registrations = list(Registration.objects.select_related("member").filter(pk__in=registration_ids))
    if not registrations:
        return
    primary, everyone = responsibles(session)
    if not everyone:
        return
    route = f"/training/sessions/{session.pk}/plan"
    item = notify(
        kind="eligibility_conflict",
        category=InboxItem.Category.STAFFING,
        item_type=InboxItem.ItemType.TASK,
        title=f"Voraussetzung nicht mehr erfüllt · {session.title}, {_date(session.date)}",
        push_text=session_push_text("Voraussetzung nicht mehr erfüllt", session),
        department=session.department_id,
        obj=session,
        permission=PLANNING,
        link=route,
        recipients=everyone,
    )
    conflicts = [
        {
            "name": r.member.get_full_name(),
            "reason": "; ".join(r.conflict_reasons or []) or "Voraussetzung nicht erfüllt",
        }
        for r in registrations
    ]
    key = "-".join(str(r.pk) for r in registrations)
    for user in primary:
        open_url = _link(user, "open", {"r": route}, route)
        context = {
            **common_context(
                user, open_url=open_url, actions=[{"label": "Meldungen ansehen", "url": open_url, "style": "primary"}]
            ),
            "session": _session(session),
            "conflicts": conflicts,
        }
        queue_email(
            "eligibility_conflict",
            user,
            context,
            event_key=f"eligibility_conflict:{session.pk}:{key}:{user.pk}",
            explicit=True,
        )
        queue_push(user, item, "participation", explicit=True)
