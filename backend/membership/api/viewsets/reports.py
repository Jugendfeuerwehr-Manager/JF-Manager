from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.parsers import JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from departments.mixins import DepartmentScopeViewSetMixin
from departments.models import Department
from jf_manager_backend.export_audit import ExportAuditMixin
from jf_manager_backend.mixins import BasePermissionedViewSet
from jf_manager_backend.renderers import PassthroughRenderer
from membership.api.serializers.reports import (
    AnnualReportSerializer,
    ManualSerializer,
    ReportQuerySerializer,
    SlidesSerializer,
    StatisticsProfileSerializer,
)
from membership.models import AnnualReport, StatisticsProfile
from membership.module import AnnualReportModuleMixin
from membership.services import annual_report
from membership.services.annual_report_export import build_workbook
from membership.services.annual_slides import build_slides
from membership.services.annual_slides_graphics import clean_logo
from servicebook.models import Service
from training.visibility import visible_services

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
PPTX = "application/vnd.openxmlformats-officedocument.presentationml.presentation"
ATTENDANCE_PERMISSIONS = ("servicebook.view_attendance", "servicebook.change_attendance")


class AnnualReportViewSet(
    AnnualReportModuleMixin,
    ExportAuditMixin,
    DepartmentScopeViewSetMixin,
    BasePermissionedViewSet,
    mixins.ListModelMixin,
    viewsets.GenericViewSet,
):
    queryset = AnnualReport.objects.all()
    serializer_class = AnnualReportSerializer
    filterset_fields = ["department", "year", "state"]
    audited_export_actions = ("export", "slides")

    def _department(self, request, data, permission):
        """The department named in the request, checked against the caller's rights there."""
        query = ReportQuerySerializer(data=data)
        query.is_valid(raise_exception=True)
        department = get_object_or_404(Department, pk=query.validated_data["department"])
        if not self._has_right_in_department(request.user, permission, department.pk):
            raise PermissionDenied("Keine Berechtigung für diese Abteilung.")
        return department, query.validated_data["year"]

    def _under_27_suggestions(self, user, year):
        """The Einsatzabteilungen know these numbers; only for accounts that may read their members."""
        operational = Department.objects.filter(statistics_profile__org_kind=StatisticsProfile.OrgKind.OPERATIONAL)
        return [
            {"department": department.pk, "name": department.name, **annual_report.under_27(department, year)}
            for department in operational
            if self._has_right_in_department(user, "members.view_member", department.pk)
        ]

    @extend_schema(summary="Report numbers for a department and year (stored if final, else computed)")
    # Reading is checked per requested department (the parameter is not a right on its own).
    @action(detail=False, methods=["get"], permission_classes=[IsAuthenticated])
    def preview(self, request):
        department, year = self._department(request, request.query_params, "membership.view_annualreport")
        report, data = annual_report.report_for(department, year)
        return Response(
            {
                "state": report.state if report else "draft",
                "finalized_at": getattr(report, "finalized_at", None),
                "data": data,
                "under_27_suggestions": self._under_27_suggestions(request.user, year),
            }
        )

    @extend_schema(
        summary="Save the values entered by hand; parts left out keep their values", request=ManualSerializer
    )
    @action(detail=False, methods=["post"], permission_classes=[IsAuthenticated])
    def manual(self, request):
        department, year = self._department(request, request.data, "membership.change_annualreport")
        data = ManualSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        manual = {key: value for key, value in data.validated_data.items() if key not in ("department", "year")}
        annual_report.save_manual(department, year, manual)
        _, numbers = annual_report.report_for(department, year)
        return Response({"state": "draft", "data": numbers})

    @extend_schema(summary="Freeze and seal the report", request=ReportQuerySerializer)
    @action(detail=False, methods=["post"], permission_classes=[IsAuthenticated])
    def finalize(self, request):
        department, year = self._department(request, request.data, "membership.finalize_annualreport")
        report = annual_report.finalize(department, year, by=request.user)
        return Response({"state": report.state, "finalized_at": report.finalized_at, "data": report.data})

    @extend_schema(summary="Excel copy of the report")
    @action(detail=False, methods=["get"], permission_classes=[IsAuthenticated], renderer_classes=[PassthroughRenderer])
    def export(self, request):
        department, year = self._department(request, request.query_params, "membership.view_annualreport")
        self.export_department_ids = [department.pk]
        _, data = annual_report.report_for(department, year)
        response = HttpResponse(build_workbook(data), content_type=XLSX)
        response["Content-Disposition"] = f'attachment; filename="jahresmeldung-{year}-{department.code}.xlsx"'
        return response

    @extend_schema(summary="PowerPoint slides for the talk about the year", request=SlidesSerializer)
    @action(
        detail=False,
        methods=["post"],
        permission_classes=[IsAuthenticated],
        parser_classes=[MultiPartParser, JSONParser],
        renderer_classes=[PassthroughRenderer],
    )
    def slides(self, request):
        """Sums only. Attendance and qualifications join in where the caller may see them anyway.

        POST because of the logo; nothing is stored.
        """
        department, year = self._department(request, request.data, "membership.view_annualreport")
        self.export_department_ids = [department.pk]
        query = SlidesSerializer(data=request.data)
        query.is_valid(raise_exception=True)
        upload = query.validated_data.get("logo")
        logo = clean_logo(upload) if upload else None
        _, data = annual_report.report_for(department, year)

        def allowed(name):
            return self._has_right_in_department(request.user, name, department.pk)

        services = None
        if any(allowed(name) for name in ATTENDANCE_PERMISSIONS):
            services = visible_services(request.user, Service.objects.all())
        content = build_slides(
            department,
            data,
            services=services,
            with_qualifications=allowed("qualifications.view_qualification"),
            logo=logo,
        )
        response = HttpResponse(content, content_type=PPTX)
        response["Content-Disposition"] = f'attachment; filename="jahresbericht-{year}-{department.code}.pptx"'
        return response


class StatisticsProfileViewSet(
    AnnualReportModuleMixin, DepartmentScopeViewSetMixin, BasePermissionedViewSet, viewsets.ModelViewSet
):
    queryset = StatisticsProfile.objects.select_related("department")
    serializer_class = StatisticsProfileSerializer
    filterset_fields = ["department"]
    http_method_names = ["get", "post", "patch", "head", "options"]

    def perform_create(self, serializer):
        self._validate_target_department(serializer)
        serializer.save()

    def perform_update(self, serializer):
        self._validate_target_department(serializer)
        serializer.save()
