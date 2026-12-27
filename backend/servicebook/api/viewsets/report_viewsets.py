"""Attendance evaluation for members and team (UX-04.2)."""

from django.db.models import Q
from django.http import HttpResponse
from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from departments.mixins import DepartmentScopeViewSetMixin
from jf_manager_backend.export_audit import ExportAuditMixin
from jf_manager_backend.renderers import PassthroughRenderer
from portal.permissions import StaffAccountRequired
from servicebook.attendance_report import attendance_report, default_period
from servicebook.attendance_report_export import build_workbook
from servicebook.models import Service
from training.visibility import visible_services
from users.step_up import require_step_up

from ..attendance_permissions import permitted_departments

ATTENDANCE_PERMISSIONS = ("servicebook.view_attendance", "servicebook.change_attendance")
EXPORT_PERMISSIONS = ("members.export_member",)
MAX_PERIOD_DAYS = 5 * 366
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


class ReportPeriodSerializer(serializers.Serializer):
    date_from = serializers.DateField(required=False)
    date_to = serializers.DateField(required=False)
    group = serializers.IntegerField(required=False, min_value=1)

    def validate(self, attrs):
        default_from, default_to = default_period()
        attrs.setdefault("date_to", default_to)
        attrs.setdefault("date_from", default_from)
        if attrs["date_from"] > attrs["date_to"]:
            raise serializers.ValidationError({"date_from": "Der Beginn muss vor dem Ende liegen."})
        if (attrs["date_to"] - attrs["date_from"]).days > MAX_PERIOD_DAYS:
            raise serializers.ValidationError({"date_from": "Der Zeitraum darf höchstens fünf Jahre umfassen."})
        return attrs


class AttendanceReportViewSet(ExportAuditMixin, DepartmentScopeViewSetMixin, viewsets.GenericViewSet):
    """Read-only evaluation over services the caller may see attendance for."""

    # The model rights are checked per service department below; the services themselves are not the subject.
    permission_classes = [IsAuthenticated, StaffAccountRequired]
    queryset = Service.objects.all()

    def list(self, request):
        return Response(self._report(request, self._attendance_services(request.user)))

    @action(detail=False, methods=["get"], url_path="export-excel", renderer_classes=[PassthroughRenderer])
    def export_excel(self, request):
        """The same evaluation as a file; needs the export right of the members on top."""
        services = self._permitted(
            self._attendance_services(request.user),
            request.user,
            EXPORT_PERMISSIONS,
            "Keine Berechtigung zum Exportieren der Anwesenheit.",
        )
        # Only after the rights, so that nobody confirms their identity for a refusal.
        require_step_up(request)
        self.export_department_ids = sorted(set(services.values_list("department_id", flat=True)) - {None})
        response = HttpResponse(build_workbook(self._report(request, services)), content_type=XLSX)
        response["Content-Disposition"] = 'attachment; filename="anwesenheit.xlsx"'
        return response

    def _report(self, request, services):
        params = ReportPeriodSerializer(data=request.query_params)
        params.is_valid(raise_exception=True)
        data = params.validated_data
        return attendance_report(services, data["date_from"], data["date_to"], data.get("group"))

    def _attendance_services(self, user):
        return self._permitted(
            visible_services(user, self.get_queryset()),
            user,
            ATTENDANCE_PERMISSIONS,
            "Keine Berechtigung zum Anzeigen der Anwesenheit.",
        )

    @staticmethod
    def _permitted(services, user, permissions, message):
        """Services of departments in which the user holds at least one of the rights."""
        if user.is_superuser or any(user.has_perm(name) for name in permissions):
            return services
        allowed = set()
        for name in permissions:
            allowed.update(permitted_departments(user, name))
        if not allowed:
            raise PermissionDenied(message)
        return services.filter(Q(department_id__in=allowed))
