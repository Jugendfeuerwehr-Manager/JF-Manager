"""Service viewsets with statistics and filtering."""

from django.core.cache import cache
from django.db.models import Count
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from departments.mixins import DepartmentScopeViewSetMixin
from departments.models import Department
from jf_manager_backend.permissions import DepartmentRoleModelPermissions
from portal.permissions import StaffAccountRequired
from servicebook.models import Attendance, Service
from servicebook.report_services import report_services
from servicebook.services.training_link import create_service_with_training_session
from training.visibility import visible_services

from ..attendance_permissions import attendance_departments, filter_by_permission, has_department_permission
from ..serializers import (
    ServiceCreateSerializer,
    ServiceDetailSerializer,
    ServiceListSerializer,
    ServiceUpdateSerializer,
)


class ServiceViewSet(DepartmentScopeViewSetMixin, viewsets.ModelViewSet):
    """
    ViewSet for managing services with attendance tracking.

    Provides:
    - Standard CRUD operations
    - Filtering by topic, place, date range, operations_manager
    - Search by topic, description, place
    - Statistics endpoints for attendance summaries
    """

    permission_classes = [IsAuthenticated, DepartmentRoleModelPermissions]
    # department=NULL marks a service for the whole organisation (e.g. a general assembly).
    include_central_records = True
    queryset = Service.objects.all()  # Base queryset for router registration
    serializer_class = ServiceDetailSerializer  # Default serializer
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    # Range lookups drive the upcoming/past split and the today card in the list view.
    filterset_fields = {
        "topic": ["exact"],
        "place": ["exact"],
        "operations_manager": ["exact"],
        "start": ["exact", "gte", "lte"],
        "end": ["exact", "gte", "lte"],
    }
    search_fields = ["topic", "description", "events", "place"]
    ordering_fields = ["start", "end", "topic"]
    ordering = ["-start"]

    def get_queryset(self):
        """Get services filtered by department scope."""
        self.queryset = Service.objects.select_related("training_session").prefetch_related("operations_manager")
        queryset = visible_services(self.request.user, super().get_queryset())
        if self.action in ("attendance_board", "registrations", "apply_excused"):
            # These actions enforce attendance rights instead of service rights.
            return queryset
        permission = {
            "create": "servicebook.add_service",
            "update": "servicebook.change_service",
            "partial_update": "servicebook.change_service",
            "destroy": "servicebook.delete_service",
        }.get(self.action, "servicebook.view_service")
        # Organisation-wide services are readable from every department; writing them
        # stays with organisation-wide rights.
        include_central = permission == "servicebook.view_service"
        return filter_by_permission(queryset, self.request.user, permission, include_central=include_central)

    def filter_queryset(self, queryset):
        """``report_year`` lists what the annual report of that year looks at."""
        queryset = super().filter_queryset(queryset)
        year = self.request.query_params.get("report_year") if self.action == "list" else None
        if not year:
            return queryset
        if not (year.isascii() and year.isdigit() and 2000 <= int(year) <= 2100):
            raise ValidationError({"report_year": "Ungültiges Berichtsjahr."})
        return report_services(queryset, int(year))

    def get_serializer_class(self):
        """Return appropriate serializer based on action."""
        if self.action == "list":
            return ServiceListSerializer
        elif self.action == "create":
            return ServiceCreateSerializer
        elif self.action in ["update", "partial_update"]:
            return ServiceUpdateSerializer
        return ServiceDetailSerializer

    def create(self, request, *args, **kwargs):
        """Create service and return detailed response."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        department = serializer.validated_data.get("department")
        if "department" in serializer.validated_data:
            # An explicit null asks for a service of the whole organisation.
            department_id = department.pk if department else None
        else:
            department_id = self._resolve_requested_department(request.user)
            if department_id is None:
                department_id = self._fallback_department(request.user)
        if not self._has_right_in_department(request.user, "servicebook.add_service", department_id):
            raise PermissionDenied("Keine Berechtigung zum Anlegen in dieser Abteilung.")
        if department is None and department_id is not None:
            serializer.validated_data["department"] = Department.objects.get(pk=department_id)
        if serializer.validated_data.pop("create_training_session", False):
            service = create_service_with_training_session(request.user, serializer.validated_data)
            cache.delete("attendance_over_time_data")
        else:
            service = self.perform_create(serializer)

        # Use DetailSerializer for response to include all fields including id
        detail_serializer = ServiceDetailSerializer(service)
        headers = self.get_success_headers(detail_serializer.data)
        return Response(detail_serializer.data, status=status.HTTP_201_CREATED, headers=headers)

    def _fallback_department(self, user):
        """Department for a create without one, or a validation error.

        A missing department must not silently become a service for the whole
        organisation (issue #25); that takes an explicit ``department: null``. Fall
        back only when there is exactly one candidate; org-wide accounts follow the
        same rule.
        """
        if self._user_is_org_wide(user):
            candidates = set(Department.objects.values_list("pk", flat=True)[:2])
            if not candidates:
                return None  # installation without departments
        else:
            candidates = set(self._user_department_ids(user))
        if len(candidates) != 1:
            raise ValidationError({"department": "Bitte eine Abteilung angeben."})
        return candidates.pop()

    @action(detail=False, methods=["get"])
    def attendance_chart(self, request):
        """
        Get attendance data for chart visualization.

        Returns time-series data of attendance across services.
        """
        from servicebook.selectors import get_attendance_over_time_data

        # Hidden services have no participants and would distort the curve of the members.
        chart_data = get_attendance_over_time_data(services=self.get_queryset().filter(restricted=False))
        return Response(chart_data)

    @action(detail=True, methods=["get"])
    def attendance_summary(self, request, pk=None):
        """
        Get detailed attendance summary for a specific service.

        Returns:
        - Counts by state (A, E, F)
        - List of attendees with their status
        """
        service = self.get_object()

        # Get attendance summary
        attendance_counts = Attendance.objects.filter(service=service).values("state").annotate(count=Count("id"))
        counts = {"A": 0, "E": 0, "F": 0}
        for item in attendance_counts:
            counts[item["state"]] = item["count"]

        # Get all attendees with status
        attendances = Attendance.objects.filter(service=service).select_related("person")
        attendees = [
            {
                "id": att.person.id,
                "name": att.person.name,
                "lastname": att.person.lastname,
                "full_name": att.person.get_full_name(),
                "state": att.state,
                "state_display": att.get_state_display(),
                "attendance_id": att.id,
            }
            for att in attendances
        ]

        return Response(
            {
                "summary": {
                    "present": counts["A"],
                    "excused": counts["E"],
                    "absent": counts["F"],
                    "total": sum(counts.values()),
                },
                "attendees": attendees,
            }
        )

    @action(detail=True, methods=["get", "patch"], permission_classes=[IsAuthenticated])
    def attendance_board(self, request, pk=None):
        from rest_framework.exceptions import PermissionDenied

        from ..attendance_board import board_response, update_board

        service = self.get_object()
        scopes = [
            attendance_departments(request.user, service, permission)
            for permission in ("servicebook.view_attendance", "servicebook.change_attendance")
        ]
        departments = None if None in scopes else scopes[0] | scopes[1]
        if departments is not None and not departments:
            raise PermissionDenied("Keine Berechtigung zum Anzeigen der Anwesenheit.")
        if request.method == "PATCH":
            return update_board(request, service)
        return board_response(service, departments)

    @action(
        detail=False,
        methods=["get"],
        permission_classes=[IsAuthenticated, StaffAccountRequired, DepartmentRoleModelPermissions],
    )
    def overview(self, request):
        """Mobile list: today, the next 14 days and past services with incomplete attendance."""
        from ..registrations import overview_payload

        return Response(overview_payload(self.get_queryset()))

    @action(detail=True, methods=["get"], permission_classes=[IsAuthenticated, StaffAccountRequired])
    def registrations(self, request, pk=None):
        from ..registrations import registrations_payload

        service = self.get_object()
        if not (
            has_department_permission(request.user, "servicebook.view_attendance", service.department_id)
            or has_department_permission(request.user, "servicebook.change_attendance", service.department_id)
        ):
            raise PermissionDenied("Keine Berechtigung zum Anzeigen der Anwesenheit.")
        return Response(registrations_payload(service, request.user))

    @action(
        detail=True,
        methods=["post"],
        url_path="registrations/apply-excused",
        permission_classes=[IsAuthenticated, StaffAccountRequired],
    )
    def apply_excused(self, request, pk=None):
        from ..registrations import ApplyExcusedSerializer, apply_excused, apply_excused_staff

        service = self.get_object()
        if not has_department_permission(request.user, "servicebook.change_attendance", service.department_id):
            raise PermissionDenied("Keine Berechtigung zum Bearbeiten der Anwesenheit.")
        data = ApplyExcusedSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        if data.validated_data["kind"] == "staff":
            return Response(apply_excused_staff(service, dry_run=data.validated_data["dry_run"]))
        return Response(
            apply_excused(
                service, dry_run=data.validated_data["dry_run"], member_ids=data.validated_data.get("member_ids")
            )
        )

    def perform_create(self, serializer):
        """Handle service creation and clear cache."""
        service = serializer.save()
        # Clear attendance cache when new service is created
        cache.delete("attendance_over_time_data")
        return service

    def perform_update(self, serializer):
        """Handle service update and clear cache."""
        from rest_framework.exceptions import PermissionDenied

        department = serializer.validated_data.get("department", serializer.instance.department)
        if not self._has_right_in_department(
            self.request.user, "servicebook.change_service", department.pk if department else None
        ):
            raise PermissionDenied("Keine Berechtigung zum Verschieben in diese Abteilung.")
        service = serializer.save()
        # Clear attendance cache when service is updated
        cache.delete("attendance_over_time_data")
        return service

    def perform_destroy(self, instance):
        """Handle service deletion and clear cache."""
        instance.delete()
        # Clear attendance cache when service is deleted
        cache.delete("attendance_over_time_data")
