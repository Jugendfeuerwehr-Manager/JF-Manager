"""``/equipment/sets/``: Sets (Bundles) - mehrere Stücke, die zusammen ausgegeben und geprüft werden."""

from datetime import date

from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from equipment.api import permissions as rights
from equipment.api.serializers import AssetSerializer, InspectRequestSerializer
from equipment.inspections import InspectionError, record
from equipment.models import Asset, AssetSet, InspectionType, WorkOrder
from equipment.services import recompute
from equipment.workshops import open_order
from members.models import Member


def _visible(user):
    return rights.filter_visible(Asset.objects.all(), user)


class SetSerializer(serializers.ModelSerializer):
    members = serializers.SerializerMethodField()

    class Meta:
        model = AssetSet
        fields = ["id", "name", "barcode", "notes", "members"]

    def get_members(self, obj):
        visible = self.context.get("visible")
        qs = obj.members.select_related("group", "member", "vehicle").prefetch_related("schedules")
        if visible is not None:
            qs = qs.filter(pk__in=visible)
        return AssetSerializer(qs.order_by("group__sort_order", "name", "number"), many=True, context=self.context).data


class SetInspectSerializer(InspectRequestSerializer):
    code = serializers.CharField(max_length=20)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields.pop("type", None)  # Prüfart je Stück über den Kurznamen (Gruppen haben eigene Prüfarten)


class SetViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated]
    serializer_class = SetSerializer
    pagination_class = None

    def get_queryset(self):
        if not rights.may_view(self.request.user):
            return AssetSet.objects.none()
        return AssetSet.objects.filter(members__in=_visible(self.request.user)).distinct()

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["visible"] = _visible(self.request.user).values("pk")
        context["today"] = date.today()
        return context

    def _members(self, ids):
        assets = list(_visible(self.request.user).filter(pk__in=ids))
        if len(assets) != len(set(ids)):
            raise ValidationError({"assets": "Nicht alle Stücke gefunden."})
        if any(not rights.may_change(self.request.user, a) for a in assets):
            raise PermissionDenied("Für mindestens ein Stück fehlt das Recht zum Ändern.")
        if any(a.is_vehicle for a in assets):
            raise ValidationError({"assets": "Fahrzeuge können nicht Teil eines Sets sein."})
        return assets

    def create(self, request, *args, **kwargs):
        name = str(request.data.get("name", "")).strip()[:100]
        if not name:
            raise ValidationError({"name": "Bitte einen Namen eingeben."})
        assets = self._members(request.data.get("assets") or [])
        if len(assets) < 2:
            raise ValidationError({"assets": "Ein Set braucht mindestens zwei Stücke."})
        with transaction.atomic():
            bundle = AssetSet.objects.create(name=name, barcode=str(request.data.get("barcode", "")).strip()[:60])
            Asset.objects.filter(pk__in=[a.pk for a in assets]).update(bundle=bundle)
        return Response(SetSerializer(bundle, context=self.get_serializer_context()).data, status=201)

    def partial_update(self, request, *args, **kwargs):
        bundle = self.get_object()
        for field, limit in (("name", 100), ("barcode", 60), ("notes", 4000)):
            if field in request.data:
                setattr(bundle, field, str(request.data[field]).strip()[:limit])
        if not bundle.name:
            raise ValidationError({"name": "Bitte einen Namen eingeben."})
        with transaction.atomic():
            bundle.save()
            if request.data.get("add"):
                Asset.objects.filter(pk__in=[a.pk for a in self._members(request.data["add"])]).update(bundle=bundle)
            if request.data.get("remove"):
                removing = self._members(request.data["remove"])
                Asset.objects.filter(pk__in=[a.pk for a in removing], bundle=bundle).update(bundle=None)
        return Response(SetSerializer(bundle, context=self.get_serializer_context()).data)

    def destroy(self, request, *args, **kwargs):
        bundle = self.get_object()
        self._members(list(bundle.members.values_list("pk", flat=True)))
        bundle.members.update(bundle=None)  # Stücke bleiben, nur das Set entfällt
        bundle.delete()
        return Response(status=204)

    @action(detail=False, methods=["get"])
    def lookup(self, request):
        code = (request.query_params.get("code") or "").strip()
        bundle = self.get_queryset().filter(barcode__iexact=code).first() if code else None
        if bundle is None:
            raise NotFound("Kein Set mit diesem Code.")
        return Response(SetSerializer(bundle, context=self.get_serializer_context()).data)

    @action(detail=True, methods=["post"])
    def inspect(self, request, pk=None):
        """Eine Prüfung für alle Stücke des Sets, die diese Prüfart (Kurzname) haben - Ergebnis je Stück."""
        bundle = self.get_object()
        data = SetInspectSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        values = data.validated_data
        results, done = [], []
        for asset in bundle.members.filter(pk__in=_visible(request.user)).exclude(status=Asset.Status.RETIRED):
            itype = InspectionType.objects.filter(group_id=asset.group_id, code__iexact=values["code"]).first()
            if itype is None:
                results.append(
                    {"asset": asset.pk, "status": "skipped", "error": "Prüfart gibt es für dieses Stück nicht."}
                )
                continue
            if not rights.may_inspect(request.user, asset):
                results.append({"asset": asset.pk, "status": "error", "error": "Keine Berechtigung."})
                continue
            try:
                record(
                    asset,
                    request.user,
                    inspection_type=itype,
                    date=values["date"],
                    result=values["result"],
                    place=values["place"],
                    notes=values["notes"],
                    values=[],
                    mark_defect=values["mark_defect"],
                )
                done.append(asset.pk)
                results.append({"asset": asset.pk, "status": "recorded"})
            except InspectionError as exc:
                results.append({"asset": asset.pk, "status": "error", "error": str(exc)})
        return Response({"results": results, "recorded": len(done)})

    @action(detail=True, methods=["post"])
    def swap(self, request, pk=None):
        """Einen Bestandteil tauschen: ``out`` verlässt das Set, ``in`` übernimmt Platz und Träger.

        Das ausgetauschte Stück wird zurückgenommen und bekommt optional einen neuen Zustand
        (z. B. Werkstatt) und Lagerort. Beide Stücke bleiben einzeln erhalten (auch in MPF).
        """
        bundle = self.get_object()
        out_id, in_id = request.data.get("out"), request.data.get("in")
        if not out_id or not in_id or str(out_id) == str(in_id):
            raise ValidationError({"in": "Bitte ein anderes Stück zum Tauschen wählen."})
        old, new = (next(a for a in self._members([out_id, in_id]) if a.pk == int(x)) for x in (out_id, in_id))
        if old.bundle_id != bundle.pk:
            raise ValidationError({"out": "Dieses Stück gehört nicht zum Set."})
        if new.bundle_id:
            raise ValidationError({"in": f"{new.name} gehört schon zum Set „{new.bundle.name}“."})
        if new.status == Asset.Status.RETIRED:
            raise ValidationError({"in": "Ausgesonderte Stücke können nicht ins Set."})
        status = request.data.get("status") or ""
        if status and status not in (Asset.Status.READY, Asset.Status.DEFECT, Asset.Status.WORKSHOP):
            raise ValidationError({"status": "Unbekannter Zustand."})
        with transaction.atomic():
            new.bundle = bundle
            new.member, new.vehicle, new.compartment = old.member, old.vehicle, old.compartment
            new.assigned_since = date.today() if old.member_id else None
            if old.member_id or old.vehicle_id:
                new.location = ""
            new.save()
            old.bundle = None
            old.member, old.vehicle, old.compartment, old.assigned_since = None, None, "", None
            if status:
                old.status = status
            if "location" in request.data:
                old.location = str(request.data["location"]).strip()[:100]
            old.save()
            if status in (Asset.Status.WORKSHOP, Asset.Status.DEFECT):
                # Ausgetauscht wegen Mangel/Prüfung: landet direkt in der Annahme der zuständigen Werkstatt
                open_order(
                    old, source=WorkOrder.Source.RETURN, title=f"Aus Set „{bundle.name}“ getauscht", user=request.user
                )
        recompute([old.pk, new.pk])
        bundle.refresh_from_db()
        return Response(SetSerializer(bundle, context=self.get_serializer_context()).data)

    @action(detail=True, methods=["post"])
    def assign(self, request, pk=None):
        bundle = self.get_object()
        member = get_object_or_404(Member, pk=request.data.get("member"))
        return Response(assign_set(bundle, request.user, member, request.data.get("date") or None))

    @action(detail=True, methods=["post"])
    def release(self, request, pk=None):
        bundle = self.get_object()
        return Response(assign_set(bundle, request.user, None, None))


def assign_set(bundle, user, member, when):
    """Alle Stücke eines Sets an eine Person ausgeben (``member``) bzw. zurücknehmen (``None``)."""
    when = date.fromisoformat(when) if isinstance(when, str) else (when or date.today())
    changed, skipped = [], []
    for asset in bundle.members.exclude(status=Asset.Status.RETIRED):
        if not rights.may_change(user, asset):
            skipped.append(asset.pk)
            continue
        asset.member = member
        asset.assigned_since = when if member else None
        if member:
            asset.vehicle = None
            asset.compartment = ""
        asset.save(update_fields=["member", "assigned_since", "vehicle", "compartment", "updated_at"])
        changed.append(asset.pk)
    recompute(changed)
    return {"changed": changed, "skipped": skipped}
