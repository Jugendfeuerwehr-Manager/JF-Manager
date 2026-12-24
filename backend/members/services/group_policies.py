"""Whether members may belong to several groups, per department (issue #76).

The organisation row (``department`` NULL) is the default for departments without a row of their
own and for central groups. A department row can be removed again ("wie Organisation"). Switching
anything to "one group" is refused while members of the affected scope are in several groups:
nothing is removed automatically.
"""

from django.db import transaction
from django.db.models import QuerySet
from rest_framework.exceptions import ValidationError

from departments.models import Department
from members.models import GroupPolicy
from members.services.groups import conflicts_if_single, conflicts_when_single

EDIT_PERMISSION = "members.change_group"


class StalePolicy(Exception):
    """The row changed since the client read it."""


class MultipleGroupsInUse(Exception):
    """Switching to "one group" would break existing memberships."""

    def __init__(self, members: QuerySet, department_ids: list[int | None]):
        super().__init__("Mitglieder sind noch in mehreren Gruppen.")
        self.members = members
        self.department_ids = department_ids


def _row(department: Department | None, *, lock: bool = False) -> GroupPolicy | None:
    rows = GroupPolicy.objects.select_for_update() if lock else GroupPolicy.objects.all()
    if department is None:
        return rows.filter(department__isnull=True).first()
    return rows.filter(department=department).first()


def _inheriting_department_ids() -> list[int]:
    return list(Department.objects.filter(group_policy__isnull=True).values_list("pk", flat=True))


def _check_single(department: Department | None) -> None:
    """Raise when "one group" in this scope would conflict with today's memberships."""
    if department is None:
        members = conflicts_when_single(None)
        scope = [None, *_inheriting_department_ids()]
    else:
        members = conflicts_if_single(department.pk)
        scope = [department.pk]
    if members.exists():
        raise MultipleGroupsInUse(members, scope)


@transaction.atomic
def set_policy(*, department: Department | None, allow_multiple: bool | None, version: int, user) -> None:
    """Store the setting of one row; ``allow_multiple=None`` removes a department row.

    ``version`` is the one the client read (0 while there is no row); a mismatch raises
    ``StalePolicy``. The caller has checked the right to edit this row.
    """
    if department is None and allow_multiple is None:
        raise ValidationError({"allow_multiple_groups": "Die Organisation braucht einen Wert."})
    row = _row(department, lock=True)
    if version != (row.version if row else 0):
        raise StalePolicy

    org_row = row if department is None else _row(None)
    org_value = org_row.allow_multiple_groups if org_row else False
    effective = org_value if allow_multiple is None else allow_multiple
    if not effective:
        _check_single(department)

    if allow_multiple is None:
        if row:
            row.delete()
        return
    if row is None:
        GroupPolicy.objects.create(department=department, allow_multiple_groups=allow_multiple, updated_by=user)
        return
    row.allow_multiple_groups = allow_multiple
    row.updated_by = user
    row.version += 1
    row.save()
