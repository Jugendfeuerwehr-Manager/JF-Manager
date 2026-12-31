"""Membership movements. Every join, stage change and exit goes through here so reports can count it.

Events are written per department: a member in two departments counts in both reports.
"""

from dataclasses import dataclass

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from members.services.membership_leave import record_leave
from membership.models import MembershipEvent, StatisticsProfile

Kind = MembershipEvent.Kind


def _department_ids(member):
    return list(member.departments.values_list("id", flat=True)) or [None]


def _write(member, *, kind, on, by=None, department_ids=None, **fields):
    department_ids = department_ids if department_ids is not None else _department_ids(member)
    return MembershipEvent.objects.bulk_create(
        MembershipEvent(member=member, department_id=department_id, date=on, kind=kind, created_by=by, **fields)
        for department_id in department_ids
    )


@dataclass(frozen=True)
class DepartmentKinds:
    """Which departments decide whether a member moved from the youth into an Einsatzabteilung."""

    operational: frozenset
    #: "Sonstige Abteilung", e.g. a marching band: belonging to it does not keep anyone in the youth
    other: frozenset

    @classmethod
    def load(cls):
        kinds = StatisticsProfile.OrgKind
        ids = {kinds.OPERATIONAL: set(), kinds.OTHER: set()}
        rows = StatisticsProfile.objects.filter(org_kind__in=ids).values_list("org_kind", "department_id")
        for kind, department_id in rows:
            ids[kind].add(department_id)
        return cls(frozenset(ids[kinds.OPERATIONAL]), frozenset(ids[kinds.OTHER]))

    def is_youth(self, department_id):
        return department_id not in self.operational and department_id not in self.other

    def only_operational(self, department_ids):
        """Whether the member belongs to an Einsatzabteilung and to no youth department."""
        return any(pk in self.operational for pk in department_ids) and not any(map(self.is_youth, department_ids))


def best_exit(events):
    """The exit that says most about a leave: one with kind or reason before a bare one."""
    return next(
        (event for event in events if event.kind == Kind.EXIT_EA or event.exit_reason), next(iter(events), None)
    )


def _departments_missing_join(member):
    """Current and former departments of the member without a logged join."""
    joined, known = set(), set(member.departments.values_list("id", flat=True))
    for department_id, kind in member.membership_events.exclude(department=None).values_list("department_id", "kind"):
        known.add(department_id)
        if kind in MembershipEvent.JOIN_KINDS:
            joined.add(department_id)
    if not known:
        return [None]
    return sorted(known - joined)


def admit(member, *, on=None, kind=Kind.JOINED_NEW, by=None, note="", department_ids=None):
    """Record that ``member`` joined (call after the departments are assigned)."""
    if kind not in MembershipEvent.JOIN_KINDS:
        raise ValidationError({"kind": "Keine gültige Zugangsart."})
    on = on or member.joined or timezone.localdate()
    return _write(member, kind=kind, on=on, by=by, to_status=member.status, note=note, department_ids=department_ids)


def record_join_date(member, *, previous_joined, kind=None, by=None):
    """Keep the join movement in step with ``member.joined`` as edited in the member form.

    A new date moves the join logged for the old date, a removed date removes it, ``kind``
    changes how it counts. A join date without a logged join (older data) gets one, so the
    report no longer has to guess "neu". Transfers on other dates stay untouched.
    """
    if kind is not None and kind not in MembershipEvent.JOIN_KINDS:
        raise ValidationError({"join_kind": "Keine gültige Zugangsart."})
    if previous_joined == member.joined and kind is None:
        return
    logged = member.membership_events.filter(kind__in=MembershipEvent.JOIN_KINDS, date=previous_joined)
    if member.joined is None:
        logged.delete()
        return
    if previous_joined is not None and logged.exists():
        logged.update(date=member.joined, **({"kind": kind} if kind else {}))
        return
    if member.membership_events.filter(kind__in=MembershipEvent.JOIN_KINDS, date=member.joined).exists():
        return
    admit(
        member,
        on=member.joined,
        kind=kind or Kind.JOINED_NEW,
        by=by,
        department_ids=_departments_missing_join(member),
    )


