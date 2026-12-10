"""``/equipment/rooms/``: Lagerplätze ansehen und Stücke einlagern.

Lagerplätze sind die Lagerorte der Inventarverwaltung (``inventory.StorageLocation``); gepflegt wird nur dort.
Am Stück steht die Bezeichnung des Lagerorts als Standort (``Asset.location`` → ``<G>_STANDORT`` in MPF) und die
Verknüpfung (``Asset.storage_location``). Standorte, die nur als Text an Stücken stehen (z. B. aus MPF), lassen sich
als Lagerort in der Inventarverwaltung anlegen.
"""

from django.db.models import Count
from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from equipment import locations
from equipment.api import permissions as rights
from equipment.models import Asset
from equipment.services import recompute
from inventory.models import StorageLocation

MANAGE_PERMS = ("catalogs.change_valuelistentry", "equipment.change_inspectiontype")


def may_manage(user):
    """Stammdaten von Geräte & PSA pflegen (Artikel, Werkstätten …)."""
    return any(user.has_perm(perm) for perm in MANAGE_PERMS)


def may_add_locations(user):
    return user.has_perm("inventory.add_storagelocation")


class StoreSerializer(serializers.Serializer):
    assets = serializers.ListField(child=serializers.IntegerField(), min_length=1, max_length=500)


def _active_assets(user):
    return rights.filter_visible(Asset.objects.exclude(status=Asset.Status.RETIRED), user)


def store(asset, location):
    """Stück an einen Lagerplatz legen: Ausgabe an Person und Fahrzeug enden, der Standort wird der Lagerplatz."""
    asset.location = location
    asset.member = None
    asset.vehicle = None
    asset.compartment = ""
    asset.assigned_since = None
    asset.save()


class StorageRoomViewSet(viewsets.ViewSet):
    permission_classes = [IsAuthenticated]

    def check_permissions(self, request):
        super().check_permissions(request)
        if not rights.may_view(request.user):
            raise PermissionDenied("Keine Berechtigung für Geräte & PSA.")

    def list(self, request):
        free = _active_assets(request.user).filter(member__isnull=True, vehicle__isnull=True)
        counts = dict(
            free.exclude(storage_location__isnull=True)
            .values_list("storage_location")
            .annotate(n=Count("pk"))
            .order_by()
        )
        labels = locations.labels()
        paths = {loc.pk: loc.get_full_path() for loc in StorageLocation.objects.filter(pk__in=labels)}
        rooms = [
            {"id": pk, "name": label, "path": paths.get(pk, label), "count": counts.get(pk, 0)}
            for pk, label in labels.items()
        ]
        rooms.sort(key=lambda r: r["path"].casefold())
        unlisted = [
            {"name": name, "count": n}
            for name, n in free.filter(storage_location__isnull=True)
            .exclude(location="")
            .values_list("location")
            .annotate(n=Count("pk"))
            .order_by("location")
        ]
        return Response({"rooms": rooms, "unlisted": unlisted, "may_manage": may_add_locations(request.user)})

    @action(detail=False, methods=["post"])
    def adopt(self, request):
        """Standorte, die nur als Text an Stücken stehen, als Lagerorte in der Inventarverwaltung anlegen."""
        if not may_add_locations(request.user):
            raise PermissionDenied("Keine Berechtigung, Lagerorte anzulegen.")
        created = 0
        for name in request.data.get("names", []):
            if not isinstance(name, str) or not " ".join(name.split()):
                continue
            name = " ".join(name.split())[: locations.MAX_LEN]
            if locations.match(name) is None:
                StorageLocation.objects.create(name=name)  # Signal verknüpft die Stücke
                created += 1
        locations.invalidate()
        for asset in Asset.objects.filter(storage_location__isnull=True).exclude(location=""):
            if locations.match(asset.location):
                asset.save(update_fields=["location"])
        return Response({"created": created})

    @action(detail=True, methods=["post"])
    def store(self, request, pk=None):
        """Mehrere Stücke an diesen Lagerplatz legen - Ergebnis je Stück (Rechte je Stück)."""
        label = locations.label_for(int(pk))
        if not label:
            raise NotFound("Lagerplatz nicht gefunden.")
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
                store(asset, label)
                changed.append(asset.pk)
                results.append({"asset": asset_id, "status": "done"})
        recompute(changed)
        return Response({"results": results, "done": len(changed)})
