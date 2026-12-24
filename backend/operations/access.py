"""Wer darf was an einem Einsatz, und welche Mitglieder und Geräte dürfen daran stehen.

Mitglieder und Geräte werden nie nur über ihre ID angenommen: Was hier nicht vorkommt, behandelt die API wie eine
unbekannte ID, damit sich keine Namen aus anderen Abteilungen abfragen lassen.
"""

from django.db.models import Q
from dynamic_preferences.registries import global_preferences_registry
from rest_framework.exceptions import PermissionDenied

from departments.models import Department
from departments.role_assignments import scoped_permission
from equipment.api.permissions import filter_visible
from equipment.models import Asset, EquipmentGroup
from members.models import Member
from members.selectors import current_members
from portal.permissions import StaffAccountRequired

VIEW = "operations.view_operation"
CHANGE = "operations.change_operation"
FINALIZE = "operations.finalize_operation"
VEHICLE_REPORT = "operations.write_vehicle_report"
CREW_SETTING = "service__cross_department_crew"


def may(user, permission, department_id):
    if not user.is_active:
        return False
    if department_id is None:  # für die ganze Organisation
        return user.is_superuser or (user.has_perm(permission) and user.has_perm(ORG_SCOPE))
    return user.is_superuser or scoped_permission(user, permission, department_id)


ORG_SCOPE = "departments.can_access_all_departments"


def allowed_departments(user, permission):
    return [
        pk for pk in Department.objects.filter(is_active=True).values_list("pk", flat=True) if may(user, permission, pk)
    ]


class OperationAccess(StaffAccountRequired):
    """Portalkonten bleiben draußen, ebenso alle ohne Einsatzrecht in mindestens einer Abteilung.

    Das genaue Recht prüft jede Aktion an der Abteilung des Einsatzes.
    """

    message = "Keine Berechtigung für Einsätze."

    def has_permission(self, request, view):
        if not request.user.is_authenticated or not super().has_permission(request, view):
            return False
        return request.user.is_superuser or bool(allowed_departments(request.user, VIEW))


def may_write_vehicle_report(user, operation):
    return may(user, VEHICLE_REPORT, operation.department_id) or may(user, CHANGE, operation.department_id)


def require(user, permission, department_id, message="Keine Berechtigung für diesen Einsatz."):
    if not may(user, permission, department_id):
        raise PermissionDenied(message)


def cross_department_crew():
    return bool(global_preferences_registry.manager()[CREW_SETTING])


def crew_candidates(operation, *, all_departments=False):
    """Mitglieder, die an diesem Einsatz stehen dürfen.

    Immer die aktuellen Mitglieder der eigenen Abteilung. Mit der Einstellung „Besatzung aus allen Einsatzabteilungen“
    kommen die der anderen Einsatzabteilungen dazu, nie die aus Jugend- oder Kinderabteilungen.
    """
    scope = Q(departments=operation.department_id)
    if all_departments and cross_department_crew():
        scope |= Q(departments__kind=Department.Kind.EINSATZ, departments__is_active=True)
    members = Member.objects.filter(scope)
    already = Member.objects.filter(operations__operation=operation)  # Eingetragene bleiben gültig
    return (current_members(members) | already).distinct().order_by("lastname", "name", "pk")


def visible_department_names(operation, members):
    """``{Mitglied: Abteilung}``; andere Abteilungen als Einsatzabteilungen werden nie genannt."""
    rows = Member.departments.through.objects.filter(member__in=members).filter(
        Q(department_id=operation.department_id) | Q(department__kind=Department.Kind.EINSATZ)
    )
    names = {}
    for member_id, department_id, name in rows.values_list("member_id", "department_id", "department__name"):
        if member_id not in names or department_id == operation.department_id:
            names[member_id] = name
    return names


def usable_assets(user, operation):
    """Geräte der eigenen Abteilung, zentrale Stücke und was die Person ohnehin sehen darf."""
    own = Q(department_id=operation.department_id) | Q(department__isnull=True)
    attached = Q(operations__operation=operation) | Q(
        operation_uses__operation=operation
    )  # Eingetragenes bleibt gültig
    visible = filter_visible(Asset.objects.all(), user).values("pk")
    return Asset.objects.filter(own | attached | Q(pk__in=visible)).distinct()


def vehicle_load(operation_vehicle):
    return (
        Asset.objects.filter(vehicle_id=operation_vehicle.vehicle_id)
        .exclude(status=Asset.Status.RETIRED)
        .select_related("group")
        .order_by("compartment", "name", "number")
    )


def is_respiratory(asset):
    return asset.group.code == "GAS" and asset.group.kind != EquipmentGroup.Kind.VEHICLE
