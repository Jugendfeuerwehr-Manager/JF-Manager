"""Attendance viewsets for managing attendance records."""

from django.core.cache import cache
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from departments.mixins import DepartmentScopeViewSetMixin
from jf_manager_backend.permissions import DepartmentRoleModelPermissions
from servicebook.models import Attendance, Service
from servicebook.selectors import get_attandance_list
from training.visibility import visible_services

from ..attendance_permissions import filter_by_permission, has_department_permission
from ..serializers import (
    AttendanceBulkUpdateSerializer,
    AttendanceCreateSerializer,
    AttendanceSerializer,
)


class AttendanceRolePermissions(DepartmentRoleModelPermissions):
    """Check an attendance record against the department of its service."""

    def _required_permissions(self, request, view):
        if getattr(view, "action", None) == "bulk_update":
            # Same right as the attendance board: record, change and clear.
            return ["servicebook.change_attendance"]
        return super()._required_permissions(request, view)

    def has_object_permission(self, request, view, obj):
        user = request.user
        if user.is_superuser:
            return True
        required = self._required_permissions(request, view)
        if required is None:
            return False
        department_id = obj.service.department_id if obj.service_id else None
        if department_id is None:
            return view._user_is_org_wide(user) and all(user.has_perm(name) for name in required)
        if not view._user_is_org_wide(user) and department_id not in view._user_department_ids(user):
            return False
        return all(has_department_permission(user, name, department_id) for name in required)


class AttendanceViewSet(DepartmentScopeViewSetMixin, viewsets.ModelViewSet):
    """
    ViewSet for managing attendance records.

    Provides:
    - Standard CRUD operations
    - Filtering by person, service, state
    - Search by person name
    - Bulk update endpoint for efficient attendance marking
    """

    department_field = "service__department"

    permission_classes = [IsAuthenticated, AttendanceRolePermissions]
    queryset = Attendance.objects.all()  # Base queryset for router registration
    serializer_class = AttendanceSerializer  # Default serializer
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["person", "service", "state"]
    search_fields = ["person__name", "person__lastname"]
    ordering_fields = ["state", "id", "service__start"]
    ordering = ["-service__start"]

    def get_queryset(self):
        """Get attendance list with optimized queries."""
        self.queryset = get_attandance_list().select_related("person", "service")
        return visible_services(self.request.user, super().get_queryset(), "service__")

    def get_serializer(self, *args, **kwargs):
        serializer = super().get_serializer(*args, **kwargs)
        if "data" not in kwargs:
            return serializer
        user = self.request.user
        services = visible_services(user, Service.objects.all())
        requested = self._resolve_requested_department(user)
        if not self._user_is_org_wide(user):
            services = services.filter(department_id__in=self._user_department_ids(user))
        if requested is not None:
            services = services.filter(department_id=requested)
        # Target services: only where the caller may write attendance.
        needed = "servicebook.add_attendance" if self.action == "create" else "servicebook.change_attendance"
        services = filter_by_permission(services, user, needed)
        if "service" in serializer.fields:
            serializer.fields["service"].queryset = services
        return serializer

    def get_serializer_class(self):
        """Return appropriate serializer based on action."""
        if self.action == "create":
            return AttendanceCreateSerializer
        elif self.action == "bulk_update":
            return AttendanceBulkUpdateSerializer
        return AttendanceSerializer

    @action(detail=False, methods=["post"])
    def bulk_update(self, request):
        """
        Bulk update or create attendance records for a service.

        Expected payload:
        {
            "service": <service_id>,
            "attendances": [
                {"person_id": 1, "state": "A"},
                {"person_id": 2, "state": "E"},
                {"person_id": 3, "state": "F"}
            ]
        }

        Returns:
        {
            "created": <count>,
            "updated": <count>,
            "total": <count>
        }
        """
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = serializer.save()

        # Clear attendance cache
        cache.delete("attendance_over_time_data")

        return Response(result, status=status.HTTP_200_OK)

    @action(detail=False, methods=["get"])
    def by_member(self, request):
        """
        Get attendance records for a specific member.

        Query params:
        - member_id: ID of the member
        - limit: Number of records to return (default: 50)
        """
        member_id = request.query_params.get("member_id")
        if not member_id:
            return Response({"error": "Das Mitglied fehlt."}, status=status.HTTP_400_BAD_REQUEST)

        try:
            limit = int(request.query_params.get("limit", 50))
        except (TypeError, ValueError):
            return Response({"error": "Die Anzahl muss eine ganze Zahl sein."}, status=status.HTTP_400_BAD_REQUEST)

        if limit < 1:
            return Response({"error": "Die Anzahl muss größer als 0 sein."}, status=status.HTTP_400_BAD_REQUEST)

        member_attendances = self.get_queryset().filter(person_id=member_id).order_by("-service__start")

        attendances = member_attendances[:limit]
        serializer = self.get_serializer(attendances, many=True)

        # Calculate summary statistics
        total = member_attendances.count()
        present = member_attendances.filter(state="A").count()
        excused = member_attendances.filter(state="E").count()
        absent = member_attendances.filter(state="F").count()

        return Response(
            {
                "attendances": serializer.data,
                "summary": {
                    "total": total,
                    "present": present,
                    "excused": excused,
                    "absent": absent,
                },
            }
        )

    def perform_create(self, serializer):
        """Handle attendance creation and clear cache."""
        attendance = serializer.save()
        cache.delete("attendance_over_time_data")
        return attendance

    def perform_update(self, serializer):
        """Handle attendance update and clear cache."""
        attendance = serializer.save()
        cache.delete("attendance_over_time_data")
        return attendance

    def perform_destroy(self, instance):
        """Handle attendance deletion and clear cache."""
        instance.delete()
        cache.delete("attendance_over_time_data")