def current_exit(member):
    """The exit logged for the member's leave date (the one with a reason first), or ``None``."""
    if member.left_at is None:
        return None
    return best_exit(member.membership_events.filter(kind__in=MembershipEvent.EXIT_KINDS, date=member.left_at))


def sync_exit(member, *, left_at, kind=None, exit_reason="", by=None, department_ids=None):
    """The leave date from the member form, logged like the leave dialog does.

    Does nothing if the date stayed and no kind was chosen (older leaves without a logged exit
    stay as they are), or if date, kind and reason match what is logged, so saving the form
    unchanged does not rewrite the movement (and keeps corrections made in the timeline).
    """
    if left_at == member.left_at and kind is None and not exit_reason:
        return member
    kind = kind or Kind.EXIT_OTHER
    logged = current_exit(member)
    unchanged = (
        left_at == member.left_at and logged is not None and (logged.kind, logged.exit_reason) == (kind, exit_reason)
    )
    if unchanged:
        return member
    return record_exit(
        member, left_at=left_at, kind=kind, exit_reason=exit_reason, by=by, department_ids=department_ids
    )


def record_stage_change(member, *, from_status, by=None, on=None):
    """Log a status change that was saved on ``member``; does nothing if the status stayed."""
    if (from_status.pk if from_status else None) == member.status_id:
        return []
    return _write(
        member,
        kind=Kind.STAGE_CHANGED,
        on=on or timezone.localdate(),
        by=by,
        from_status=from_status,
        to_status=member.status,
    )


def record_department_changes(member, *, added, removed, by=None, on=None):
    """Moving between departments is a transfer: a join in the new one, an exit in the old one.

    Moving from the youth into an Einsatzabteilung is an ``exit_ea``, also for a member who
    stays in a department of the kind "Sonstige Abteilung" (marching band). Any other exit has no
    reason yet; the annual report lists it so the leadership can complete it.

    Not every change is a transfer: a former member no longer moves, the first department of a
    member takes over what was logged without one, and undoing a change on the same day removes
    the movement instead of adding the opposite one.
    """
    on = on or timezone.localdate()
    added, removed = set(added), set(removed)
    current = set(member.departments.values_list("id", flat=True))
    if added and added == current and not removed:
        added -= _adopt_unassigned(member, added)
    if member.left_at is not None and member.left_at <= on:
        return []

    transfers = member.membership_events.filter(date=on)
    returned = transfers.filter(kind__in=MembershipEvent.EXIT_KINDS, department_id__in=added)
    # A join on the member's own join date is the admission, not a transfer to undo.
    mistaken = transfers.filter(kind=Kind.JOINED_OTHER_ORG, department_id__in=removed).exclude(date=member.joined)
    added -= _undo(returned)
    removed -= _undo(mistaken)

    kinds = DepartmentKinds.load()
    to_operational = kinds.only_operational(current)
    events = []
    if added:
        events += _write(member, kind=Kind.JOINED_OTHER_ORG, on=on, by=by, department_ids=sorted(added))
    for department_id in sorted(removed):
        kind = Kind.EXIT_EA if to_operational and kinds.is_youth(department_id) else Kind.EXIT_OTHER
        events += _write(member, kind=kind, on=on, by=by, department_ids=[department_id])
    return events


def _undo(events):
    """Delete ``events`` and return their departments."""
    department_ids = set(events.values_list("department_id", flat=True))
    events.delete()
    return department_ids


def _adopt_unassigned(member, department_ids):
    """Give movements logged without a department to the member's first department(s).

    Returns the departments that got a join this way and therefore need no transfer.
    """
    unassigned = list(member.membership_events.filter(department=None).order_by("pk"))
    if not unassigned:
        return set()
    first, *others = sorted(department_ids)
    for department_id in others:
        for event in unassigned:
            _write(
                member,
                kind=event.kind,
                on=event.date,
                by=event.created_by,
                department_ids=[department_id],
                exit_reason=event.exit_reason,
                from_status=event.from_status,
                to_status=event.to_status,
                note=event.note,
            )
    member.membership_events.filter(pk__in=[event.pk for event in unassigned]).update(department=first)
    joined = any(event.kind in MembershipEvent.JOIN_KINDS for event in unassigned)
    return set(department_ids) if joined else set()


