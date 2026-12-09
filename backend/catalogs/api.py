"""Auswahllisten pflegen und als Vorschläge in Formularen nutzen."""

from django.db import transaction
from django.db.models import Count, Max
from rest_framework import mixins, serializers, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from catalogs.lists import SECTION_ORDER, asset_usage, describe, known_keys, rename_on_assets
from catalogs.models import ValueListEntry

CHANGE = "catalogs.change_valuelistentry"


class EntrySerializer(serializers.ModelSerializer):
    class Meta:
        model = ValueListEntry
        fields = ["id", "list_key", "value", "sort_order"]
        read_only_fields = ["sort_order"]

    def validate_value(self, value):
        value = value.strip()
        if not value:
            raise ValidationError("Bitte einen Wert eingeben.")
        return value

    def validate_list_key(self, value):
        return value.strip().upper()[:100]


class ValueListViewSet(
    mixins.ListModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    """``/catalogs/values/?list=GSO_TYP``: Werte einer Liste; Pflege mit dem Recht „Auswahllisten ändern“."""

    permission_classes = [IsAuthenticated]
    serializer_class = EntrySerializer
    pagination_class = None

    def get_queryset(self):
        qs = ValueListEntry.objects.all()
        key = self.request.query_params.get("list")
        return qs.filter(list_key=key.upper()) if key else qs

    def _require_change(self):
        if not self.request.user.has_perm(CHANGE):
            raise PermissionDenied("Keine Berechtigung, Auswahllisten zu ändern.")

    def list(self, request, *args, **kwargs):
        entries = list(self.get_queryset())
        key = request.query_params.get("list")
        usage = asset_usage(key, [e.value for e in entries]) if key else {}
        data = EntrySerializer(entries, many=True).data
        for row in data:
            row["used"] = usage.get(row["value"])
        return Response({"list": describe(key) if key else None, "values": data})

    def perform_create(self, serializer):
        self._require_change()
        key = serializer.validated_data["list_key"]
        if ValueListEntry.objects.filter(list_key=key, value__iexact=serializer.validated_data["value"]).exists():
            raise ValidationError({"value": "Diesen Wert gibt es in der Liste schon."})
        last = ValueListEntry.objects.filter(list_key=key).aggregate(m=Max("sort_order"))["m"] or 0
        serializer.save(sort_order=last + 1)

    def update(self, request, *args, **kwargs):
        self._require_change()
        entry = self.get_object()
        old = entry.value
        serializer = EntrySerializer(entry, data={"value": request.data.get("value", ""), "list_key": entry.list_key})
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            serializer.save()
            changed = rename_on_assets(entry.list_key, old, entry.value) if request.data.get("apply_to_assets") else 0
        return Response({**EntrySerializer(entry).data, "assets_changed": changed})

    def perform_destroy(self, instance):
        self._require_change()
        instance.delete()

    @action(detail=False, methods=["post"])
    def reorder(self, request):
        self._require_change()
        ids = [int(i) for i in request.data.get("ids", [])]
        entries = ValueListEntry.objects.in_bulk(ids)
        with transaction.atomic():
            for position, pk in enumerate(ids, start=1):
                entry = entries.get(pk)
                if entry and entry.sort_order != position:
                    entry.sort_order = position
                    entry.save(update_fields=["sort_order", "updated_at"])
        return Response({"ok": True})

    @action(detail=False, methods=["get"])
    def lists(self, request):
        """Alle Listen (bekannte und vorhandene) mit Anzahl Werte, gruppiert nach Bereich."""
        counts = dict(ValueListEntry.objects.values_list("list_key").annotate(n=Count("pk")).order_by())
        keys = sorted(set(known_keys()) | set(counts))
        rows = [{**describe(key), "count": counts.get(key, 0)} for key in keys]
        rows.sort(key=lambda r: (SECTION_ORDER.index(r["section"]), r["label"]))
        return Response(rows)

    @action(detail=False, methods=["get"])
    def suggestions(self, request):
        """Vorschläge für Formularfelder: ``?keys=GSO_BEZEICHNUNG,GSO_TYP`` → ``{key: [Werte]}``."""
        keys = [k.strip().upper() for k in request.query_params.get("keys", "").split(",") if k.strip()][:20]
        result = {key: [] for key in keys}
        for entry in ValueListEntry.objects.filter(list_key__in=keys):
            result[entry.list_key].append(entry.value)
        return Response(result)
