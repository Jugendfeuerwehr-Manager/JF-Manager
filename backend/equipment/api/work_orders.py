"""``/equipment/work-orders/`` und ``/equipment/fills/``: Aufträge, Arbeitspakete, Ersatz, Rückruf, Füllprotokoll."""

from datetime import timedelta

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import mixins, serializers, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from equipment import workshops as service
from equipment.api import permissions as rights
from equipment.models import Asset, CylinderFill, WorkOrder, Workshop, WorkshopStation

ORDER_RELATIONS = (
    "station",
    "asset__group",
    "asset__article",
    "asset__member",
    "asset__vehicle",
    "replacement",
    "origin_vehicle",
)


def visible_assets(user):
    return rights.filter_visible(Asset.objects.exclude(status=Asset.Status.RETIRED), user)


def may_work(user, asset):
    return rights.may_change(user, asset) or rights.may_inspect(user, asset)


def _short(asset):
    return {"id": asset.pk, "name": asset.name, "number": asset.number} if asset else None


def _pk(value, field):
    if not str(value or "").isdigit():
        raise ValidationError({field: "Bitte eine gültige Auswahl angeben."})
    return int(value)


class OrderSerializer(serializers.ModelSerializer):
    asset = serializers.SerializerMethodField()
    replacement = serializers.SerializerMethodField()
    origin_vehicle = serializers.SerializerMethodField()
    source_display = serializers.CharField(source="get_source_display", read_only=True)

    class Meta:
        model = WorkOrder
        fields = [
            "id",
            "workshop",
            "station",
            "asset",
            "source",
            "source_display",
            "title",
            "notes",
            "inspection_code",
            "planned_for",
            "due_date",
            "position",
            "created_at",
            "moved_at",
            "closed_at",
            "replacement",
            "origin_vehicle",
            "origin_compartment",
            "swapped_back_at",
        ]

    def get_asset(self, obj):
        a = obj.asset
        return {
            "id": a.pk,
            "name": a.name,
            "number": a.number,
            "group": a.group.code,
            "model": a.model,
            "size": a.size,
            "status": a.status,
            "status_display": a.get_status_display(),
            "place_label": a.place_label,
            "vehicle": _short(a.vehicle),
            "compartment": a.compartment,
        }

    def get_replacement(self, obj):
        return _short(obj.replacement)

    def get_origin_vehicle(self, obj):
        return _short(obj.origin_vehicle)


class OrderCreateSerializer(serializers.Serializer):
    asset = serializers.IntegerField()
    workshop = serializers.PrimaryKeyRelatedField(queryset=Workshop.objects.all(), required=False, allow_null=True)
    station = serializers.PrimaryKeyRelatedField(
        queryset=WorkshopStation.objects.all(), required=False, allow_null=True
    )
    source = serializers.ChoiceField(
        choices=[WorkOrder.Source.MANUAL, WorkOrder.Source.DEFECT], default=WorkOrder.Source.MANUAL
    )
    title = serializers.CharField(required=False, allow_blank=True, max_length=120, default="")
    notes = serializers.CharField(required=False, allow_blank=True, default="")
    planned_for = serializers.DateField(required=False, allow_null=True)


class OrderIdsSerializer(serializers.Serializer):
    orders = serializers.ListField(child=serializers.IntegerField(), min_length=1, max_length=500)


class PlanSerializer(serializers.Serializer):
    planned_for = serializers.DateField(allow_null=True)


class RecallSerializer(serializers.Serializer):
    assets = serializers.ListField(child=serializers.IntegerField(), min_length=1, max_length=500)
    title = serializers.CharField(max_length=110)


