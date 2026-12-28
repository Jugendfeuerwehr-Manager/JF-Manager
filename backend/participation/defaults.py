"""Defaults and staff circles per department (issue #57); the rules for changing them.

The organisation row (``department`` NULL) applies to departments without a row of their own.
Removing a department row means "wie Organisation".
"""

from django.db import transaction
from django.db.models import Q
from rest_framework.exceptions import ValidationError

from .audience import MAX_REMINDER_HOURS, MAX_REMINDERS, department_staff
from .models import ParticipationDefaults, StaffCircle
from .service import HARD_DEFAULTS


class StaleRow(Exception):
    """The row changed since the client read it."""


def clean_reminders(hours):
    """Distinct hours, longest first; raises ``ValueError`` with a message for the user."""
    if not isinstance(hours, list) or any(isinstance(h, bool) or not isinstance(h, int) for h in hours):
        raise ValueError("Zeitpunkte müssen ganze Stunden sein.")
    hours = sorted(set(hours), reverse=True)
    if len(hours) > MAX_REMINDERS:
        raise ValueError(f"Höchstens {MAX_REMINDERS} Erinnerungen je Reihe.")
    if hours and (hours[-1] < 1 or hours[0] > MAX_REMINDER_HOURS):
        raise ValueError("Erinnerungen sind frühestens 14 Tage und spätestens 1 Stunde vorher möglich.")
    return hours


def row_values(row):
    return {key: getattr(row, key) for key in HARD_DEFAULTS}


@transaction.atomic
def set_defaults(*, department, values, version):
    """Store one row; ``values=None`` removes a department row. The caller has checked the right."""
    rows = ParticipationDefaults.objects.select_for_update()
    scope = Q(department=department) if department else Q(department__isnull=True)
    row = rows.filter(scope).first()
    if version != (row.version if row else 0):
        raise StaleRow
    if values is None:
        if department is None:
            raise ValidationError({"values": "Die Organisation braucht eigene Werte."})
        if row:
            row.delete()
        return
    if row is None:
        from .service import effective_defaults

        inherited = effective_defaults(department.pk if department else None)
        row = ParticipationDefaults(department=department, version=0, **inherited)
    for name, value in values.items():
        setattr(row, name, value)
    row.version += 1
    row.save()


def assignable_roles(department_id):
    """Role groups in use in the department; private groups of single accounts are no roles."""
    from django.contrib.auth.models import Group

    from departments.models import PersonalPermissionSet

    private = PersonalPermissionSet.objects.values("group_id")
    staff = department_staff(department_id)
    in_use = Group.objects.filter(department_assignments__department_id=department_id).filter(
        department_assignments__user__in=staff
    )
    return in_use.exclude(pk__in=private).distinct().order_by("name")


@transaction.atomic
def save_circle(circle, *, name, user_ids, role_ids, is_default, archived, version=None):
    """Create (unsaved ``circle``) or change a circle; the caller has checked the right."""
    from django.utils import timezone

    if circle.pk:
        circle = StaffCircle.objects.select_for_update().get(pk=circle.pk)
        if version != circle.version:
            raise StaleRow
    users = list(department_staff(circle.department_id).filter(pk__in=user_ids))
    if len(users) != len(set(user_ids)):
        raise ValidationError({"users": "Eine Person hat keine Rolle in dieser Abteilung."})
    known = set(circle.roles.values_list("pk", flat=True)) if circle.pk else set()
    known |= set(assignable_roles(circle.department_id).values_list("pk", flat=True))
    if not set(role_ids) <= known:
        raise ValidationError({"roles": "Unbekannte Rolle in dieser Abteilung."})
    same_name = StaffCircle.objects.filter(
        department_id=circle.department_id, name__iexact=name, archived_at__isnull=True
    ).exclude(pk=circle.pk)
    if not archived and same_name.exists():
        raise ValidationError({"name": "Einen Personenkreis mit diesem Namen gibt es schon."})
    is_default = is_default and not archived
    if is_default:
        StaffCircle.objects.filter(department_id=circle.department_id, is_default=True).exclude(pk=circle.pk).update(
            is_default=False
        )
    circle.name, circle.is_default = name, is_default
    circle.archived_at = (circle.archived_at or timezone.now()) if archived else None
    circle.version = circle.version + 1 if circle.pk else 1
    circle.save()
    circle.users.set(users)
    circle.roles.set(role_ids)
    return circle
