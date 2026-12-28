"""Einsätze mit Kräften, Fahrzeugen, Geräten, Tagebuch und Berichten.

Rechte je Abteilung: ``operations.view/add/change/delete_operation``, ``operations.write_vehicle_report`` (nur
Fahrzeugberichte), ``operations.finalize_operation`` (Atemschutz bestätigen, abschließen, danach mit Begründung ändern).
Mitglieder buchen sich nicht selbst ein.
"""

import csv

from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from equipment.models import MissingItem
from jf_manager_backend.csv_safety import safe_csv_row
from notifications.operation_producers import remind_vehicle_report
from operations import access, crew, reports, services, statistics
from operations.api.confirmations import ConfirmationActionsMixin
from operations.api.serializers import (
    DiarySerializer,
    EquipmentSerializer,
    OperationListSerializer,
    OperationSerializer,
    PersonSerializer,
    TotalReportInput,
    UnitSerializer,
    VehicleReportInput,
    VehicleSerializer,
    asset_ref,
    member_name,
    report_payload,
)
from operations.models import (
    Operation,
    OperationChange,
    OperationEquipment,
    OperationPerson,
    OperationReport,
    OperationUnit,
    OperationVehicle,
    ReportKind,
)
from qualifications.licences import drivers
from qualifications.respiratory import respiratory_ready


