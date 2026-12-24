"""Reporting and reading are separate rights: whoever reports does not read the report again."""

from departments.models import Department
from departments.role_assignments import scoped_permission
from members.models import Member
from operations import access as operation_access
from operations.models import Operation
from portal.permissions import StaffAccountRequired
from qualifications.access import department_members
from training.models import TrainingSession
from training.visibility import visible_sessions

VIEW = "accidents.view_accidentreport"
ADD = "accidents.add_accidentreport"
CHANGE = "accidents.change_accidentreport"


def may(user, permission, department_id):
    return user.is_active and (user.is_superuser or scoped_permission(user, permission, department_id))


def departments_for(user, permission):
    return [d for d in Department.objects.filter(is_active=True).order_by("name") if may(user, permission, d.pk)]


class AccidentAccess(StaffAccountRequired):
    """Staff accounts that may report or read in at least one department; each action checks the exact right."""

    message = "Keine Berechtigung für Unfallmeldungen."

    def has_permission(self, request, view):
        if not request.user.is_authenticated or not super().has_permission(request, view):
            return False
        if request.user.is_superuser:
            return True
        return any(departments_for(request.user, permission) for permission in (VIEW, ADD))


def usable_operations(user):
    return Operation.objects.filter(department__in=operation_access.allowed_departments(user, operation_access.VIEW))


def usable_sessions(user):
    departments = [d.pk for d in departments_for(user, "training.view_trainingsession")]
    return visible_sessions(user, TrainingSession.objects.filter(department__in=departments))


def people(department_id, operation=None):
    """Who can be named: the department, and everybody who was at the operation."""
    members = department_members(department_id)
    if operation is None:
        return members
    ids = set(members.values_list("pk", flat=True)) | set(operation.people.values_list("member_id", flat=True))
    return Member.objects.filter(pk__in=ids).order_by("lastname", "name", "pk")
