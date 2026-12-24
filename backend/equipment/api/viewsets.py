"""Geräte & PSA: Stücke, Finden per Code, Zuteilung und die Fälligkeitsliste für Gerätewarte."""

import csv
from collections import Counter
from datetime import date, timedelta

from django.db import transaction
from django.db.models import Case, Count, IntegerField, Prefetch, Q, Value, When
from django.db.models.functions import Lower
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from equipment import locations
from equipment.api import permissions as rights
from equipment.api.area import STALE_DAYS, retire_due
from equipment.api.serializers import (
    AssetCreateSerializer,
    AssetDetailSerializer,
    AssetSerializer,
    AssetUpdateSerializer,
    AssignSerializer,
    BulkActionSerializer,
    BulkInspectRequestSerializer,
    DueRowSerializer,
    EquipmentGroupSerializer,
    InspectionSerializer,
    InspectionTypeSerializer,
    InspectRequestSerializer,
    LoadCheckSerializer,
    RepairSerializer,
    RetireSerializer,
)
from equipment.inspections import InspectionError, inspector_sign, record, types_for
from equipment.models import (
    Asset,
    AssetInspection,
    EquipmentGroup,
    InspectionSchedule,
    InspectionType,
)
from equipment.services import BUCKETS, bucket_for, bucket_range, recompute
from equipment.workshops import mark_found, report_missing
from members.models import Member

GROUP_BY = ("due", "location", "member", "group", "type")
# Wo ein Stück ist (Bestand-Filter „Wo“)
PLACES = {
    "vehicle": Q(vehicle__isnull=False),
    "member": Q(member__isnull=False),
    "location": Q(vehicle__isnull=True, member__isnull=True) & ~Q(location=""),
    "none": Q(vehicle__isnull=True, member__isnull=True, location=""),
}
PLACE_LABELS = {
    "vehicle": "Auf Fahrzeugen",
    "member": "Bei Personen",
    "location": "Auf einem Lagerplatz",
    "none": "Ohne Ort",
}
# Neuanlage "wie Stück X": alles außer eindeutigen Kennungen, Zuteilung und Lebenslaufdaten
COPY_FIELDS = (
    "name",
    "model",
    "category",
    "manufacturer",
    "size",
    "location",
    "vehicle",
    "compartment",
    "built_year",
    "max_washes",
)


def _csv_values(raw):
    return [value for value in (raw or "").split(",") if value]


def _search(qs, text, prefix=""):
    condition = Q()
    for field in (
        "name",
        "number",
        "barcode",
        "barcode2",
        "inventory_number",
        "serial_number",
        "model",
        "category",
        "member__name",
        "member__lastname",
        "vehicle__name",
        "location",
    ):
        condition |= Q(**{f"{prefix}{field}__icontains": text})
    return qs.filter(condition)


class EquipmentGroupViewSet(viewsets.ReadOnlyModelViewSet):
    """Gerätegruppen; Anzeigename und Reihenfolge sind im JF Manager pflegbar (MPF kennt nur das Kürzel/Modul,
    der Abgleich legt Gruppen nur an und überschreibt den Namen nicht)."""

    permission_classes = [IsAuthenticated]
    serializer_class = EquipmentGroupSerializer
    pagination_class = None

    def partial_update(self, request, pk=None):
        if not request.user.has_perm("equipment.change_equipmentgroup"):
            raise PermissionDenied("Keine Berechtigung, Gerätegruppen zu ändern.")
        group = get_object_or_404(EquipmentGroup, pk=pk)
        if "name" in request.data:
            name = str(request.data["name"]).strip()[:100]
            if not name:
                raise ValidationError({"name": "Bitte einen Namen eingeben."})
            group.name = name
        if "sort_order" in request.data:
            try:
                group.sort_order = max(0, min(32767, int(request.data["sort_order"])))
            except (TypeError, ValueError) as exc:
                raise ValidationError({"sort_order": "Bitte eine Zahl angeben."}) from exc
        group.save(update_fields=["name", "sort_order"])
        return Response(EquipmentGroupSerializer(group).data)

    @action(detail=False, methods=["post"])
    def reorder(self, request):
        """Reihenfolge setzen: ``ids`` in gewünschter Reihenfolge."""
        if not request.user.has_perm("equipment.change_equipmentgroup"):
            raise PermissionDenied("Keine Berechtigung, Gerätegruppen zu ändern.")
        ids = [int(i) for i in request.data.get("ids") or [] if str(i).isdigit()]
        for position, group_id in enumerate(ids):
            EquipmentGroup.objects.filter(pk=group_id).update(sort_order=(position + 1) * 10)
        return Response({"ok": True})

    def get_queryset(self):
        if not rights.may_view(self.request.user):
            return EquipmentGroup.objects.none()
        assets = rights.filter_visible(Asset.objects.exclude(status=Asset.Status.RETIRED), self.request.user)
        counts = dict(assets.values_list("group_id").annotate(n=Count("pk")))
        groups = list(EquipmentGroup.objects.all())
        for group in groups:
            group.asset_count = counts.get(group.pk, 0)
        return groups


class AssetViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    """Einzelstücke. Rechte je Abteilung des Stücks (``rights``), daher hier nur Anmeldung als Klassenprüfung."""

    permission_classes = [IsAuthenticated]
    filter_backends = []

    def get_serializer_class(self):
        if self.action in {"update", "partial_update"}:
            return AssetUpdateSerializer
        return AssetDetailSerializer if self.action in {"retrieve", "lookup"} else AssetSerializer

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["today"] = date.today()
        context["show_inspections"] = rights.may_view(self.request.user, rights.VIEW_INSPECTIONS)
        return context

    def get_queryset(self):
        qs = rights.filter_visible(Asset.objects.all(), self.request.user).select_related(
            "group", "member", "vehicle", "department"
        )
        if self.action != "list":
            return qs
        return self._filter(qs).prefetch_related(Prefetch("schedules", to_attr="prefetched_schedules"))

    def _filter(self, qs, skip=()):
        """Listenfilter des Bestands; ``skip`` lässt einen Filter weg (für die Zähler der Facetten)."""
        params = self.request.query_params
        if params.get("member"):
            qs = qs.filter(member_id=params["member"])
        if params.get("vehicle"):
            qs = qs.filter(vehicle_id=params["vehicle"])
        if params.get("ids"):  # z. B. Etiketten für die Auswahl
            qs = qs.filter(pk__in=[int(i) for i in _csv_values(params["ids"]) if i.isdigit()])
        # Knoten des Bestandsbaums ("-" = leer bzw. ohne)
        for param, field in (("article", "article_id"), ("size", "size"), ("compartment", "compartment")):
            value = params.get(param)
            if value == "-":
                qs = qs.filter(**({f"{field}__isnull": True} if field == "article_id" else {field: ""}))
            elif value and field == "article_id" and not value.isdigit():
                qs = qs.none()
            elif value:
                qs = qs.filter(**{field: value})
        if params.get("name"):
            qs = qs.filter(name=params["name"])
        if "group" not in skip and params.get("group"):
            qs = qs.filter(group__code__in=_csv_values(params["group"]))
        if params.get("kind"):
            qs = qs.filter(group__kind__in=_csv_values(params["kind"]))
        if "status" not in skip and params.get("status"):
            qs = qs.filter(status__in=_csv_values(params["status"]))
        elif "status" not in skip and params.get("include_retired") != "1":
            qs = qs.exclude(status=Asset.Status.RETIRED)
        if "place" not in skip and params.get("place"):
            condition = Q()
            for place in _csv_values(params["place"]):
                condition |= PLACES.get(place, Q(pk__in=[]))
            qs = qs.filter(condition)
        if "room" not in skip and params.get("room"):
            qs = qs.filter(location__in=_csv_values(params["room"]), member__isnull=True, vehicle__isnull=True)
        if params.get("retire_due") == "1":
            qs = retire_due(qs, date.today())
        if params.get("stale") == "1":
            qs = qs.filter(
                status__in=[Asset.Status.DEFECT, Asset.Status.WORKSHOP],
                updated_at__date__lt=date.today() - timedelta(days=STALE_DAYS),
            )
        if params.get("assignable") == "1":
            qs = qs.filter(member__isnull=True, vehicle__isnull=True, status=Asset.Status.READY)
        if params.get("q"):
            qs = _search(qs, params["q"].strip())
        return qs

    @action(detail=False, methods=["get"])
    def tree(self, request):
        """Bestandsbaum: ``mode`` = article (Gruppe → Artikel → Größe), room oder vehicle (→ Geräteraum)."""
        from equipment.articles import tree

        mode = request.query_params.get("mode", "article")
        if mode not in {"article", "room", "vehicle"}:
            raise ValidationError({"mode": "article, room oder vehicle"})
        qs = rights.filter_visible(Asset.objects.exclude(status=Asset.Status.RETIRED), request.user)
        if mode != "vehicle":
            qs = qs.exclude(group__kind=EquipmentGroup.Kind.VEHICLE)
        return Response(tree(qs, mode))

    @action(detail=False, methods=["get"])
    def facets(self, request):
        """Zähler für die Filter des Bestands (jeweils ohne den eigenen Filter, mit allen anderen)."""
        base = rights.filter_visible(Asset.objects.all(), request.user)
        groups = {g.code: g for g in EquipmentGroup.objects.all()}
        group_counts = self._filter(base, skip={"group"}).values("group__code").annotate(n=Count("pk"))
        status_counts = dict(
            self._filter(base, skip={"status"}).values_list("status").annotate(n=Count("pk")).order_by()
        )
        place_base = self._filter(base, skip={"place"})
        room_counts = dict(
            self._filter(base, skip={"room"})
            .filter(member__isnull=True, vehicle__isnull=True)
            .exclude(location="")
            .values_list("location")
            .annotate(n=Count("pk"))
            .order_by()
        )
        # Lagerplätze = Lagerorte der Inventarverwaltung (mit Stücken), danach Standorte nur als Text
        room_names = sorted(locations.labels().values(), key=str.casefold)
        rooms = [
            {"value": name, "label": name, "count": room_counts.pop(name)} for name in room_names if name in room_counts
        ]
        rooms += [{"value": name, "label": name, "count": n} for name, n in sorted(room_counts.items())]
        return Response(
            {
                "total": self._filter(base).count(),
                "group": sorted(
                    (
                        {
                            "value": row["group__code"],
                            "label": groups[row["group__code"]].name
                            if row["group__code"] in groups
                            else row["group__code"],
                            "count": row["n"],
                            "order": groups[row["group__code"]].sort_order if row["group__code"] in groups else 999,
                        }
                        for row in group_counts
                    ),
                    key=lambda item: (item["order"], item["label"]),
                ),
                "status": [
                    {"value": value, "label": label, "count": status_counts.get(value, 0)}
                    for value, label in Asset.Status.choices
                ],
                "place": [
                    {"value": key, "label": PLACE_LABELS[key], "count": place_base.filter(condition).count()}
                    for key, condition in PLACES.items()
                ],
                "room": rooms,
            }
        )

    @action(detail=False, methods=["post"])
    def bulk(self, request):
        """Mehrfachaktion im Bestand: verladen, Status setzen, aussondern - Ergebnis je Stück (Rechte je Stück)."""
        data = BulkActionSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        values = data.validated_data
        assets = {
            a.pk: a for a in rights.filter_visible(Asset.objects.all(), request.user).filter(pk__in=values["assets"])
        }
        results, changed = [], []
        for asset_id in values["assets"]:
            asset = assets.get(asset_id)
            if asset is None or not rights.may_change(request.user, asset):
                results.append(
                    {"asset": asset_id, "status": "error", "error": "Keine Berechtigung oder nicht gefunden."}
                )
                continue
            if values["action"] == "load":
                if asset.is_vehicle or asset.status == Asset.Status.RETIRED:
                    results.append({"asset": asset_id, "status": "error", "error": "Kann nicht verladen werden."})
                    continue
                asset.vehicle = values.get("vehicle")
                asset.compartment = values.get("compartment", "") if asset.vehicle else ""
                asset.member = None if asset.vehicle else asset.member
                asset.assigned_since = date.today() if asset.vehicle else asset.assigned_since
            elif values["action"] == "status":
                if asset.status == Asset.Status.RETIRED:
                    results.append({"asset": asset_id, "status": "error", "error": "Ausgesondert."})
                    continue
                asset.status = values["status"]
            else:  # retire
                if asset.status == Asset.Status.RETIRED:
                    results.append({"asset": asset_id, "status": "error", "error": "Schon ausgesondert."})
                    continue
                asset.status = Asset.Status.RETIRED
                asset.retired_at = values.get("date") or date.today()
                asset.retired_reason = values.get("reason", "")
                asset.member = None
                asset.assigned_since = None
                asset.vehicle = None
                asset.compartment = ""
            asset.save()
            changed.append(asset.pk)
            results.append({"asset": asset_id, "status": "done"})
        recompute(changed)
        return Response({"results": results, "done": len(changed)})

    @action(detail=True, methods=["get", "post"], parser_classes=[MultiPartParser, FormParser, JSONParser])
    def attachments(self, request, pk=None):
        """Dokumente am Stück (z. B. Kaufbeleg, Konformitätserklärung)."""
        from equipment.api.documents import asset_attachments

        return asset_attachments(self, request, self.get_object())

    @action(detail=True, methods=["get", "delete"], url_path=r"attachments/(?P<attachment_id>\d+)")
    def attachment(self, request, pk=None, attachment_id=None):
        from equipment.api.documents import download, remove

        asset = self.get_object()
        if request.method == "GET":
            return download(asset, attachment_id)
        if not rights.may_change(request.user, asset):
            raise PermissionDenied("Keine Berechtigung.")
        return remove(asset, attachment_id)

    @action(detail=True, methods=["get"], url_path="fuel-pin")
    def fuel_pin(self, request, pk=None):
        """Tank-PIN eines Fahrzeugs - für alle, die das Fahrzeug sehen dürfen (zum Tanken), nur auf Abruf."""
        vehicle = self.get_object()
        if not vehicle.is_vehicle:
            raise NotFound()
        response = Response({"fuel_pin": vehicle.fuel_pin})
        response["Cache-Control"] = "no-store"
        return response

    @action(detail=False, methods=["post"], url_path="batch-rows")
    def batch_rows(self, request):
        """Zeilen für „Prüfung erfassen“ mehrerer Stücke (Prüfarten je Stück, fälligste zuerst)."""
        from equipment.api.reports import batch_rows

        ids = [int(i) for i in request.data.get("assets", []) if str(i).isdigit()][:500]
        return Response(batch_rows(request.user, ids))

    @action(detail=False, methods=["post"], url_path="inspect-batch")
    def inspect_batch(self, request):
        """Mehrere Prüfungen mit je eigener Prüfart und eigenem Ergebnis."""
        from equipment.api.reports import record_batch

        return Response(record_batch(request))

    @action(detail=True, methods=["post"], url_path="load-check")
    def load_check(self, request, pk=None):
        """Beladung eines Fahrzeugs kontrolliert: Eintrag am Fahrzeug; fehlt etwas, bleibt die Kontrolle fällig."""
        vehicle = self.get_object()
        if not vehicle.is_vehicle:
            raise ValidationError({"detail": "Nur für Fahrzeuge."})
        if not rights.may_inspect(request.user, vehicle):
            raise PermissionDenied("Keine Berechtigung, dieses Fahrzeug zu prüfen.")
        data = LoadCheckSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        missing_ids = data.validated_data["missing"]
        missing = list(Asset.objects.filter(pk__in=missing_ids, vehicle=vehicle))
        lines = [
            f"Fehlt: {a.name} {a.number}".strip() + (f" ({a.compartment})" if a.compartment else "") for a in missing
        ]
        if data.validated_data.get("notes"):
            lines.append(data.validated_data["notes"])
        with transaction.atomic():
            inspection = self._save_load_check(request.user, vehicle, missing, lines)
        return Response({"inspection": InspectionSerializer(inspection).data, "missing": len(missing)}, status=201)

    @staticmethod
    def _save_load_check(user, vehicle, missing, lines):
        inspection = AssetInspection.objects.create(
            asset=vehicle,
            code="BELADUNG",
            title="Beladung kontrolliert",
            date=date.today(),
            result=AssetInspection.Result.FAILED if missing else AssetInspection.Result.PASSED,
            performed_by=inspector_sign(user),
            notes="\n".join(lines),
            created_by=user,
        )
        mark_found(vehicle, keep_missing=[asset.pk for asset in missing])
        for asset in missing:
            report_missing(vehicle, asset, user)
        recompute([vehicle.pk])
        return inspection

    def update(self, request, *args, **kwargs):
        asset = self.get_object()
        if not rights.may_change(request.user, asset):
            raise PermissionDenied("Keine Berechtigung, dieses Stück zu ändern.")
        serializer = AssetUpdateSerializer(asset, data=request.data, partial=kwargs.get("partial", False))
        serializer.is_valid(raise_exception=True)
        serializer.save()
        if "status" in serializer.validated_data:
            recompute([asset.pk])
        return Response(AssetDetailSerializer(asset, context=self.get_serializer_context()).data)

    @action(detail=False, methods=["get"])
    def lookup(self, request):
        """Finden-Modus: Barcode, Inventar-, Serien- oder Stücknummer → genau ein Stück."""
        code = (request.query_params.get("code") or "").strip()
        if not code:
            raise NotFound("Kein Code angegeben.")
        qs = self.get_queryset()
        for field in ("barcode", "barcode2", "inventory_number", "number", "serial_number"):
            matches = list(qs.filter(**{f"{field}__iexact": code})[:2])
            if len(matches) == 1:
                return Response(AssetDetailSerializer(matches[0], context=self.get_serializer_context()).data)
        # So, wie die Nummer überall angezeigt wird: „<Gruppe>-<Nummer>“, z. B. GAS-0004
        group_code, _, number = code.partition("-")
        if number and group_code.isalpha():
            matches = list(qs.filter(group__code__iexact=group_code, number__iexact=number.strip())[:2])
            if len(matches) == 1:
                return Response(AssetDetailSerializer(matches[0], context=self.get_serializer_context()).data)
        raise NotFound(f"Kein Stück mit „{code}“ gefunden.")

    @action(detail=True, methods=["post"])
    def assign(self, request, pk=None):
        """Stück einer Person zuteilen (Ausgabe). Fahrzeugzuordnung wird dabei gelöst."""
        asset = self.get_object()
        if not rights.may_change(request.user, asset):
            raise PermissionDenied("Keine Berechtigung, dieses Stück auszugeben.")
        data = AssignSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        member = get_object_or_404(Member, pk=data.validated_data["member"])
        if asset.bundle_id and not request.data.get("single"):  # Set: alle Stücke gehen zusammen raus
            from equipment.api.sets import assign_set

            assign_set(asset.bundle, request.user, member, data.validated_data.get("date"))
            asset.refresh_from_db()
            return Response(AssetDetailSerializer(asset, context=self.get_serializer_context()).data)
        asset.member = member
        asset.assigned_since = data.validated_data.get("date") or date.today()
        asset.vehicle = None
        asset.compartment = ""
        asset.save(update_fields=["member", "assigned_since", "vehicle", "compartment", "updated_at"])
        return Response(AssetDetailSerializer(asset, context=self.get_serializer_context()).data)

    @action(detail=True, methods=["post"])
    def release(self, request, pk=None):
        """Rücknahme: Zuteilung an die Person beenden."""
        asset = self.get_object()
        if not rights.may_change(request.user, asset):
            raise PermissionDenied("Keine Berechtigung, dieses Stück zurückzunehmen.")
        if asset.bundle_id and not request.data.get("single"):
            from equipment.api.sets import assign_set

            assign_set(asset.bundle, request.user, None, None)
            asset.refresh_from_db()
            return Response(AssetDetailSerializer(asset, context=self.get_serializer_context()).data)
        asset.member = None
        asset.assigned_since = None
        asset.save(update_fields=["member", "assigned_since", "updated_at"])
        return Response(AssetDetailSerializer(asset, context=self.get_serializer_context()).data)

    def create(self, request, *args, **kwargs):
        """Neues Stück (Phase H) - auch "wie Stück X" (``copy_from``): übernimmt alle Angaben außer den eindeutigen."""
        data = AssetCreateSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        values = dict(data.validated_data)
        template = values.pop("copy_from", None)
        if template is not None:
            if not rights.filter_visible(Asset.objects.filter(pk=template.pk), request.user).exists():
                raise NotFound("Vorlage nicht gefunden.")
            copied = {name: getattr(template, name) for name in COPY_FIELDS}
            copied.update({"group": template.group, "department": template.department})
            copied.update(values)  # nur mitgesendete Felder - auch bewusst geleerte
            values = copied
        if values.get("vehicle") is not None:
            values.setdefault("assigned_since", date.today())
        else:
            values["compartment"] = ""
        group = values["group"]
        department = values.get("department")
        if not rights.may_create(request.user, department.pk if department else None, group.pk):
            raise PermissionDenied("Keine Berechtigung, in dieser Gerätegruppe Stücke anzulegen.")
        asset = Asset(**values, copied_from=template)
        asset.status = asset.status or Asset.Status.READY
        asset.save()
        recompute([asset.pk])
        return Response(AssetDetailSerializer(asset, context=self.get_serializer_context()).data, status=201)

    @action(detail=True, methods=["post"])
    def retire(self, request, pk=None):
        """Aussondern (bleibt mit Historie erhalten; keine Fälligkeiten mehr)."""
        asset = self.get_object()
        if not rights.may_change(request.user, asset):
            raise PermissionDenied("Keine Berechtigung, dieses Stück auszusondern.")
        data = RetireSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        asset.status = Asset.Status.RETIRED
        asset.retired_at = data.validated_data.get("date") or date.today()
        asset.retired_reason = data.validated_data.get("reason", "").strip()
        asset.member = None  # ausgesondert = weder bei einer Person noch auf einem Fahrzeug
        asset.assigned_since = None
        asset.vehicle = None
        asset.compartment = ""
        asset.save()
        recompute([asset.pk])
        return Response(AssetDetailSerializer(asset, context=self.get_serializer_context()).data)

    @action(detail=True, methods=["post"])
    def reactivate(self, request, pk=None):
        asset = self.get_object()
        if not rights.may_change(request.user, asset):
            raise PermissionDenied("Keine Berechtigung, dieses Stück zu ändern.")
        if asset.status != Asset.Status.RETIRED:
            raise ValidationError({"detail": "Das Stück ist nicht ausgesondert."})
        asset.status = Asset.Status.READY
        asset.retired_at = None
        asset.retired_reason = ""
        asset.save(update_fields=["status", "retired_at", "retired_reason", "updated_at"])
        recompute([asset.pk])
        return Response(AssetDetailSerializer(asset, context=self.get_serializer_context()).data)

    @action(detail=True, methods=["get"], url_path="inspection-types")
    def inspection_types(self, request, pk=None):
        """Prüfarten der Gerätegruppe mit Prüfvorlage; die fälligste zuerst."""
        asset = self.get_object()
        due = {s.code.upper(): s.due_date for s in asset.schedules.all()}
        types = sorted(types_for(asset), key=lambda t: (due.get(t.code.upper()) or date.max, t.name))
        data = InspectionTypeSerializer(types, many=True).data
        for row in data:
            due_date = due.get(row["code"].upper())
            row["due_date"] = due_date.isoformat() if due_date else None
        return Response(data)

    @action(detail=True, methods=["post"])
    def inspect(self, request, pk=None):
        """Prüfung erfassen: offener Termin wird zum Ergebnis, sonst neuer Eintrag."""
        asset = self.get_object()
        if not rights.may_inspect(request.user, asset):
            raise PermissionDenied("Keine Berechtigung, dieses Stück zu prüfen.")
        data = InspectRequestSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        values = data.validated_data
        try:
            inspection = record(
                asset,
                request.user,
                inspection_type=values["type"],
                date=values["date"],
                result=values["result"],
                place=values["place"],
                notes=values["notes"],
                values=values["values"],
                mark_defect=values["mark_defect"],
            )
        except InspectionError as exc:
            raise ValidationError({"detail": str(exc)}) from exc
        if values.get("place_contact") is not None:  # Prüfstelle aus dem Adressbuch
            inspection.place_contact = values["place_contact"]
            inspection.place = inspection.place or values["place_contact"].display_name[:100]
            inspection.save(update_fields=["place_contact", "place", "updated_at"])
        asset.refresh_from_db()
        payload = AssetDetailSerializer(asset, context=self.get_serializer_context()).data
        payload["recorded"] = InspectionSerializer(inspection).data
        return Response(payload, status=201)

    @action(detail=True, methods=["post"])
    def repair(self, request, pk=None):
        """Reparatur erfassen (MPF ``<G>_REPA``): was, wann, wo/Firma, Bemerkung; erledigt → wieder einsatzbereit."""
        asset = self.get_object()
        if not rights.may_inspect(request.user, asset):
            raise PermissionDenied("Keine Berechtigung, für dieses Stück eine Reparatur zu erfassen.")
        data = RepairSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        values = data.validated_data
        if asset.status == Asset.Status.RETIRED:
            raise ValidationError({"detail": "Ausgesonderte Stücke werden nicht mehr repariert."})
        with transaction.atomic():
            repair = AssetInspection.objects.create(
                asset=asset,
                kind=InspectionType.Kind.REPAIR,
                code="REPA",
                title=values["title"].strip()[:40],
                date=values["date"],
                result=AssetInspection.Result.PASSED if values["done"] else AssetInspection.Result.FAILED,
                performed_by=inspector_sign(request.user),
                place=values["place"].strip()[:60],
                notes=values["notes"],
                created_by=request.user,
            )
            if values["done"] and asset.status in (Asset.Status.DEFECT, Asset.Status.WORKSHOP):
                asset.status = Asset.Status.READY
                asset.save(update_fields=["status", "updated_at"])
            from equipment.workshops import after_inspection

            after_inspection(repair)
        asset.refresh_from_db()
        payload = AssetDetailSerializer(asset, context=self.get_serializer_context()).data
        payload["recorded"] = InspectionSerializer(repair).data
        return Response(payload, status=201)

    @action(detail=False, methods=["post"], url_path="inspect-bulk")
    def inspect_bulk(self, request):
        """Serienprüfung: dieselbe Prüfart für viele Stücke (ohne Messwerte). Ergebnis je Stück."""
        data = BulkInspectRequestSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        values = data.validated_data
        assets = {a.pk: a for a in self.get_queryset().filter(pk__in=values["assets"])}
        results = []
        for asset_id in values["assets"]:
            asset = assets.get(asset_id)
            if asset is None:
                results.append({"asset": asset_id, "status": "error", "error": "Stück nicht gefunden."})
                continue
            if not rights.may_inspect(request.user, asset):
                results.append({"asset": asset_id, "status": "error", "error": "Keine Berechtigung."})
                continue
            inspection_type = InspectionType.objects.filter(
                group_id=asset.group_id, code__iexact=values["code"]
            ).first()
            if inspection_type is None:
                results.append(
                    {
                        "asset": asset_id,
                        "status": "error",
                        "error": f"Prüfart {values['code']} gibt es für diese Gerätegruppe nicht.",
                    }
                )
                continue
            try:
                inspection = record(
                    asset,
                    request.user,
                    inspection_type=inspection_type,
                    date=values["date"],
                    result=values["result"],
                    place=values["place"],
                    notes=values["notes"],
                )
            except InspectionError as exc:
                results.append({"asset": asset_id, "status": "error", "error": str(exc)})
                continue
            results.append({"asset": asset_id, "status": "recorded", "inspection": inspection.pk})
        return Response({"results": results, "recorded": sum(1 for r in results if r["status"] == "recorded")})


class DueViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    """Fälligkeitsliste: eine Zeile je Stück x Prüfart, filter- und gruppierbar, mit Kennzahlen und Facetten."""

    permission_classes = [IsAuthenticated]
    serializer_class = DueRowSerializer
    filter_backends = []

    def _today(self):
        raw = self.request.query_params.get("today")
        try:
            return date.fromisoformat(raw) if raw else date.today()
        except ValueError:
            return date.today()

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["today"] = self._today()
        return context

    def _base(self, *, skip=()):
        user = self.request.user
        if not rights.may_view(user, rights.VIEW_INSPECTIONS):
            raise PermissionDenied("Keine Berechtigung für Prüffristen.")
        qs = rights.filter_visible(InspectionSchedule.objects.all(), user, prefix="asset__").exclude(
            asset__status=Asset.Status.RETIRED
        )
        params = self.request.query_params
        if "group" not in skip and params.get("group"):
            qs = qs.filter(asset__group__code__in=_csv_values(params["group"]))
        if "type" not in skip and params.get("type"):
            qs = qs.filter(title__in=params.getlist("type"))
        if "status" not in skip and params.get("status"):
            qs = qs.filter(asset__status__in=_csv_values(params["status"]))
        if params.get("member"):
            qs = qs.filter(asset__member_id=params["member"])
        if params.get("vehicle"):
            qs = qs.filter(asset__vehicle_id=params["vehicle"])
        # Nicht ``department``: das setzt das Frontend bei jedem GET als aktive Abteilung. Geräte gehören meist der
        # Einsatzabteilung und werden auch von JF/KF genutzt - die Rechte grenzen bereits ein. Nur bewusst filtern:
        if params.get("asset_department"):
            qs = qs.filter(asset__department_id=params["asset_department"])
        if params.get("workshop", "").isdigit():  # Prüfliste einer Werkstatt: nur die Stücke, für die sie zuständig ist
            from equipment.models import Workshop
            from equipment.workshops import responsible_q

            workshop = Workshop.objects.filter(pk=params["workshop"]).first()
            qs = qs.filter(asset__in=Asset.objects.filter(responsible_q(workshop))) if workshop else qs.none()
        if params.get("q"):
            qs = _search(qs, params["q"].strip(), prefix="asset__")
        if params.get("ids"):
            qs = qs.filter(pk__in=[int(i) for i in _csv_values(params["ids"]) if i.isdigit()])
        return qs

    def _ordering(self, group_by):
        """Zeilen in derselben Reihenfolge wie die Abschnitte (``section_of``), unabhängig davon, wie die
        Datenbank leere Werte sortiert - sonst landen Zeilen eines Abschnitts erst auf späteren Seiten."""
        return {
            "due": ["due_date", "asset__name", "asset__number"],
            "location": [
                "location_rank",
                Lower("asset__vehicle__name"),
                Lower("asset__vehicle__plate"),
                Lower("asset__compartment"),
                Lower("asset__location"),
                "asset__member__lastname",
                "asset__member__name",
                "due_date",
            ],
            "member": [
                "member_rank",
                Lower("asset__member__name"),
                Lower("asset__member__lastname"),
                "asset__member_id",
                "due_date",
            ],
            "group": ["asset__group__sort_order", "asset__group__name", "due_date"],
            "type": ["title", "due_date"],
        }[group_by]

    def _group_by(self):
        value = self.request.query_params.get("group_by", "due")
        return value if value in GROUP_BY else "due"

    def get_queryset(self):
        qs = self._base()
        bucket = self.request.query_params.get("bucket")
        if bucket:
            qs = qs.filter(**bucket_range(bucket, self._today()))
        return (
            _ranked(qs)
            .select_related("asset__group", "asset__member", "asset__vehicle", "type")
            .order_by(*self._ordering(self._group_by()), "pk")
        )

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        group_by = self._group_by()
        for row in response.data["results"]:
            row["section"] = section_of(row, group_by)
        return response

    @action(detail=False, methods=["get"])
    def summary(self, request):
        """Kennzahlen (ohne Fälligkeitsfilter), Abschnittszähler für die gewählte Gruppierung und Facetten."""
        today = self._today()
        group_by = self._group_by()
        bucket = request.query_params.get("bucket")
        kpis = Counter(bucket_for(due, today) for due in self._base().values_list("due_date", flat=True))
        cumulative = {
            "overdue": kpis["overdue"],
            "7": kpis["7"],
            "30": kpis["7"] + kpis["30"],
            "90": kpis["7"] + kpis["30"] + kpis["90"],
            "later": kpis["later"],
        }

        rows = self._base()
        if bucket:
            rows = rows.filter(**bucket_range(bucket, today))
        sections = Counter()
        labels = {}
        for row in DueRowSerializer(
            rows.select_related("asset__group", "asset__member", "asset__vehicle"), many=True, context={"today": today}
        ).data:
            section = section_of(row, group_by)
            sections[section["key"]] += 1
            labels[section["key"]] = section
        ordered = [
            {**labels[key], "count": count}
            for key, count in sorted(sections.items(), key=lambda item: labels[item[0]]["order"])
        ]

        def facet(skip, field):
            qs = self._base(skip={skip})
            if bucket:
                qs = qs.filter(**bucket_range(bucket, today))
            return list(qs.values(field).annotate(count=Count("pk")).order_by("-count"))

        groups = {g.code: g.name for g in EquipmentGroup.objects.all()}
        status_labels = dict(Asset.Status.choices)
        return Response(
            {
                "today": today,
                "total": sum(kpis.values()),
                "kpis": [
                    {"key": key, "label": label, "count": cumulative[key]} for key, label in BUCKETS if key != "later"
                ],
                "sections": ordered,
                "facets": {
                    "group": [
                        {
                            "value": f["asset__group__code"],
                            "label": groups.get(f["asset__group__code"], f["asset__group__code"]),
                            "count": f["count"],
                        }
                        for f in facet("group", "asset__group__code")
                    ],
                    "type": [
                        {"value": f["title"], "label": f["title"], "count": f["count"]} for f in facet("type", "title")
                    ][:40],
                    "status": [
                        {
                            "value": f["asset__status"],
                            "label": status_labels.get(f["asset__status"], f["asset__status"]),
                            "count": f["count"],
                        }
                        for f in facet("status", "asset__status")
                    ],
                },
            }
        )

    @action(detail=False, methods=["get"])
    def export(self, request):
        """CSV der aktuellen Auswahl, sortiert als Laufweg (Fahrzeug → Geräteraum → Standort → Person)."""
        qs = self.get_queryset().order_by(*self._ordering("location"), "pk")  # get_queryset liefert die Ränge mit
        ids = _csv_values(request.query_params.get("ids"))
        if ids:
            qs = qs.filter(pk__in=ids)
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = 'attachment; filename="pruefliste.csv"'
        response.write("﻿")
        writer = csv.writer(response, delimiter=";")
        writer.writerow(
            ["Fällig", "Prüfung", "Gruppe", "Bezeichnung", "Nr.", "Größe", "Barcode", "Ort", "Geräteraum", "Person"]
        )
        for row in qs:
            asset = row.asset
            writer.writerow(
                [
                    row.due_date.strftime("%d.%m.%Y"),
                    row.title,
                    asset.group.name,
                    asset.name,
                    asset.number,
                    asset.size,
                    asset.barcode,
                    asset.vehicle.name if asset.vehicle else asset.location,
                    asset.compartment,
                    asset.member.get_full_name() if asset.member else "",
                ]
            )
        return response


