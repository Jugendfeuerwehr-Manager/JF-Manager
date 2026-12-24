"""Fields on the member cards of the phone list (issue #70).

GET  /member-card-fields/                   organisation row and the departments whose members the user sees
PUT  /member-card-fields/org/               {fields: [key, key], version}
PUT  /member-card-fields/{department_id}/   {fields: [key, key] | null, version}
"""

from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status, viewsets
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from departments.models import Department
from members.models import MemberCardFields
from members.services.card_fields import DEFAULT_FIELDS, EDIT_PERMISSION, StaleCardFields, set_card_fields
from portal.invitations import departments_with_permission
from portal.permissions import StaffAccountRequired

VIEW_PERMISSION = "members.view_member"


class MemberCardFieldsWriteSerializer(serializers.Serializer):
    fields = serializers.ListField(child=serializers.CharField(max_length=60), max_length=10, allow_null=True)
    version = serializers.IntegerField(min_value=0)


def _covers(scope, department_id):
    """``scope`` None means every department and the organisation."""
    return scope is None or (department_id is not None and department_id in scope)


@extend_schema(tags=["members"])
class MemberCardFieldsViewSet(viewsets.ViewSet):
    # Rows are read and written per department, and the right is checked per row below;
    # the model permissions of the default classes cannot express that.
    permission_classes = [IsAuthenticated, StaffAccountRequired]
    lookup_value_regex = r"org|[0-9]+"

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def list(self, request):
        visible = departments_with_permission(request.user, VIEW_PERMISSION)
        if visible is not None and not visible:
            raise PermissionDenied("Keine Berechtigung, Mitglieder zu sehen.")
        editable = departments_with_permission(request.user, EDIT_PERMISSION)
        rows = {row.department_id: row for row in MemberCardFields.objects.all()}
        org = rows.get(None)
        org_fields = org.fields if org else list(DEFAULT_FIELDS)
        departments = Department.objects.filter(is_active=True).order_by("name")
        if visible is not None:
            departments = departments.filter(pk__in=visible)

        def payload(row, department_id):
            return {
                "value": row.fields if row else None,
                "effective": row.fields if row else org_fields,
                "editable": _covers(editable, department_id),
                "version": row.version if row else 0,
            }

        return Response(
            {
                "organization": payload(org, None),
                "departments": [
                    {"id": department.pk, "name": department.name, **payload(rows.get(department.pk), department.pk)}
                    for department in departments
                ],
            }
        )

    @extend_schema(request=MemberCardFieldsWriteSerializer, responses={204: None})
    def update(self, request, pk=None):
        department = None if pk == "org" else get_object_or_404(Department, pk=pk)
        editable = departments_with_permission(request.user, EDIT_PERMISSION)
        if not _covers(editable, department.pk if department else None):
            raise PermissionDenied("Keine Berechtigung, die Handykarten dieser Ebene festzulegen.")
        data = MemberCardFieldsWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        try:
            set_card_fields(department=department, user=request.user, **data.validated_data)
        except StaleCardFields:
            return Response(
                {"code": "stale", "detail": "Die Einstellung wurde inzwischen geändert. Bitte neu laden."},
                status=status.HTTP_409_CONFLICT,
            )
        return Response(status=status.HTTP_204_NO_CONTENT)
