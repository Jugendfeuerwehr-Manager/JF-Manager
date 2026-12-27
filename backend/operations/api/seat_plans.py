"""Sitzpläne pflegen und Fahrzeugen zuordnen.

Lesen darf, wer Einsätze der Abteilung sieht. Anlegen und Ändern verlangt ``operations.add/change_seatplan`` in der
Abteilung; Pläne der Organisation und zentrale Fahrzeuge zusätzlich den organisationsweiten Zugriff.
"""

from django.db.models import Q
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.generics import get_object_or_404
from rest_framework.response import Response

from departments.models import Department
from equipment.models import Asset, EquipmentGroup
from operations import access
from operations.api.serializers import SeatPlanAssignSerializer, SeatPlanSerializer
from operations.api.templates import ScopedByDepartmentMixin
from operations.models import SeatPlan, SeatPlanAssignment
from operations.seats import PRESETS, seats_for


class SeatPlanViewSet(ScopedByDepartmentMixin, viewsets.ModelViewSet):
    queryset = SeatPlan.objects.prefetch_related("assignments")
    serializer_class = SeatPlanSerializer
    model_name = "seatplan"

    def perform_destroy(self, instance):
        """Ein Sitzplan ist eine Einstellung: Einsätze behalten die Bezeichnung ihrer Plätze selbst."""
        self._require("change", instance.department_id)
        instance.delete()

    def _vehicles(self):
        """Fahrzeuge, an denen die Person den Sitzplan festlegen darf."""
        departments = access.allowed_departments(self.request.user, "operations.change_seatplan")
        scope = Q(department_id__in=departments)
        if self._may("change", None):
            scope |= Q(department__isnull=True)
        return (
            Asset.objects.filter(scope, group__kind=EquipmentGroup.Kind.VEHICLE)
            .exclude(status=Asset.Status.RETIRED)
            .select_related("seat_plan_assignment__plan")
            .order_by("name", "number", "pk")
        )

    def _vehicle(self, vehicle):
        assignment = getattr(vehicle, "seat_plan_assignment", None)
        return {
            "id": vehicle.pk,
            "name": vehicle.name,
            "number": vehicle.number,
            "department": vehicle.department_id,
            "plan": assignment.plan_id if assignment else None,
            "seat_count": len(seats_for(vehicle)),
        }

    @action(detail=False, methods=["get"])
    def options(self, request):
        """Vorlagen je Fahrzeugtyp, die eigenen Fahrzeuge und wo die Person Pläne pflegen darf."""
        return Response(
            {
                "presets": PRESETS,
                "departments": [
                    {"id": department.pk, "name": department.name}
                    for department in Department.objects.filter(is_active=True)
                    if self._may("change", department.pk)
                ],
                "organization": self._may("change", None),
                "vehicles": [self._vehicle(vehicle) for vehicle in self._vehicles()],
            }
        )

    @action(detail=False, methods=["post"])
    def assign(self, request):
        """Einem Fahrzeug einen Sitzplan geben; ``plan: null`` richtet sich wieder nach der Besatzung."""
        data = SeatPlanAssignSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        vehicle = get_object_or_404(self._vehicles(), pk=data.validated_data["vehicle"])
        plan_id = data.validated_data["plan"]
        if plan_id is None:
            SeatPlanAssignment.objects.filter(vehicle=vehicle).delete()
        else:
            plan = get_object_or_404(self.get_queryset(), pk=plan_id)
            if None not in (plan.department_id, vehicle.department_id) and plan.department_id != vehicle.department_id:
                raise ValidationError({"plan": "Dieser Sitzplan gehört zu einer anderen Abteilung."})
            SeatPlanAssignment.objects.update_or_create(vehicle=vehicle, defaults={"plan": plan})
        return Response(self._vehicle(self._vehicles().get(pk=vehicle.pk)))
