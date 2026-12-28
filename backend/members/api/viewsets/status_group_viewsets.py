"""
StatusViewSet and GroupViewSet — lookup tables for member categorisation.
"""

from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from departments.mixins import DepartmentScopeViewSetMixin
from jf_manager_backend.permissions import DepartmentRoleModelPermissions
from members.api_serializers import GroupSerializer, StatusSerializer
from members.models import Group, Status


class StatusPermissions(DepartmentRoleModelPermissions):
    """Reading stages also works with the member right.

    Every member already shows its stage; without the list, the status filter of the member
    table stayed empty for roles that see members but do not manage stages (issue #70).
    """

    def _required_permissions(self, request, view):
        required = super()._required_permissions(request, view)
        if request.method not in ("GET", "HEAD") or required is None:
            return required
        granted = self._department_role_permissions(request)
        if all(request.user.has_perm(name) or name in granted for name in required):
            return required
        return ["members.view_member"]


@extend_schema_view(
    list=extend_schema(summary="List all statuses"),
    retrieve=extend_schema(summary="Get status details"),
    create=extend_schema(summary="Create new status"),
    update=extend_schema(summary="Update status"),
    partial_update=extend_schema(summary="Partially update status"),
    destroy=extend_schema(summary="Delete status"),
)
class StatusViewSet(DepartmentScopeViewSetMixin, viewsets.ModelViewSet):
    queryset = Status.objects.all()
    serializer_class = StatusSerializer
    permission_classes = [IsAuthenticated, StatusPermissions]
    ordering = ["sort_order", "name"]
    # Central stages (department=NULL) are visible everywhere; writing stays with the owner.
    include_central_records = True

    def perform_create(self, serializer):
        self._validate_target_department(serializer)
        super().perform_create(serializer)

    def perform_update(self, serializer):
        self._validate_target_department(serializer)
        super().perform_update(serializer)


@extend_schema_view(
    list=extend_schema(summary="List all groups"),
    retrieve=extend_schema(summary="Get group details"),
    create=extend_schema(summary="Create new group"),
    update=extend_schema(summary="Update group"),
    partial_update=extend_schema(summary="Partially update group"),
    destroy=extend_schema(summary="Delete group"),
)
class GroupViewSet(DepartmentScopeViewSetMixin, viewsets.ModelViewSet):
    queryset = Group.objects.all()
    serializer_class = GroupSerializer
    permission_classes = [IsAuthenticated, DepartmentRoleModelPermissions]
    ordering = ["name"]

    def perform_create(self, serializer):
        self._validate_target_department(serializer)
        super().perform_create(serializer)

    def perform_update(self, serializer):
        self._validate_target_department(serializer)
        super().perform_update(serializer)
