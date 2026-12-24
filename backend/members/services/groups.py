"""Group membership of members (issue #76).

``Member.groups`` is changed only here. Whether a member may be in several groups of one
department is the department's ``GroupPolicy``; without one the organisation row applies, and
without any row a member has at most one group per department (the behaviour before #76).
Central groups (``department`` NULL) follow the organisation row.
"""

from collections import Counter
from collections.abc import Iterable

from django.db import transaction
from django.db.models import Count, Q, QuerySet
from rest_framework.exceptions import ValidationError

from members.models import Group, GroupPolicy, Member

FOREIGN_DEPARTMENT = "foreign_department"
SINGLE_GROUP_ONLY = "single_group_only"


def policy_map(department_ids: Iterable[int | None]) -> dict[int | None, bool]:
    """``allow_multiple_groups`` per department id; key ``None`` is the organisation default."""
    ids = {pk for pk in department_ids if pk is not None}
    rows = dict(
        GroupPolicy.objects.filter(Q(department_id__in=ids) | Q(department__isnull=True)).values_list(
            "department_id", "allow_multiple_groups"
        )
    )
    org = rows.get(None, False)
    return {None: org, **{pk: rows.get(pk, org) for pk in ids}}


def allows_multiple(department_id: int | None) -> bool:
    return policy_map([department_id])[department_id]


def members_in_groups(group_ids: Iterable[int], queryset: QuerySet | None = None) -> QuerySet:
    """Members in at least one of the groups, each exactly once.

    A subquery on the through table instead of ``filter(groups__in=…).distinct()``: callers slice,
    use ``.only()``/``values_list`` and notify every row, and a join would repeat a member that is
    in two of the groups (one invitation per group, issue #76).
    """
    base = Member.objects.all() if queryset is None else queryset
    through = Member.groups.through.objects.filter(group_id__in=list(group_ids))
    return base.filter(pk__in=through.values("member_id"))


def validate_groups(department_ids: Iterable[int], groups: Iterable[Group]) -> None:
    """Raise unless every group belongs to one of the departments (or is central) and the
    departments that allow one group only have at most one."""
    allowed = set(department_ids)
    groups = list(groups)
    foreign = [group.name for group in groups if group.department_id is not None and group.department_id not in allowed]
    if foreign:
        raise ValidationError(
            {"groups": f"Gruppe gehört nicht zu den Abteilungen des Mitglieds: {', '.join(foreign)}."},
            code=FOREIGN_DEPARTMENT,
        )
    per_department = Counter(group.department_id for group in groups)
    policies = policy_map(per_department)
    crowded = [pk for pk, count in per_department.items() if count > 1 and not policies[pk]]
    if crowded:
        raise ValidationError(
            {"groups": "In dieser Abteilung ist nur eine Gruppe pro Mitglied erlaubt."}, code=SINGLE_GROUP_ONLY
        )


def _locked(member: Member) -> Member:
    """Lock the member row so two concurrent changes cannot both pass the one-group check."""
    return Member.objects.select_for_update().get(pk=member.pk)


def _department_ids(member: Member) -> list[int]:
    return list(member.departments.values_list("pk", flat=True))


@transaction.atomic
def set_groups(member: Member, groups: Iterable[Group]) -> None:
    """Replace all groups of the member (member form)."""
    locked = _locked(member)
    groups = list(groups)
    validate_groups(_department_ids(locked), groups)
    locked.groups.set(groups)


@transaction.atomic
def change_groups(member: Member, add: Iterable[Group] = (), remove: Iterable[Group] = ()) -> list[Group]:
    """Add and remove groups in one step (board): a move is add plus remove.

    Never moves on its own: adding a second group where only one is allowed is rejected, so the
    caller has to say which group to leave. Returns the member's groups afterwards.
    """
    locked = _locked(member)
    remove_ids = {group.pk for group in remove}
    current = [group for group in locked.groups.all() if group.pk not in remove_ids]
    current_ids = {group.pk for group in current}
    result = current + [group for group in add if group.pk not in current_ids]
    validate_groups(_department_ids(locked), result)
    locked.groups.set(result)
    return result


@transaction.atomic
def prune_foreign_groups(member: Member) -> None:
    """Drop groups of departments the member no longer belongs to (after a department change)."""
    locked = _locked(member)
    department_ids = _department_ids(locked)
    stale = locked.groups.exclude(department__isnull=True).exclude(department_id__in=department_ids)
    locked.groups.remove(*stale)


def conflicts_if_single(department_id: int | None) -> QuerySet:
    """Members that would break "one group only" in the department (``None``: central groups)."""
    links = Member.groups.through.objects.filter(group__department_id=department_id)
    if department_id is None:
        links = Member.groups.through.objects.filter(group__department__isnull=True)
    crowded = links.values("member_id").annotate(n=Count("pk")).filter(n__gt=1).values("member_id")
    return Member.objects.filter(pk__in=crowded)


def conflicts_when_single(policy_department_id: int | None) -> QuerySet:
    """Members in several groups wherever switching this policy row to "one group" would apply.

    The organisation row also governs central groups and every department without a row.
    """
    if policy_department_id is not None:
        return conflicts_if_single(policy_department_id)
    from departments.models import Department

    inheriting = Department.objects.exclude(group_policy__isnull=False).values_list("pk", flat=True)
    result = conflicts_if_single(None)
    for department_id in inheriting:
        result = result | conflicts_if_single(department_id)
    return result.distinct()


def group_names(member: Member) -> str:
    """The member's group names for lists and exports ("Gruppe 1, Leistungsgruppe")."""
    return ", ".join(sorted(group.name for group in member.groups.all()))


def latest_group(member: Member) -> Group | None:
    """The group assigned last; for systems that know only one group per person (MPF)."""
    link = Member.groups.through.objects.filter(member=member).select_related("group").order_by("-pk").first()
    return link.group if link else None


@transaction.atomic
def set_single_synced_group(member: Member, group: Group | None, department_id: int | None) -> None:
    """MPF knows one group per person: make ``group`` the latest one, or clear it.

    Groups assigned by hand stay where the department allows several.
    """
    if group is not None:
        if latest_group(member) == group:
            return
        member.groups.remove(group)  # re-added below, so it becomes the latest
        assign_synced_group(member, group)
        return
    locked = _locked(member)
    groups = locked.groups.filter(Q(department_id=department_id) | Q(department__isnull=True))
    if not allows_multiple(department_id):
        locked.groups.remove(*groups)
        return
    latest = latest_group(locked)
    if latest is not None:
        locked.groups.remove(latest)


@transaction.atomic
def assign_synced_group(member: Member, group: Group) -> None:
    """An external sync (Spond) puts the member into ``group``.

    One group per department: it replaces the member's group in that department, as the single
    group field did. Several allowed: it is added and groups assigned by hand stay.
    """
    locked = _locked(member)
    if locked.groups.filter(pk=group.pk).exists():
        return
    if not allows_multiple(group.department_id):
        same = locked.groups.filter(department_id=group.department_id)
        if group.department_id is None:
            same = locked.groups.filter(department__isnull=True)
        locked.groups.remove(*same)
    locked.groups.add(group)