def _ranked(qs):
    """Abschnittsrang für „Standort“ (Fahrzeug → Standort → bei Personen → ohne) und „Person“ (zugeteilt → keine)."""
    return qs.annotate(
        location_rank=Case(
            When(asset__vehicle__isnull=False, then=Value(0)),
            When(~Q(asset__location=""), then=Value(1)),
            When(asset__member__isnull=False, then=Value(2)),
            default=Value(3),
            output_field=IntegerField(),
        ),
        member_rank=Case(
            When(asset__member__isnull=False, then=Value(0)), default=Value(1), output_field=IntegerField()
        ),
    )


BUCKET_ORDER = {key: index for index, (key, _label) in enumerate(BUCKETS)}
BUCKET_LABELS = dict(BUCKETS)


def section_of(row, group_by):
    """Abschnitt einer Zeile für die gewählte Gruppierung: ``key``, ``label``, ``order`` (Sortierung der Abschnitte)."""
    asset = row["asset"]
    if group_by == "location":
        if asset["vehicle"]:
            vehicle = asset["vehicle"]
            label = " · ".join(filter(None, [vehicle["name"], vehicle.get("plate"), asset["compartment"]]))
            return {"key": f"v:{vehicle['id']}:{asset['compartment']}", "label": label, "order": (0, label.lower())}
        if asset["location"]:
            return {
                "key": f"l:{asset['location']}",
                "label": asset["location"],
                "order": (1, asset["location"].lower()),
            }
        if asset["member"]:
            return {"key": "persons", "label": "Bei Personen", "order": (2, "")}
        return {"key": "none", "label": "Ohne Standort", "order": (3, "")}
    if group_by == "member":
        if asset["member"]:
            name = asset["member"]["name"]
            return {"key": f"m:{asset['member']['id']}", "label": name, "order": (0, name.lower())}
        return {"key": "none", "label": "Keiner Person zugeteilt", "order": (1, "")}
    if group_by == "group":
        return {
            "key": f"g:{asset['group']['code']}",
            "label": asset["group"]["name"],
            "order": (0, asset["group"]["name"].lower()),
        }
    if group_by == "type":
        return {"key": f"t:{row['title']}", "label": row["title"], "order": (0, row["title"].lower())}
    bucket = row["bucket"]
    return {"key": bucket, "label": BUCKET_LABELS[bucket], "order": (BUCKET_ORDER[bucket], "")}
