"""Berichtsvorlagen und Textbausteine.

Lesen darf, wer Einsätze der Abteilung sieht. Pflegen verlangt ``operations.*_reporttemplate`` bzw.
``*_reporttextblock`` in der Abteilung; Vorlagen der Organisation zusätzlich den organisationsweiten Zugriff.
"""

from django.db import transaction
from django.db.models import Q
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from departments.models import Department
from operations import access, report_schema, reports
from operations.api.serializers import ReportTemplateSerializer, ReportTextBlockSerializer
from operations.models import ReportTemplate, ReportTextBlock


class ScopedByDepartmentMixin:
    """Sichtbar sind Einträge der eigenen Abteilungen und der Organisation, änderbar nur mit Recht dort."""

    # Rechte gelten je Abteilung des Eintrags; geprüft in _require und get_queryset
    permission_classes = [access.OperationAccess]
    pagination_class = None
    model_name = ""

    def _may(self, action_name, department_id):
        return access.may(self.request.user, f"operations.{action_name}_{self.model_name}", department_id)

    def _require(self, action_name, department_id):
        access.require(
            self.request.user,
            f"operations.{action_name}_{self.model_name}",
            department_id,
            "Keine Berechtigung für Vorlagen dieser Abteilung.",
        )

    def get_queryset(self):
        departments = set(access.allowed_departments(self.request.user, access.VIEW))
        departments |= set(access.allowed_departments(self.request.user, f"operations.change_{self.model_name}"))
        if not departments:
            return super().get_queryset().none()
        return super().get_queryset().filter(Q(department_id__in=departments) | Q(department__isnull=True))

    def perform_create(self, serializer):
        self._require("add", getattr(serializer.validated_data.get("department"), "pk", None))
        serializer.save()

    def perform_update(self, serializer):
        self._require("change", serializer.instance.department_id)
        serializer.save()

    def perform_destroy(self, instance):
        self._require("delete", instance.department_id)
        instance.delete()


class ReportTemplateViewSet(ScopedByDepartmentMixin, viewsets.ModelViewSet):
    queryset = ReportTemplate.objects.prefetch_related("versions")
    serializer_class = ReportTemplateSerializer
    model_name = "reporttemplate"

    def get_queryset(self):
        qs = super().get_queryset()
        return qs.filter(archived=False) if self.action == "list" else qs

    def perform_destroy(self, instance):
        """Veröffentlichte Vorlagen werden archiviert: Alte Berichte brauchen ihre Fragen weiter."""
        self._require("delete", instance.department_id)
        if instance.versions.exists():
            instance.archived = True
            instance.save(update_fields=["archived", "updated_at"])
            return
        instance.delete()

    @action(detail=True, methods=["post"])
    def publish(self, request, pk=None):
        template = self.get_object()
        self._require("change", template.department_id)
        reports.publish(template, request.user)
        return Response(self.get_serializer(self.get_queryset().get(pk=template.pk)).data)

    @action(detail=False, methods=["get"])
    def options(self, request):
        """Zielfelder am Einsatz und wo die Person Vorlagen pflegen darf."""
        departments = [
            {"id": department.pk, "name": department.name}
            for department in Department.objects.filter(is_active=True)
            if self._may("change", department.pk)
        ]
        return Response(
            {
                "targets": [
                    {"key": key, "label": target.label, "numeric": target.numeric}
                    for key, target in report_schema.TARGETS.items()
                ],
                "departments": departments,
                "organization": self._may("change", None),
                "placeholders": reports.FIXED_PLACEHOLDERS,
            }
        )

    @action(detail=False, methods=["post"], url_path="install-defaults")
    def install_defaults(self, request):
        department_id = request.data.get("department")
        if department_id is not None and not Department.objects.filter(pk=_as_id(department_id)).exists():
            raise ValidationError({"department": "Unbekannte Abteilung."})
        self._require("add", department_id)
        with transaction.atomic():
            created = reports.install_defaults(department_id, request.user)
        return Response({"created": created}, status=201)


def _as_id(value):
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValidationError({"department": "Unbekannte Abteilung."})
    return value


class ReportTextBlockViewSet(ScopedByDepartmentMixin, viewsets.ModelViewSet):
    queryset = ReportTextBlock.objects.all()
    serializer_class = ReportTextBlockSerializer
    model_name = "reporttextblock"
