"""Stammdaten: Prüfarten je Gerätegruppe mit Intervall und Prüfvorlage (MPF ``PAR_PRUEF`` + ``PAR_PRUEF_WERTE_L2``)."""

from django.db.models import Count, Q
from rest_framework import serializers, viewsets
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated

from equipment.api import permissions as rights
from equipment.models import Article, Asset, EquipmentGroup, InspectionType

KINDS = {"numeric", "boolean", "text"}
# Längen in MPF (PAR_PRUEF_KURZ / _LANG)
CODE_MAX, NAME_MAX = 10, 40


def _number(value):
    if value in (None, ""):
        return None
    try:
        return float(str(value).replace(",", "."))
    except ValueError as exc:
        raise ValidationError(f"„{value}“ ist keine Zahl.") from exc


def clean_checklist(points):
    if not isinstance(points, list):
        raise ValidationError("Prüfvorlage muss eine Liste sein.")
    cleaned = []
    for index, point in enumerate(points, start=1):
        if not isinstance(point, dict):
            raise ValidationError("Ungültiger Prüfpunkt.")
        label = str(point.get("label") or "").strip()
        if not label:
            raise ValidationError(f"Prüfpunkt {index}: Bezeichnung fehlt.")
        kind = point.get("kind") or "boolean"
        if kind not in KINDS:
            raise ValidationError(f"Prüfpunkt {index}: unbekannte Art „{kind}“.")
        low, high = (_number(point.get("min")), _number(point.get("max"))) if kind == "numeric" else (None, None)
        if low is not None and high is not None and low > high:
            raise ValidationError(f"Prüfpunkt „{label}“: Minimum ist größer als Maximum.")
        cleaned.append(
            {
                "position": index,
                "label": label[:400],
                "kind": kind,
                "unit": str(point.get("unit") or "").strip()[:10] if kind == "numeric" else "",
                "min": "" if low is None else f"{low:g}",
                "max": "" if high is None else f"{high:g}",
                "decimals": point.get("decimals")
                if kind == "numeric" and isinstance(point.get("decimals"), int)
                else None,
            }
        )
    return cleaned


class InspectionTypeEditSerializer(serializers.ModelSerializer):
    group = serializers.SlugRelatedField(slug_field="code", queryset=EquipmentGroup.objects.all())
    interval = serializers.CharField(source="interval_label", read_only=True)
    used_assets = serializers.IntegerField(read_only=True, default=0)
    used_inspections = serializers.IntegerField(read_only=True, default=0)
    articles = serializers.PrimaryKeyRelatedField(many=True, required=False, queryset=Article.objects.all())

    class Meta:
        model = InspectionType
        fields = [
            "id",
            "group",
            "code",
            "name",
            "kind",
            "interval_value",
            "interval_unit",
            "interval",
            "checklist",
            "articles",
            "used_assets",
            "used_inspections",
        ]

    def validate_code(self, value):
        value = value.strip()
        if not value:
            raise ValidationError("Kurzname fehlt.")
        if len(value) > CODE_MAX:
            raise ValidationError(f"Höchstens {CODE_MAX} Zeichen (wie in MPF).")
        return value

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise ValidationError("Bezeichnung fehlt.")
        if len(value) > NAME_MAX:
            raise ValidationError(f"Höchstens {NAME_MAX} Zeichen (wie in MPF).")
        return value

    def validate_checklist(self, value):
        return clean_checklist(value)

    def validate(self, attrs):
        value = attrs.get("interval_value", getattr(self.instance, "interval_value", None))
        unit = attrs.get("interval_unit", getattr(self.instance, "interval_unit", ""))
        if bool(value) != bool(unit):
            raise ValidationError(
                {"interval_value": "Intervall und Einheit gehören zusammen (oder beides leer = nach Gebrauch)."}
            )
        group = attrs.get("group", getattr(self.instance, "group", None))
        code = attrs.get("code", getattr(self.instance, "code", ""))
        clash = InspectionType.objects.filter(group=group, code__iexact=code)
        if self.instance:
            clash = clash.exclude(pk=self.instance.pk)
        if clash.exists():
            raise ValidationError({"code": "Diesen Kurznamen gibt es in der Gerätegruppe schon."})
        if self.instance and "group" in attrs and attrs["group"] != self.instance.group:
            raise ValidationError({"group": "Die Gerätegruppe einer Prüfart lässt sich nicht ändern."})
        foreign = [a for a in attrs.get("articles", []) if a.group_id != getattr(group, "pk", None)]
        if foreign:
            raise ValidationError({"articles": f"„{foreign[0]}“ gehört zu einer anderen Gerätegruppe."})
        return attrs


class InspectionTypeViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated]
    serializer_class = InspectionTypeEditSerializer
    pagination_class = None

    def get_queryset(self):
        if not rights.may_view(self.request.user):
            return InspectionType.objects.none()
        qs = InspectionType.objects.select_related("group").prefetch_related("articles").annotate(
            used_inspections=Count("inspections", distinct=True),
            used_assets=Count(
                "schedules__asset", filter=~Q(schedules__asset__status=Asset.Status.RETIRED), distinct=True
            ),
        )
        group = self.request.query_params.get("group")
        return qs.filter(group__code=group) if group else qs

    def _require(self, codename):
        if not self.request.user.has_perm(f"equipment.{codename}_inspectiontype"):
            raise PermissionDenied("Keine Berechtigung, Prüfarten zu pflegen.")

    def perform_create(self, serializer):
        self._require("add")
        serializer.save()

    def perform_update(self, serializer):
        self._require("change")
        serializer.save()

    def perform_destroy(self, instance):
        self._require("delete")
        if instance.inspections.exists():
            raise ValidationError(
                {
                    "detail": "Diese Prüfart wurde schon verwendet und bleibt für den Verlauf erhalten. Bitte nur umbenennen."
                }
            )
        instance.delete()
