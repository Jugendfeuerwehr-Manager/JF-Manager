"""Group policy API: may a member belong to several groups? (issue #76)

GET  /group-policies/                   organisation row and the departments in the user's scope
PUT  /group-policies/org/               {allow_multiple_groups: bool, version}
PUT  /group-policies/{department_id}/   {allow_multiple_groups: bool | null, version}
"""

from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status, viewsets
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from departments.models import Department
from members.models import GroupPolicy
from members.services.group_policies import EDIT_PERMISSION, MultipleGroupsInUse, StalePolicy, set_policy
from members.services.groups import conflicts_if_single, conflicts_when_single
from portal.invitations import departments_with_permission

VIEW_PERMISSION = "members.view_group"
MEMBER_VIEW_PERMISSION = "members.view_member"
CONFLICT_LIST_LIMIT = 50


class GroupPolicyWriteSerializer(serializers.Serializer):
    allow_multiple_groups = serializers.BooleanField(allow_null=True)
    version = serializers.IntegerField(min_value=0)


def _org_editable(user) -> bool:
    return user.is_superuser or (
        user.has_perm("departments.can_access_all_departments") and user.has_perm(EDIT_PERMISSION)
    )


def _allowed(scope: set[int] | None, department_id: int) -> bool:
    return scope is None or department_id in scope


def _conflict_payload(user, error: MultipleGroupsInUse) -> dict:
    """Names only for members the user may see; everyone else is counted (data of minors)."""
    visible_scope = departments_with_permission(user, MEMBER_VIEW_PERMISSION)
    members = list(error.members.prefetch_related("groups", "departments").order_by("lastname", "name"))
    scope = set(error.department_ids)
    listed = []
    for member in members:
        member_departments = {department.pk for department in member.departments.all()}
        if visible_scope is not None and not member_departments & visible_scope:
            continue
        groups = sorted(group.name for group in member.groups.all() if group.department_id in scope)
        listed.append({"id": member.pk, "full_name": f"{member.name} {member.lastname}".strip(), "groups": groups})
    return {
        "code": "multiple_groups_in_use",
        "detail": "Mitglieder sind noch in mehreren Gruppen. Zuerst bereinigen, dann umstellen.",
        "count": len(members),
        "members": listed[:CONFLICT_LIST_LIMIT],
        "hidden_count": len(members) - len(listed),
    }


@extend_schema(tags=["members"])
class GroupPolicyViewSet(viewsets.ViewSet):
    # Not a model ViewSet: the rows are read and written per department, and the right is
    # checked per row below (members.change_group in that department; organisation-wide for
    # the organisation row). CustomDefaultPermissions cannot express that per-row scope.
    permission_classes = [IsAuthenticated]
    lookup_value_regex = r"org|[0-9]+"

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def list(self, request):
        user = request.user
        visible = departments_with_permission(user, VIEW_PERMISSION)
        if visible is not None and not visible:
            raise PermissionDenied("Keine Berechtigung, Gruppen zu sehen.")
        editable = departments_with_permission(user, EDIT_PERMISSION)
        rows = {row.department_id: row for row in GroupPolicy.objects.all()}
        org = rows.get(None)
        org_value = org.allow_multiple_groups if org else False
        departments = Department.objects.filter(is_active=True).order_by("name")
        if visible is not None:
            departments = departments.filter(pk__in=visible)
        return Response(
            {
                "organization": {
                    "value": org_value,
                    "effective": org_value,
                    "editable": _org_editable(user),
                    "version": org.version if org else 0,
                    "members_in_several_groups": conflicts_when_single(None).count() if org_value else 0,
                },
                "departments": [self._department_row(d, rows.get(d.pk), org_value, editable) for d in departments],
            }
        )

    def _department_row(self, department, row, org_value, editable) -> dict:
        effective = row.allow_multiple_groups if row else org_value
        return {
            "id": department.pk,
            "name": department.name,
            "code": department.code,
            "color": department.color,
            "value": row.allow_multiple_groups if row else None,
            "effective": effective,
            "editable": _allowed(editable, department.pk),
            "version": row.version if row else 0,
            "members_in_several_groups": conflicts_if_single(department.pk).count() if effective else 0,
        }

    @extend_schema(request=GroupPolicyWriteSerializer, responses={204: None})
    def update(self, request, pk=None):
        user = request.user
        department = None if pk == "org" else get_object_or_404(Department, pk=pk)
        if department is None and not _org_editable(user):
            raise PermissionDenied("Nur die Organisationsverwaltung kann den Standard ändern.")
        if department is not None and not _allowed(departments_with_permission(user, EDIT_PERMISSION), department.pk):
            raise PermissionDenied("Keine Berechtigung für diese Abteilung.")
        data = GroupPolicyWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        try:
            set_policy(
                department=department,
                allow_multiple=data.validated_data["allow_multiple_groups"],
                version=data.validated_data["version"],
                user=user,
            )
        except StalePolicy:
            return Response(
                {"code": "stale", "detail": "Die Einstellung wurde inzwischen geändert. Bitte neu laden."},
                status=status.HTTP_409_CONFLICT,
            )
        except MultipleGroupsInUse as error:
            return Response(_conflict_payload(user, error), status=status.HTTP_409_CONFLICT)
        return Response(status=status.HTTP_204_NO_CONTENT)