def record_exit(
    member, *, left_at, status=None, kind=Kind.EXIT_OTHER, exit_reason="", by=None, note="", department_ids=None
):
    """Leave (or with ``left_at=None`` withdraw the leave) and log the movement.

    Wraps ``members.services.membership_leave.record_leave``, the only writer of ``left_at``.
    ``department_ids`` names the departments the member left (default: the current ones); a
    correction stays in the departments the leave was logged for.
    """
    if left_at is not None and kind not in MembershipEvent.EXIT_KINDS:
        raise ValidationError({"kind": "Keine gültige Abgangsart."})
    if exit_reason and kind != Kind.EXIT_OTHER:
        raise ValidationError({"exit_reason": "Ein Grund gehört nur zu „Abgang sonstige“."})

    with transaction.atomic():
        previous_left_at = member.left_at
        previous_status = member.status
        replaced = set()
        record_leave(member, left_at=left_at, status=status)
        # A withdrawn or re-dated leave replaces the movement logged for the old date.
        if previous_left_at is not None:
            replaced = _undo(
                member.membership_events.filter(kind__in=MembershipEvent.EXIT_KINDS, date=previous_left_at)
            )
        if left_at is None:
            _log_moves_while_left(member, replaced - {None}, department_ids, by=by)
            return member
        _write(
            member,
            kind=kind,
            on=left_at,
            by=by,
            department_ids=sorted(replaced - {None}) or department_ids or None,
            exit_reason=exit_reason,
            from_status=previous_status,
            to_status=member.status,
            note=note,
        )
    return member


def _log_moves_while_left(member, left_department_ids, department_ids=None, *, by=None):
    """A former member's departments change without a movement; coming back makes it a transfer.

    ``department_ids`` are the departments before the change being saved right now, if any.
    """
    current = set(department_ids or member.departments.values_list("id", flat=True))
    removed = left_department_ids - current
    if not removed:
        return
    logged = set(member.membership_events.values_list("department_id", flat=True))
    record_department_changes(member, added=current - logged, removed=removed, by=by)


def correct_event(event, **values):
    """Correct a logged movement. Moving the date of the member's join or leave moves that too."""
    member, previous = event.member, event.date
    moved = values.get("date", previous) != previous
    with transaction.atomic():
        if moved and event.kind in MembershipEvent.EXIT_KINDS and member.left_at == previous:
            record_leave(member, left_at=values["date"])
            _move(member, MembershipEvent.EXIT_KINDS, previous, values["date"])
        if moved and event.kind in MembershipEvent.JOIN_KINDS and member.joined == previous:
            if member.left_at is not None and values["date"] > member.left_at:
                raise ValidationError({"date": "Der Eintritt kann nicht nach dem Austritt liegen."})
            member.joined = values["date"]
            member.save(update_fields=["joined"])
            _move(member, MembershipEvent.JOIN_KINDS, previous, values["date"])
        for field, value in values.items():
            setattr(event, field, value)
        event.save(update_fields=list(values))
    return event


def _move(member, kinds, previous, on):
    member.membership_events.filter(kind__in=kinds, date=previous).update(date=on)


def remove_event(event):
    """Delete a wrongly logged join or exit.

    The movement behind the member's own join or leave date stays: without it the report would
    count the bare date. That one is changed through the member form or by withdrawing the leave.
    """
    member = event.member
    if event.kind in MembershipEvent.JOIN_KINDS:
        kinds, own_date = MembershipEvent.JOIN_KINDS, member.joined
        message = "Dieser Zugang gehört zum Eintrittsdatum. Ändere ihn unter „Bearbeiten“ am Mitglied."
    elif event.kind in MembershipEvent.EXIT_KINDS:
        kinds, own_date = MembershipEvent.EXIT_KINDS, member.left_at
        message = "Dieser Abgang gehört zum Austrittsdatum. Nimm dafür den Austritt zurück."
    else:
        raise ValidationError({"detail": "Nur Zu- und Abgänge lassen sich entfernen."})
    twins = member.membership_events.filter(kind__in=kinds, date=event.date).exclude(pk=event.pk)
    if event.date == own_date and not twins.exists():
        raise ValidationError({"detail": message})
    event.delete()
