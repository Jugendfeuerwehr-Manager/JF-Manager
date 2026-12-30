"""Find movements older versions logged wrongly around department changes, and repair them.

Only unambiguous cases are proposed; everything else is a warning in the annual report and
stays a decision of the leadership.
"""

from collections import defaultdict
from dataclasses import dataclass

from django.db import transaction

from members.models import Member
from membership.models import MembershipEvent
from membership.services.lifecycle import DepartmentKinds

Kind = MembershipEvent.Kind
JOINS, EXITS = MembershipEvent.JOIN_KINDS, MembershipEvent.EXIT_KINDS


@dataclass
class Finding:
    event: MembershipEvent
    message: str
    #: fields to change; ``None`` removes the movement
    changes: dict | None = None


def _bare_exit(event):
    return event.kind == Kind.EXIT_OTHER and not event.exit_reason


def _undone_transfers(member, events):
    """A department removed and put back (or added and removed) on the same day."""
    by_place = defaultdict(list)
    for event in events:
        is_transfer = event.kind == Kind.JOINED_OTHER_ORG or _bare_exit(event)
        if is_transfer and event.date not in (member.joined, member.left_at):
            by_place[(event.department_id, event.date)].append(event)
    for same_day in by_place.values():
        joins = [event for event in same_day if event.kind in JOINS]
        exits = [event for event in same_day if event.kind in EXITS]
        for pair in zip(joins, exits, strict=False):
            for event in pair:
                yield Finding(event, "Abteilung am selben Tag entfernt und wieder hinzugefügt: entfernen")


def _moves_after_leaving(member, events):
    """Department changes of a former member, and a leave logged in the later department."""
    if member.left_at is None:
        return
    leaves = [event for event in events if event.kind in EXITS and event.date == member.left_at]
    if not leaves:
        return
    late = [
        event
        for event in events
        if event.date > member.left_at and (event.kind == Kind.JOINED_OTHER_ORG or _bare_exit(event))
    ]
    for event in late:
        yield Finding(event, "Abteilungswechsel nach dem Austritt: entfernen")

    places = {leave.department_id for leave in leaves}
    left = [event for event in late if event.kind in EXITS and event.department_id not in places]
    entered = {event.department_id for event in late if event.kind in JOINS}
    entered -= {event.department_id for event in events if event.kind in JOINS and event not in late}
    misplaced = [leave for leave in leaves if leave.department_id in entered]
    if len(left) == 1 and len(misplaced) == 1:
        yield Finding(
            misplaced[0],
            "Austritt bei der falschen Abteilung: der bisherigen Abteilung zuordnen",
            {"department": left[0].department},
        )


def _unassigned(departments, events):
    if len(departments) != 1:
        return
    for event in events:
        if event.department_id is None:
            yield Finding(event, "Eintrag ohne Abteilung: der Abteilung zuordnen", {"department": departments[0]})


def _operational_transfers(member, departments, events, kinds):
    """Moves from the youth into an Einsatzabteilung that were logged as an exit without reason."""
    current = {department.pk for department in departments}
    if not kinds.only_operational(current):
        return
    entered = [
        event.date
        for event in events
        if event.kind in JOINS and event.department_id in current and event.department_id in kinds.operational
    ]
    for event in events:
        if event.department_id is None or not kinds.is_youth(event.department_id) or not _bare_exit(event):
            continue
        if event.date == member.left_at or not any(day <= event.date for day in entered):
            continue
        yield Finding(event, "Wechsel in die Einsatzabteilung: als Übertritt zählen", {"kind": Kind.EXIT_EA})


def check(members=None):
    """The findings of all (or the given) members, ready for ``repair``."""
    members = members if members is not None else Member.objects.all()
    kinds = DepartmentKinds.load()
    findings = []
    for member in members.filter(membership_events__isnull=False).distinct().order_by("pk"):
        events = list(member.membership_events.select_related("department").order_by("date", "pk"))
        departments = list(member.departments.all())
        handled = set()
        for finding in (
            *_undone_transfers(member, events),
            *_moves_after_leaving(member, events),
            *_unassigned(departments, events),
            *_operational_transfers(member, departments, events, kinds),
        ):
            if finding.event.pk in handled:
                continue
            handled.add(finding.event.pk)
            findings.append(finding)
    return findings


def repair(findings):
    with transaction.atomic():
        for finding in findings:
            if finding.changes is None:
                finding.event.delete()
                continue
            for field, value in finding.changes.items():
                setattr(finding.event, field, value)
            finding.event.save(update_fields=list(finding.changes))
