"""``/equipment/workshops/`` und ``/equipment/vehicle-log/``; Aufträge stehen in ``work_orders``."""

from datetime import date

from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import mixins, serializers, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from equipment import workshops as service
from equipment.api import permissions as rights
from equipment.api.rooms import may_manage
from equipment.api.work_orders import OrderSerializer, may_work, visible_assets
from equipment.models import Article, Asset, EquipmentGroup, VehicleLogEntry, WorkOrder, Workshop, WorkshopStation


class StationSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(required=False)

    class Meta:
        model = WorkshopStation
        fields = ["id", "name", "sort_order", "auto_due_days", "asset_status", "is_done"]


class WorkshopSerializer(serializers.ModelSerializer):
    groups = serializers.SlugRelatedField(
        slug_field="code", many=True, queryset=EquipmentGroup.objects.all(), required=False
    )
    articles = serializers.PrimaryKeyRelatedField(many=True, queryset=Article.objects.all(), required=False)
    stations = StationSerializer(many=True, required=False)

    class Meta:
        model = Workshop
        fields = ["id", "name", "description", "icon", "sort_order", "groups", "articles", "stations"]

    def validate_stations(self, value):
        if not value:
            raise serializers.ValidationError("Eine Werkstatt braucht mindestens eine Station.")
        names = [s["name"].strip().lower() for s in value]
        if len(set(names)) != len(names):
            raise serializers.ValidationError("Stationsnamen müssen verschieden sein.")
        return value

    @transaction.atomic
    def create(self, validated_data):
        stations = validated_data.pop("stations", None) or [
            {"name": "Annahme"},
            {"name": "In Arbeit", "asset_status": "workshop"},
            {"name": "Erledigt", "is_done": True, "asset_status": "ready"},
        ]
        workshop = super().create(validated_data)
        self._save_stations(workshop, stations)
        return workshop

    @transaction.atomic
    def update(self, instance, validated_data):
        stations = validated_data.pop("stations", None)
        workshop = super().update(instance, validated_data)
        if stations is not None:
            self._save_stations(workshop, stations)
        return workshop

    def _save_stations(self, workshop, stations):
        keep = []
        for position, data in enumerate(stations):
            fields = {k: v for k, v in data.items() if k != "id"}
            fields["sort_order"] = (position + 1) * 10
            station = workshop.stations.filter(pk=data.get("id")).first() if data.get("id") else None
            if station is None:
                station = WorkshopStation.objects.create(workshop=workshop, **fields)
            else:
                for key, value in fields.items():
                    setattr(station, key, value)
                station.save()
            keep.append(station.pk)
        removed = workshop.stations.exclude(pk__in=keep)
        target = workshop.stations.filter(pk__in=keep).order_by("sort_order").first()
        WorkOrder.objects.filter(station__in=removed).update(station=target)  # Aufträge wandern in die erste Station
        removed.delete()


class WorkshopViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated]
    serializer_class = WorkshopSerializer
    pagination_class = None
    queryset = Workshop.objects.prefetch_related("groups", "articles", "stations")

    def check_permissions(self, request):
        super().check_permissions(request)
        if not rights.may_view(request.user):
            raise PermissionDenied("Keine Berechtigung für Geräte & PSA.")
        if self.action in {"create", "update", "partial_update", "destroy"} and not may_manage(request.user):
            raise PermissionDenied("Keine Berechtigung, Werkstätten einzurichten.")

    def list(self, request, *args, **kwargs):
        visible = visible_assets(request.user)
        result = []
        for workshop in self.get_queryset():
            data = WorkshopSerializer(workshop).data
            counts = service.station_counts(workshop, visible)
            for station in data["stations"]:
                station.update(counts.get(station["id"], {"open": 0, "overdue": 0}))
            data["assets"] = visible.filter(service.responsible_q(workshop)).count()
            result.append(data)
        return Response({"workshops": result, "may_manage": may_manage(request.user)})

    def destroy(self, request, *args, **kwargs):
        workshop = self.get_object()
        if workshop.orders.filter(closed_at__isnull=True).exists() and request.query_params.get("force") != "1":
            raise ValidationError(
                {"detail": "Es gibt noch offene Aufträge. Erst abschließen oder ausdrücklich löschen."}
            )
        workshop.delete()
        return Response(status=204)

    @action(detail=True, methods=["get"])
    def board(self, request, pk=None):
        workshop = self.get_object()
        service.sync_due(workshop)
        visible = visible_assets(request.user)
        today = date.today()
        return Response(
            {
                "workshop": WorkshopSerializer(workshop).data,
                "today": today,
                "may_manage": may_manage(request.user),
                "columns": [
                    {
                        "station": StationSerializer(col["station"]).data,
                        "orders": OrderSerializer(col["orders"], many=True).data,
                    }
                    for col in service.board(workshop, visible, today)
                ],
            }
        )

    @action(detail=False, methods=["post"])
    def intake(self, request):
        """Rücklauf: Stücke annehmen - jedes landet in der zuständigen Werkstatt (oder in der genannten)."""
        ids = request.data.get("assets") or []
        if not isinstance(ids, list) or not ids:
            raise ValidationError({"assets": "Stücke fehlen."})
        workshop = get_object_or_404(Workshop, pk=request.data["workshop"]) if request.data.get("workshop") else None
        title = str(request.data.get("title") or "Rücklauf")[:120]
        found = {a.pk: a for a in visible_assets(request.user).filter(pk__in=ids)}
        results = []
        for asset_id in ids:
            asset = found.get(asset_id)
            if asset is None or not may_work(request.user, asset):
                results.append(
                    {"asset": asset_id, "status": "error", "error": "Keine Berechtigung oder nicht gefunden."}
                )
                continue
            order = service.open_order(asset, workshop, source=WorkOrder.Source.RETURN, title=title, user=request.user)
            if order is None:
                results.append({"asset": asset_id, "status": "error", "error": "Keine Werkstatt zuständig."})
            else:
                results.append(
                    {
                        "asset": asset_id,
                        "status": "done",
                        "workshop": order.workshop.name,
                        "station": order.station.name,
                        "order": order.pk,
                    }
                )
        return Response({"results": results, "done": sum(r["status"] == "done" for r in results)})