class WorkOrderViewSet(
    mixins.CreateModelMixin, mixins.UpdateModelMixin, mixins.DestroyModelMixin, viewsets.GenericViewSet
):
    """Aufträge anlegen (von Hand oder als Mangel), verschieben, bearbeiten, entfernen."""

    permission_classes = [IsAuthenticated]
    serializer_class = OrderSerializer

    def get_queryset(self):
        return WorkOrder.objects.filter(asset__in=visible_assets(self.request.user)).select_related(*ORDER_RELATIONS)

    def create(self, request, *args, **kwargs):
        data = OrderCreateSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        values = data.validated_data
        asset = get_object_or_404(visible_assets(request.user), pk=values["asset"])
        if not may_work(request.user, asset):
            raise PermissionDenied("Keine Berechtigung für dieses Stück.")
        station = values.get("station")
        workshop = station.workshop if station else values.get("workshop")
        try:
            order = service.open_order(
                asset,
                workshop,
                source=values["source"],
                title=values["title"],
                station=station,
                user=request.user,
                notes=values["notes"],
            )
        except service.ReleaseError as exc:
            raise ValidationError({"station": str(exc)}) from exc
        if order is None:
            raise ValidationError({"detail": "Für dieses Stück ist keine Werkstatt zuständig."})
        if values.get("planned_for"):
            order.planned_for = values["planned_for"]
            order.save(update_fields=["planned_for"])
        return Response(OrderSerializer(order).data, status=201)

    def partial_update(self, request, *args, **kwargs):
        order = self.get_object()
        if not may_work(request.user, order.asset):
            raise PermissionDenied("Keine Berechtigung für dieses Stück.")
        if "station" in request.data:
            station = get_object_or_404(WorkshopStation, pk=request.data["station"])
            try:
                service.move(order, station, request.data.get("position"), request.user)
            except ValueError as exc:
                raise ValidationError({"station": str(exc)}) from exc
        changed = []
        for field in ("title", "notes"):
            if field in request.data:
                setattr(order, field, str(request.data[field])[: 120 if field == "title" else 2000])
                changed.append(field)
        if "planned_for" in request.data:
            order.planned_for = (
                serializers.DateField(allow_null=True).to_internal_value(request.data["planned_for"])
                if request.data["planned_for"]
                else None
            )
            changed.append("planned_for")
        if changed:
            order.save(update_fields=changed)
        return Response(OrderSerializer(order).data)

    def destroy(self, request, *args, **kwargs):
        order = self.get_object()
        if not may_work(request.user, order.asset):
            raise PermissionDenied("Keine Berechtigung für dieses Stück.")
        order.delete()
        return Response(status=204)

    # --- Mehrere Aufträge und Arbeitspakete ---------------------------------------------------------

    def _orders(self, request):
        """Alle genannten Aufträge, wenn die Person an jedem arbeiten darf; sonst wird nichts geändert."""
        data = OrderIdsSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        ids = set(data.validated_data["orders"])
        orders = list(self.get_queryset().filter(pk__in=ids, closed_at__isnull=True).order_by("pk"))
        if len(orders) != len(ids):
            raise ValidationError({"orders": "Ein Auftrag ist schon erledigt oder nicht sichtbar. Bitte neu laden."})
        if not all(may_work(request.user, order.asset) for order in orders):
            raise PermissionDenied("Keine Berechtigung für alle gewählten Stücke.")
        return orders

    @action(detail=False, methods=["get"])
    def packages(self, request):
        """Offene Aufträge aller Werkstätten (oder einer) als Arbeitspakete, z. B. für den Prüfkalender."""
        if not rights.may_view(request.user):
            raise PermissionDenied("Keine Berechtigung für Geräte & PSA.")
        shops = Workshop.objects.order_by("sort_order", "name")
        if request.query_params.get("workshop"):
            shops = shops.filter(pk=_pk(request.query_params["workshop"], "workshop"))
        shops = list(shops)
        for shop in shops:
            service.sync_due(shop)
        orders = self.get_queryset().filter(workshop__in=shops, closed_at__isnull=True)
        rows = []
        for shop in shops:
            for package in service.packages([o for o in orders if o.workshop_id == shop.pk]):
                package["workshop"] = {"id": shop.pk, "name": shop.name}
                package["key"] = f"{shop.pk}|{package['key']}"
                package["orders"] = OrderSerializer(package["orders"], many=True).data
                rows.append(package)
        return Response({"today": timezone.localdate(), "packages": rows})

    @action(detail=False, methods=["post"])
    def plan(self, request):
        """Termin für mehrere Aufträge setzen; die Frist bleibt unverändert."""
        orders = self._orders(request)
        data = PlanSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        day = data.validated_data["planned_for"]
        WorkOrder.objects.filter(pk__in=[order.pk for order in orders]).update(planned_for=day)
        return Response({"changed": len(orders), "planned_for": day})

    @action(detail=False, methods=["post"], url_path="move")
    def move_many(self, request):
        """Mehrere Aufträge auf eine Station legen: alle oder keiner."""
        orders = self._orders(request)
        station = get_object_or_404(WorkshopStation, pk=_pk(request.data.get("station"), "station"))
        try:
            with transaction.atomic():
                for order in orders:
                    service.move(order, station, user=request.user)
        except ValueError as exc:
            raise ValidationError({"detail": f"{order.asset}: {exc}"}) from exc
        return Response({"changed": len(orders)})

    # --- Ersatz und Rückruf -------------------------------------------------------------------------

    @action(detail=True, methods=["get"], url_path="replacement-candidates")
    def replacement_candidates(self, request, pk=None):
        order = self.get_object()
        rows = service.replacement_candidates(order, visible_assets(request.user))
        return Response([_short(asset) | {"place_label": asset.place_label} for asset in rows[:50]])

    @action(detail=True, methods=["post"])
    def replacement(self, request, pk=None):
        order = self.get_object()
        replacement = get_object_or_404(visible_assets(request.user), pk=_pk(request.data.get("asset"), "asset"))
        if not all(rights.may_change(request.user, asset) for asset in (order.asset, replacement)):
            raise PermissionDenied("Keine Berechtigung, diese Stücke umzuladen.")
        return self._swap(service.set_replacement, order, replacement)

    @action(detail=True, methods=["post"], url_path="swap-back")
    def swap_back(self, request, pk=None):
        order = self.get_object()
        if not all(rights.may_change(request.user, asset) for asset in (order.asset, order.replacement) if asset):
            raise PermissionDenied("Keine Berechtigung, diese Stücke umzuladen.")
        return self._swap(service.swap_back, order)

    def _swap(self, change, order, *args):
        try:
            change(order, *args)
        except service.ReleaseError as exc:
            raise ValidationError({"detail": str(exc)}) from exc
        return Response(OrderSerializer(self.get_queryset().get(pk=order.pk)).data)

    @action(detail=False, methods=["get"], url_path="swap-backs")
    def swap_backs(self, request):
        """Originale, die wieder einsatzbereit sind, während noch der Ersatz auf dem Fahrzeug liegt."""
        orders = self.get_queryset().filter(replacement__isnull=False, swapped_back_at__isnull=True)
        return Response(OrderSerializer(orders.filter(asset__status=Asset.Status.READY), many=True).data)

    @action(detail=False, methods=["post"])
    def recall(self, request):
        """Rückruf oder Sicherheitsmeldung: Stücke sperren und als ein Arbeitspaket einplanen."""
        data = RecallSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        ids = set(data.validated_data["assets"])
        assets = list(visible_assets(request.user).filter(pk__in=ids).order_by("pk"))
        if len(assets) != len(ids):
            raise ValidationError({"assets": "Ein Stück ist nicht sichtbar oder ausgesondert. Bitte neu laden."})
        if not all(rights.may_change(request.user, asset) for asset in assets):
            raise PermissionDenied("Keine Berechtigung für alle gewählten Stücke.")
        without = service.recall(assets, data.validated_data["title"], request.user)
        return Response({"blocked": len(assets), "without_workshop": [_short(asset) for asset in without]}, status=201)


