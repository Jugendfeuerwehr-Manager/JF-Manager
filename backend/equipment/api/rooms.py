"""``/equipment/rooms/``: Lagerplätze pflegen und Stücke einlagern.

Ein Lagerplatz ist Stammdatum des JF Managers; am Stück steht sein Name als Standort (``Asset.location``) und geht so
als ``<G>_STANDORT`` nach MPF. Umbenennen zieht alle Stücke nach (einzeln gespeichert, damit der Abgleich jedes
Stück schreibt). Lagerplätze lassen sich aus den Lagerorten der Inventarverwaltung übernehmen und bleiben mit ihnen
verknüpft (Umbenennen dort zieht nach, ``equipment/signals.py``). Standorte, die nur als Text an Stücken stehen
(z. B. aus MPF), lassen sich ebenfalls übernehmen.
"""

from django.db import transaction
from django.db.models import Count
from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from equipment.api import permissions as rights
from equipment.models import Asset, StorageRoom
from equipment.services import recompute
from equipment.signals import rename_room, room_name_for
from inventory.models import StorageLocation

MANAGE_PERMS = ("catalogs.change_valuelistentry", "equipment.change_inspectiontype")


def may_manage(user):
    return any(user.has_perm(perm) for perm in MANAGE_PERMS)


class StorageRoomSerializer(serializers.ModelSerializer):
    from_inventory = serializers.SerializerMethodField()

    class Meta:
        model = StorageRoom
        fields = ["id", "name", "description", "sort_order", "from_inventory"]

    def get_from_inventory(self, obj):
        return obj.inventory_location_id is not None

    def validate_name(self, value):
        value = " ".join(value.split())
        if not value:
            raise ValidationError("Bitte einen Namen eingeben.")
        if self.instance and self.instance.inventory_location_id and value != self.instance.name:
            raise ValidationError("Der Name kommt aus der Inventarverwaltung – bitte dort umbenennen.")
        clash = StorageRoom.objects.filter(name__iexact=value)
        if self.instance:
            clash = clash.exclude(pk=self.instance.pk)
        if clash.exists():
            raise ValidationError("Diesen Lagerplatz gibt es schon.")
        return value


class StoreSerializer(serializers.Serializer):
    assets = serializers.ListField(child=serializers.IntegerField(), min_length=1, max_length=500)


def _active_assets(user):
    return rights.filter_visible(Asset.objects.exclude(status=Asset.Status.RETIRED), user)


def store(asset, location):
    """Stück in einen Raum legen: Ausgabe an Person und Fahrzeug enden, der Standort wird der Raum."""
    asset.location = location
    asset.member = None
    asset.vehicle = None
    asset.compartment = ""
    asset.assigned_since = None
    asset.save()


class StorageRoomViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated]
    serializer_class = StorageRoomSerializer
    pagination_class = None
    queryset = StorageRoom.objects.all()

    def check_permissions(self, request):
        super().check_permissions(request)
        if not rights.may_view(request.user):
            raise PermissionDenied("Keine Berechtigung für Geräte & PSA.")
        if self.action in {"create", "update", "partial_update", "destroy", "adopt"} and not may_manage(request.user):
            raise PermissionDenied("Keine Berechtigung, Lagerplätze zu pflegen.")

    def list(self, request, *args, **kwargs):
        counts = dict(
            _active_assets(request.user)
            .filter(member__isnull=True, vehicle__isnull=True)
            .exclude(location="")
            .values_list("location")
            .annotate(n=Count("pk"))
            .order_by()
        )
        rooms = []
        for room in self.get_queryset():
            rooms.append({**StorageRoomSerializer(room).data, "count": counts.pop(room.name, 0)})
        unlisted = [{"name": name, "count": n} for name, n in sorted(counts.items(), key=lambda item: item[0].lower())]
        # Lagerorte der Inventarverwaltung, die noch kein Lagerplatz sind (ohne persönliche Orte von Mitgliedern)
        inventory = [
            {"id": loc.pk, "name": loc.get_full_path().replace(" > ", " / ")}
            for loc in StorageLocation.objects.filter(is_member=False, equipment_room__isnull=True).select_related(
                "parent"
            )
        ]
        inventory.sort(key=lambda item: item["name"].lower())
        return Response(
            {"rooms": rooms, "unlisted": unlisted, "inventory": inventory, "may_manage": may_manage(request.user)}
        )

    def perform_update(self, serializer):
        room = serializer.instance
        new_name = serializer.validated_data.pop("name", room.name)
        with transaction.atomic():
            serializer.save()
            rename_room(room, new_name)

    def destroy(self, request, *args, **kwargs):
        room = self.get_object()
        if Asset.objects.filter(location=room.name).exclude(status=Asset.Status.RETIRED).exists() and (
            request.query_params.get("release") != "1"
        ):
            raise ValidationError({"detail": "Im Raum liegen noch Stücke. Erst umlagern oder ausdrücklich freigeben."})
        with transaction.atomic():
            for asset in Asset.objects.filter(location=room.name):
                asset.location = ""
                asset.save(update_fields=["location", "updated_at"])
            room.delete()
        return Response(status=204)

    @action(detail=False, methods=["post"])
    def adopt(self, request):
        """Lagerplätze übernehmen: Lagerorte der Inventarverwaltung (``locations``, bleiben verknüpft) oder Standorte,
        die nur als Text an Stücken stehen (``names``)."""
        created = []
        for loc in StorageLocation.objects.filter(
            pk__in=[i for i in request.data.get("locations", []) if isinstance(i, int)],
            is_member=False,
            equipment_room__isnull=True,
        ):
            created.append(StorageRoom.objects.create(name=room_name_for(loc), inventory_location=loc).pk)
        names = [n for n in request.data.get("names", []) if isinstance(n, str) and n.strip()]
        for name in names:
            name = " ".join(name.split())[:30]
            if not StorageRoom.objects.filter(name__iexact=name).exists():
                created.append(StorageRoom.objects.create(name=name).pk)
        return Response({"created": len(created)})

    @action(detail=True, methods=["post"])
    def store(self, request, pk=None):
        """Mehrere Stücke in diesen Raum einlagern - Ergebnis je Stück (Rechte je Stück)."""
        room = self.get_object()
        data = StoreSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        ids = data.validated_data["assets"]
        assets = {a.pk: a for a in rights.filter_visible(Asset.objects.all(), request.user).filter(pk__in=ids)}
        results, changed = [], []
        for asset_id in ids:
            asset = assets.get(asset_id)
            if asset is None or not rights.may_change(request.user, asset):
                results.append(
                    {"asset": asset_id, "status": "error", "error": "Keine Berechtigung oder nicht gefunden."}
                )
            elif asset.is_vehicle or asset.status == Asset.Status.RETIRED:
                results.append({"asset": asset_id, "status": "error", "error": "Kann nicht eingelagert werden."})
            else:
                store(asset, room.name)
                changed.append(asset.pk)
                results.append({"asset": asset_id, "status": "done"})
        recompute(changed)
        return Response({"results": results, "done": len(changed)})