class VehicleLogSerializer(serializers.ModelSerializer):
    kind_display = serializers.CharField(source="get_kind_display", read_only=True)

    class Meta:
        model = VehicleLogEntry
        fields = [
            "id",
            "vehicle",
            "kind",
            "kind_display",
            "date",
            "time_from",
            "time_to",
            "purpose",
            "category",
            "driver",
            "origin",
            "destination",
            "km_start",
            "km_end",
            "liters",
            "cost",
            "fuel_type",
            "place",
            "receipt",
            "hours_start",
            "hours",
            "responsible",
            "due_date",
            "urgent",
            "state_text",
            "resolved",
            "notes",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["created_at", "updated_at"]

    def validate(self, attrs):
        vehicle = attrs.get("vehicle") or getattr(self.instance, "vehicle", None)
        if vehicle is not None and not vehicle.is_vehicle:
            raise serializers.ValidationError({"vehicle": "Kein Fahrzeug."})
        start, end = attrs.get("km_start"), attrs.get("km_end")
        if start is not None and end is not None and end < start:
            raise serializers.ValidationError({"km_end": "Der Endstand liegt unter dem Anfangsstand."})
        kind = attrs.get("kind") or getattr(self.instance, "kind", None)
        liters = attrs["liters"] if "liters" in attrs else getattr(self.instance, "liters", None)
        if kind == VehicleLogEntry.Kind.FUEL and not liters:
            raise serializers.ValidationError({"liters": "Bitte die getankten Liter angeben."})
        purpose = attrs["purpose"] if "purpose" in attrs else getattr(self.instance, "purpose", "")
        if kind == VehicleLogEntry.Kind.DEFECT and not (purpose or "").strip():
            raise serializers.ValidationError({"purpose": "Bitte den Mangel kurz beschreiben."})
        h_start = attrs["hours_start"] if "hours_start" in attrs else getattr(self.instance, "hours_start", None)
        h_end = attrs["hours"] if "hours" in attrs else getattr(self.instance, "hours", None)
        if h_start is not None and h_end is not None and h_end < h_start:
            raise serializers.ValidationError({"hours": "Der Endstand liegt unter dem Anfangsstand."})
        return attrs


class VehicleLogViewSet(
    mixins.ListModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    """Fahrten, Tanken, Betriebsstunden und Mängel; eintragen darf, wer das Fahrzeug sieht (Fahrer/innen).
    Ändern: eigene Einträge oder mit Änderungsrecht am Fahrzeug; löschen nur mit Änderungsrecht."""

    permission_classes = [IsAuthenticated]
    serializer_class = VehicleLogSerializer
    pagination_class = None

    def get_queryset(self):
        qs = VehicleLogEntry.objects.filter(vehicle__in=rights.filter_visible(Asset.objects.all(), self.request.user))
        if self.request.query_params.get("vehicle"):
            qs = qs.filter(vehicle_id=self.request.query_params["vehicle"])
        return qs[:200] if self.action == "list" else qs

    def perform_create(self, serializer):
        vehicle = serializer.validated_data["vehicle"]
        if not rights.filter_visible(Asset.objects.filter(pk=vehicle.pk), self.request.user).exists():
            raise PermissionDenied("Keine Berechtigung für dieses Fahrzeug.")
        serializer.save(created_by=self.request.user)

    def perform_update(self, serializer):
        entry = serializer.instance
        if entry.created_by_id != self.request.user.pk and not rights.may_change(self.request.user, entry.vehicle):
            raise PermissionDenied("Nur eigene Einträge oder mit Änderungsrecht am Fahrzeug.")
        vehicle = serializer.validated_data.get("vehicle")
        if vehicle is not None and vehicle.pk != entry.vehicle_id:
            raise PermissionDenied("Das Fahrzeug eines Eintrags lässt sich nicht ändern.")
        serializer.save()

    def perform_destroy(self, instance):
        if not rights.may_change(self.request.user, instance.vehicle):
            raise PermissionDenied("Keine Berechtigung.")
        instance.delete()