class FillSerializer(serializers.ModelSerializer):
    class Meta:
        model = CylinderFill
        fields = ["id", "asset", "filled_at", "pressure", "filled_by", "visual_ok", "notes"]


class FillCreateSerializer(serializers.Serializer):
    assets = serializers.ListField(child=serializers.IntegerField(), min_length=1, max_length=100)
    pressure = serializers.IntegerField(min_value=1, max_value=500)
    filled_at = serializers.DateTimeField(required=False)
    visual_ok = serializers.BooleanField(required=False, default=True)
    notes = serializers.CharField(required=False, allow_blank=True, default="", max_length=120)

    def validate_filled_at(self, value):
        if value > timezone.now() + timedelta(minutes=5):
            raise serializers.ValidationError("Die Füllung liegt in der Zukunft.")
        return value


class CylinderFillViewSet(viewsets.GenericViewSet):
    """Füllprotokoll der Atemluftflaschen. Einträge bleiben stehen; Fehler werden durch einen neuen Eintrag berichtigt."""

    permission_classes = [IsAuthenticated]
    serializer_class = FillSerializer

    def get_queryset(self):
        qs = CylinderFill.objects.filter(asset__in=visible_assets(self.request.user))
        asset = self.request.query_params.get("asset")
        return qs.filter(asset_id=_pk(asset, "asset")) if asset else qs

    def list(self, request):
        if not rights.may_view(request.user):
            raise PermissionDenied("Keine Berechtigung für Geräte & PSA.")
        page = self.paginate_queryset(self.get_queryset())
        return self.get_paginated_response(FillSerializer(page, many=True).data)

    def create(self, request):
        data = FillCreateSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        values = data.validated_data
        ids = set(values.pop("assets"))
        assets = list(visible_assets(request.user).filter(pk__in=ids).order_by("pk"))
        if len(assets) != len(ids):
            raise ValidationError({"assets": "Eine Flasche ist nicht sichtbar oder ausgesondert."})
        if not all(rights.may_inspect(request.user, asset) for asset in assets):
            raise PermissionDenied("Keine Berechtigung, für alle gewählten Flaschen Füllungen zu erfassen.")
        try:
            fills = service.record_fills(assets, request.user, **values)
        except service.ReleaseError as exc:
            raise ValidationError({"detail": str(exc)}) from exc
        return Response(FillSerializer(fills, many=True).data, status=201)