class OperationViewSet(ConfirmationActionsMixin, viewsets.ModelViewSet):
    """``/operations/``: Einsätze; Unterobjekte über ``people``/``vehicles``/``equipment``/``units``/``diary``."""

    # Rechte gelten je Abteilung des Einsatzes und werden in jeder Aktion über operations.access geprüft
    permission_classes = [access.OperationAccess]
    pagination_class = None
    lookup_value_regex = r"\d+"

    def get_serializer_class(self):
        return OperationListSerializer if self.action == "list" else OperationSerializer

    def get_queryset(self):
        departments = access.allowed_departments(self.request.user, access.VIEW)
        qs = Operation.objects.filter(department_id__in=departments)
        if self.action == "list":
            year = self.request.query_params.get("year")
            if year and year.isdigit():
                qs = qs.filter(alarm_at__year=int(year))
            return qs.prefetch_related("people")
        return qs.select_related("leader_member").prefetch_related(
            "vehicles__vehicle",
            "people__member",
            "people__vehicle",
            "people__breathing_apparatus",
            "people__mask",
            "equipment__asset",
            "units",
            "diary",
            "changes",
            "reports",
        )

    # --- Rechte und Sperre -------------------------------------------------------------------------------

    def _editable(self, operation, reason=""):
        """Laufender Einsatz: Recht „ändern“. Abgeschlossen: Recht „abschließen“ und eine Begründung."""
        if not operation.is_locked:
            access.require(self.request.user, access.CHANGE, operation.department_id)
            return
        access.require(self.request.user, access.FINALIZE, operation.department_id)
        self._require_reason(reason)

    def _require_reason(self, reason):
        if not reason.strip():
            raise ValidationError(
                {"reason": "Der Einsatz ist abgeschlossen. Bitte eine Begründung für die Änderung angeben."}
            )

    def _reason(self):
        return str(self.request.data.get("reason") or "")

    def _log_change(self, operation, reason, fields):
        if operation.is_locked:
            OperationChange.objects.create(
                operation=operation, by=self.request.user, reason=reason.strip()[:200], fields=fields
            )

    def _detail(self, operation, status=200):
        fresh = self.get_queryset().get(pk=operation.pk)
        return Response(OperationSerializer(fresh, context=self.get_serializer_context()).data, status=status)

    # --- Einsatz -----------------------------------------------------------------------------------------

    def perform_create(self, serializer):
        access.require(self.request.user, "operations.add_operation", serializer.validated_data["department"].pk)
        serializer.save(
            created_by=self.request.user, alarm_at=serializer.validated_data.get("alarm_at") or timezone.now()
        )

    def update(self, request, *args, **kwargs):
        operation = self.get_object()
        reason = self._reason()
        self._editable(operation, reason)
        data = {k: v for k, v in request.data.items() if k != "reason"}
        serializer = OperationSerializer(operation, data=data, partial=True, context=self.get_serializer_context())
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            serializer.save()
            self._log_change(operation, reason, sorted(data))
        return self._detail(operation)

    def perform_destroy(self, instance):
        access.require(self.request.user, "operations.delete_operation", instance.department_id)
        if instance.is_locked:
            raise ValidationError("Abgeschlossene Einsätze werden nicht gelöscht.")
        documented = instance.reports.filter(status=OperationReport.Status.SUBMITTED).exists()
        if documented or instance.people.filter(confirmed_at__isnull=False).exists():
            raise ValidationError("Zu diesem Einsatz gibt es schon einen Bericht oder Nachweis, er bleibt erhalten.")
        instance.delete()

    # --- Unterobjekte ------------------------------------------------------------------------------------

    def _line(self, request, line_id, model, serializer_class, name):
        operation = self.get_object()
        reason = self._reason()
        self._editable(operation, reason)
        data = {k: v for k, v in request.data.items() if k != "reason"}
        with transaction.atomic():
            if request.method == "DELETE":
                self._remove_line(get_object_or_404(model, operation=operation, pk=line_id))
            else:
                instance = get_object_or_404(model, operation=operation, pk=line_id) if line_id else None
                context = {**self.get_serializer_context(), "operation": operation, "user": request.user}
                serializer = serializer_class(instance, data=data, partial=instance is not None, context=context)
                serializer.is_valid(raise_exception=True)
                self._check_duplicate(operation, model, instance, serializer.validated_data)
                serializer.save(operation=operation)
            self._log_change(operation, reason, [name])
        return self._detail(operation)

    def _remove_line(self, line):
        if getattr(line, "confirmed_at", None):
            raise ValidationError("Bestätigter Atemschutz ist ein Nachweis und wird nicht entfernt.")
        if isinstance(line, OperationVehicle):
            people = line.operation.people.filter(vehicle_id=line.vehicle_id)
            if people.exists():
                raise ValidationError("Auf dem Fahrzeug sind noch Kräfte eingetragen.")
        line.delete()

    def _check_duplicate(self, operation, model, instance, values):
        """Fahrzeug und Gerät stehen je Einsatz einmal; ohne Prüfung käme ein Serverfehler statt einer Meldung."""
        field = {OperationVehicle: "vehicle", OperationEquipment: "asset"}.get(model)
        if field is None or field not in values:
            return
        rows = model.objects.filter(operation=operation, **{field: values[field]})
        if rows.exclude(pk=getattr(instance, "pk", None)).exists():
            raise ValidationError({field: "Schon eingetragen."})

    @action(detail=True, methods=["post"], url_path="people")
    def add_person(self, request, pk=None):
        return self._line(request, None, OperationPerson, PersonSerializer, "Einsatzkräfte")

    @action(detail=True, methods=["patch", "delete"], url_path=r"people/(?P<line_id>\d+)")
    def person(self, request, pk=None, line_id=None):
        return self._line(request, int(line_id), OperationPerson, PersonSerializer, "Einsatzkräfte")

    @action(detail=True, methods=["post"], url_path="vehicles")
    def add_vehicle(self, request, pk=None):
        return self._line(request, None, OperationVehicle, VehicleSerializer, "Fahrzeuge")

    @action(detail=True, methods=["patch", "delete"], url_path=r"vehicles/(?P<line_id>\d+)")
    def vehicle(self, request, pk=None, line_id=None):
        return self._line(request, int(line_id), OperationVehicle, VehicleSerializer, "Fahrzeuge")

    @action(detail=True, methods=["post"], url_path="equipment")
    def add_equipment(self, request, pk=None):
        return self._line(request, None, OperationEquipment, EquipmentSerializer, "Geräte")

    @action(detail=True, methods=["patch", "delete"], url_path=r"equipment/(?P<line_id>\d+)")
    def equipment_line(self, request, pk=None, line_id=None):
        return self._line(request, int(line_id), OperationEquipment, EquipmentSerializer, "Geräte")

    @action(detail=True, methods=["post"], url_path="units")
    def add_unit(self, request, pk=None):
        return self._line(request, None, OperationUnit, UnitSerializer, "Fremde Einheiten")

    @action(detail=True, methods=["patch", "delete"], url_path=r"units/(?P<line_id>\d+)")
    def unit(self, request, pk=None, line_id=None):
        return self._line(request, int(line_id), OperationUnit, UnitSerializer, "Fremde Einheiten")

    @action(detail=True, methods=["post"])
    def diary(self, request, pk=None):
        operation = self.get_object()
        reason = self._reason()
        self._editable(operation, reason)
        serializer = DiarySerializer(data={**request.data, "at": request.data.get("at") or timezone.now()})
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            serializer.save(operation=operation, created_by=request.user)
            self._log_change(operation, reason, ["Einsatztagebuch"])
        return self._detail(operation)

    # --- Kräfte und Geräte zur Auswahl -------------------------------------------------------------------

    def _require_crew_right(self, operation):
        if not access.may_write_vehicle_report(self.request.user, operation):
            raise PermissionDenied("Keine Berechtigung für diesen Einsatz.")

    @action(detail=True, methods=["get"], url_path="crew-candidates")
    def crew_candidates(self, request, pk=None):
        """Wer an diesem Einsatz stehen darf: nur ID, Name, Abteilung und das Fahrzeug in diesem Einsatz.

        Mit ``vehicle`` (Fahrzeug im Einsatz) zusätzlich, ob die Person es fahren darf und ob alles für Atemschutz
        vorliegt. Was fehlt, erfährt die Fahrzeugführung nicht; ``null`` heißt, dass die Angaben nicht gepflegt sind.
        """
        operation = self.get_object()
        self._require_crew_right(operation)
        everyone = request.query_params.get("all") == "1"
        members = access.crew_candidates(operation, all_departments=everyone)
        names = access.visible_department_names(operation, members)
        seated = operation.people.filter(vehicle__isnull=False, ended_at__isnull=True)
        vehicles = dict(seated.values_list("member_id", "vehicle__name"))  # für „sitzt schon auf …“
        members = list(members.only("pk", "name", "lastname", "fit_for_respiratory"))
        line_id = request.query_params.get("vehicle", "")
        line = self._vehicle_line(operation, line_id) if line_id.isdigit() else None
        day = timezone.localtime(operation.alarm_at).date()
        may_drive = drivers(members, line.vehicle, day) if line else None
        breathing = respiratory_ready(members, day) if line else {}
        return Response(
            {
                "other_departments": access.cross_department_crew(),
                "licence": (line.vehicle.details or {}).get("licence", "") if line else "",
                "results": [
                    {
                        "id": m.pk,
                        "name": member_name(m),
                        "department": names.get(m.pk, ""),
                        "on_vehicle": vehicles.get(m.pk, ""),
                        "may_drive": None if may_drive is None else m.pk in may_drive,
                        "respiratory_ready": breathing.get(m.pk),
                    }
                    for m in members
                ],
            }
        )

    @action(detail=True, methods=["get"], url_path="vehicle-options")
    def vehicle_options(self, request, pk=None):
        operation = self.get_object()
        access.require(request.user, access.CHANGE, operation.department_id)
        used = operation.vehicles.values("vehicle_id")
        vehicles = access.usable_assets(request.user, operation).filter(group__kind="vehicle").exclude(pk__in=used)
        return Response([asset_ref(v) for v in vehicles.exclude(status="retired").order_by("name", "number")])

    # --- Fahrzeugbericht ---------------------------------------------------------------------------------

    def _vehicle_line(self, operation, line_id):
        return get_object_or_404(operation.vehicles.select_related("vehicle__group"), pk=line_id)

    def _require_report_right(self, operation, report, reason):
        """Fahrzeugberichte schreibt auch, wer nur ``write_vehicle_report`` hat. Nach dem Abschluss lässt sich ein
        fehlender Bericht mit Begründung nachreichen; einen abgesendeten ändert dann nur die Einsatzleitung."""
        self._require_crew_right(operation)
        if not operation.is_locked:
            return
        self._require_reason(reason)
        if report.status == OperationReport.Status.SUBMITTED:
            access.require(self.request.user, access.FINALIZE, operation.department_id)

    def _vehicle_payload(self, operation, line, report):
        people = operation.people.filter(vehicle_id=line.vehicle_id).select_related(
            "member", "breathing_apparatus", "mask", "vehicle"
        )
        load = list(access.vehicle_load(line))
        used = operation.equipment.filter(vehicle=line).select_related("asset")
        missing = MissingItem.objects.filter(vehicle=line.vehicle_id, resolved_at__isnull=True).values("asset_id")
        candidates = access.usable_assets(self.request.user, operation).filter(group__code="GAS")
        return {
            **report_payload(report),
            "operation": {
                "id": operation.pk,
                "keyword": operation.keyword or operation.kind,
                "alarm_at": operation.alarm_at,
                "place": ", ".join(filter(None, [operation.street, operation.city])),
                "locked": operation.is_locked,
            },
            "line": VehicleSerializer(line).data,
            "seats": crew.seats_on(line),
            "people": PersonSerializer(people, many=True).data,
            "load": [
                {**asset_ref(a), "compartment": a.compartment, "respiratory": access.is_respiratory(a)}
                for a in load
                if not a.is_vehicle
            ],
            "respiratory_assets": [
                asset_ref(a) for a in candidates.exclude(status="retired").order_by("name", "number")
            ],
            "equipment": [row.asset_id for row in used],
            "extra_equipment": [asset_ref(row.asset) for row in used if row.asset.vehicle_id != line.vehicle_id],
            "missing": [row["asset_id"] for row in missing],
        }

    @action(detail=True, methods=["get", "put"], url_path=r"vehicles/(?P<line_id>\d+)/report")
    def vehicle_report(self, request, pk=None, line_id=None):
        operation = self.get_object()
        self._require_crew_right(operation)
        line = self._vehicle_line(operation, line_id)
        if request.method == "GET":
            report = reports.current_report(operation, ReportKind.VEHICLE, request.user, vehicle=line)
            return Response(self._vehicle_payload(operation, line, report))
        reason = self._reason()
        report = reports.current_report(operation, ReportKind.VEHICLE, request.user, vehicle=line)
        self._require_report_right(operation, report, reason)
        report = reports.ensure_report(operation, ReportKind.VEHICLE, request.user, vehicle=line)
        data = VehicleReportInput(data=request.data)
        data.is_valid(raise_exception=True)
        with transaction.atomic():
            members = access.crew_candidates(operation, all_departments=True)
            report = reports.save_vehicle_report(
                report,
                data.validated_data,
                request.user,
                members=set(members.values_list("pk", flat=True)),
                usable=access.usable_assets(request.user, operation),
            )
            self._log_change(operation, reason, [f"Fahrzeugbericht {line.vehicle.name}"])
        line.refresh_from_db()
        return Response(self._vehicle_payload(operation, line, report))

    @action(detail=True, methods=["post"], url_path=r"vehicles/(?P<line_id>\d+)/report/submit")
    def submit_vehicle_report(self, request, pk=None, line_id=None):
        operation = self.get_object()
        self._require_crew_right(operation)
        line = self._vehicle_line(operation, line_id)
        report = reports.ensure_report(operation, ReportKind.VEHICLE, request.user, vehicle=line)
        reason = self._reason()
        self._require_report_right(operation, report, reason)
        with transaction.atomic():
            report = reports.submit_vehicle_report(report, request.user)
            if operation.is_locked:  # nachgereicht: die Geräte müssen trotzdem auf die Prüfliste
                services.request_checks(operation)
            self._log_change(operation, reason, [f"Fahrzeugbericht {line.vehicle.name}"])
        return Response({"status": report.status, "revision": report.revision, "submitted_at": report.submitted_at})

    @action(detail=True, methods=["post"], url_path=r"vehicles/(?P<line_id>\d+)/remind")
    def remind(self, request, pk=None, line_id=None):
        operation = self.get_object()
        access.require(request.user, access.CHANGE, operation.department_id)
        line = self._vehicle_line(operation, line_id)
        report = reports.ensure_report(operation, ReportKind.VEHICLE, request.user, vehicle=line)
        if report.status == OperationReport.Status.SUBMITTED:
            raise ValidationError("Der Fahrzeugbericht liegt schon vor.")
        if not reports.may_remind(report):
            raise ValidationError("Die Erinnerung ging gerade erst raus. Bitte eine Stunde warten.")
        people = remind_vehicle_report(operation, line, report)
        if not people:
            raise ValidationError("Für dieses Fahrzeug gibt es kein Konto, das erinnert werden kann.")
        report.reminded_at = timezone.now()
        report.save(update_fields=["reminded_at"])
        return Response({"reminded": people})

    # --- Gesamtbericht -----------------------------------------------------------------------------------

    def _total_payload(self, operation, report):
        kinds = [template.name for template in reports.templates_for(operation.department_id, ReportKind.TOTAL)]
        return {
            **report_payload(report),
            "text": operation.report,
            "current_kind": operation.kind,
            "kinds": kinds,
            "text_blocks": reports.text_blocks(operation, report),
            "suggestion": reports.suggest_text(operation, report),
        }

    @action(detail=True, methods=["get", "put"], url_path="report")
    def total_report(self, request, pk=None):
        operation = self.get_object()
        if request.method == "GET":
            report = reports.current_report(operation, ReportKind.TOTAL, request.user)
        else:
            reason = self._reason()
            self._editable(operation, reason)
            report = reports.ensure_report(operation, ReportKind.TOTAL, request.user)
            data = TotalReportInput(data=request.data)
            data.is_valid(raise_exception=True)
            with transaction.atomic():
                report = reports.save_total_report(report, data.validated_data, request.user)
                self._log_change(operation, reason, ["Gesamtbericht"])
            operation = self.get_object()
        return Response(self._total_payload(operation, report))

    # --- Atemschutz und Abschluss ------------------------------------------------------------------------

    @action(detail=True, methods=["post"])
    def confirm(self, request, pk=None):
        """Atemschutz einzeln bestätigen: ``people`` nennt die geprüften Abschnitte."""
        operation = self.get_object()
        access.require(request.user, access.FINALIZE, operation.department_id)
        ids = request.data.get("people")
        if not isinstance(ids, list) or not ids or any(isinstance(i, bool) or not isinstance(i, int) for i in ids):
            raise ValidationError({"people": "Bitte die geprüften Einträge nennen."})
        services.confirm_respiratory(operation, request.user, ids)
        return self._detail(operation)

    @action(detail=True, methods=["post"])
    def finalize(self, request, pk=None):
        operation = self.get_object()
        access.require(request.user, access.FINALIZE, operation.department_id)
        if operation.is_locked:
            raise ValidationError("Der Einsatz ist schon abgeschlossen.")
        waiting = services.open_respiratory(operation).count()
        if waiting:
            raise ValidationError({"detail": f"{waiting} Atemschutz-Einträge sind noch nicht bestätigt."})
        checks = services.finalize(operation, request.user)
        response = self._detail(operation)
        response.data["checks_requested"] = checks
        return response

    # --- Auswertung --------------------------------------------------------------------------------------

    @action(detail=False, methods=["get"])
    def statistics(self, request):
        """Einsätze eines Jahres in den Abteilungen, deren Einsätze die Person sehen darf; ohne Namen."""
        raw = request.query_params.get("year", "")
        year = int(raw) if raw.isdigit() and 1900 <= int(raw) <= 2999 else timezone.localdate().year
        operations = self.get_queryset()
        department = request.query_params.get("department", "")
        if department.isdigit():
            operations = operations.filter(department_id=int(department))
        return Response(statistics.year_statistics(Operation.objects.filter(pk__in=operations.values("pk")), year))

    @action(detail=True, methods=["get"], url_path="cost-export")
    def cost_export(self, request, pk=None):
        """Aufstellung für den Kostenersatz als CSV: Zeiten und Mengen, keine Namen, keine Preise."""
        operation = self.get_object()
        access.require(request.user, access.FINALIZE, operation.department_id)
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = f'attachment; filename="einsatz-{operation.pk}-kostenersatz.csv"'
        response["Cache-Control"] = "no-store"
        response.write("\ufeff")  # Excel erkennt sonst die Umlaute nicht
        writer = csv.writer(response, delimiter=";")
        for row in statistics.cost_rows(operation):
            writer.writerow(safe_csv_row(row))
        return response
