"""Saved list filters per user and department (UX-02.3)."""

import re

from rest_framework import mixins, serializers, status, viewsets
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from departments.models import Department
from portal.permissions import StaffAccountRequired
from users.models import ListPreference, SavedListView

_SORT_FIELD = re.compile(r"^[a-z_]{1,40}(\.[a-z0-9_]{1,50})?$")


def _optional_id(value):
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise serializers.ValidationError("Ungültige Kennung.")
    return value


def _gender(value):
    if value in (None, ""):
        return ""
    if not isinstance(value, str) or len(value) > 10:
        raise serializers.ValidationError("Ungültiger Wert.")
    return value


def _rows(value):
    if value not in (10, 20, 50, 100):
        raise serializers.ValidationError("Erlaubt sind 10, 20, 50 oder 100 Zeilen.")
    return value


def _sort_field(value):
    if not isinstance(value, str) or not _SORT_FIELD.match(value):
        raise serializers.ValidationError("Ungültiges Sortierfeld.")
    return value


def _sort_order(value):
    if value not in (1, -1):
        raise serializers.ValidationError("Sortierung ist 1 oder -1.")
    return value


_COLUMN = re.compile(r"^[A-Za-z][A-Za-z_]{0,39}(\.[a-z0-9_]{1,50})?$")
_FILTER = re.compile(r"^[A-Za-z][A-Za-z_]{0,39}(\.[a-z0-9_]{1,50}){0,2}$")


def _columns(value):
    if not isinstance(value, list) or len(value) > 60:
        raise serializers.ValidationError("Spalten als Liste mit höchstens 60 Einträgen angeben.")
    if not all(isinstance(key, str) and _COLUMN.match(key) for key in value) or len(set(value)) != len(value):
        raise serializers.ValidationError("Ungültige Spalte.")
    return value


def _is_free_text(key):
    """Whether the filter ``key`` takes typed text, which may contain names."""
    from members.models import MemberFieldDefinition

    if key == "city":
        return True
    prefix, _, field = key.partition(".")
    if prefix != "extra" or "." in field:
        return False
    text_types = (MemberFieldDefinition.FieldType.TEXT, MemberFieldDefinition.FieldType.TEXTAREA)
    return not MemberFieldDefinition.objects.filter(key=field).exclude(field_type__in=text_types).exists()


def _filters(value):
    if not isinstance(value, dict) or len(value) > 60:
        raise serializers.ValidationError("Filter als Objekt mit höchstens 60 Einträgen angeben.")
    for key, entry in value.items():
        if not _FILTER.match(key) or not isinstance(entry, str) or not 0 < len(entry) <= 500:
            raise serializers.ValidationError("Ungültiger Filter.")
        if key in ("search", "name", "lastname") or _is_free_text(key):
            raise serializers.ValidationError(f"Suchtexte werden nicht gespeichert: {key}.")
    return value


def _active_view(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-z0-9]{1,20}", value):
        raise serializers.ValidationError("Ungültige Ansicht.")
    return value


# Allowed keys per view. Search texts are deliberately absent: they may contain names.
VIEW_FIELDS = {
    "members": {
        "status": _optional_id,
        "group": _optional_id,
        "gender": _gender,
        "rows": _rows,
        "sortField": _sort_field,
        "sortOrder": _sort_order,
        "columns": _columns,
        "filters": _filters,
        "activeView": _active_view,
    },
}


class ListPreferenceSerializer(serializers.Serializer):
    view = serializers.ChoiceField(choices=sorted(VIEW_FIELDS))
    department = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    data = serializers.DictField()

    def validate_department(self, value):
        if value is not None and not Department.objects.filter(pk=value).exists():
            raise serializers.ValidationError("Abteilung nicht gefunden.")
        return value

    def validate(self, attrs):
        fields = VIEW_FIELDS[attrs["view"]]
        unknown = sorted(set(attrs["data"]) - set(fields))
        if unknown:
            raise serializers.ValidationError({"data": f"Nicht speicherbar: {', '.join(unknown)}."})
        cleaned, errors = {}, {}
        for key, value in attrs["data"].items():
            try:
                cleaned[key] = fields[key](value)
            except serializers.ValidationError as exc:
                errors[key] = exc.detail
        if errors:
            raise serializers.ValidationError({"data": errors})
        attrs["data"] = cleaned
        return attrs


class OwnListSettingsMixin:
    """Own layout data only, so no model or department permission applies; portal accounts stay
    excluded (StaffAccountRequired), which is why the default permission classes are replaced.
    """

    permission_classes = [IsAuthenticated, StaffAccountRequired]

    def _department(self, raw):
        if raw in (None, "", "null"):
            return None
        try:
            return int(raw)
        except (TypeError, ValueError) as exc:
            raise serializers.ValidationError({"department": "Ungültige Abteilung."}) from exc


class ListPreferenceViewSet(OwnListSettingsMixin, viewsets.ViewSet):
    """Read and save the signed-in account's own list settings."""

    def list(self, request):
        view = request.query_params.get("view", "")
        if view not in VIEW_FIELDS:
            return Response({"view": "Unbekannte Ansicht."}, status=status.HTTP_400_BAD_REQUEST)
        department = self._department(request.query_params.get("department"))
        preference = ListPreference.objects.filter(user=request.user, view=view, department_id=department).first()
        return Response({"view": view, "department": department, "data": preference.data if preference else {}})

    def create(self, request):
        serializer = ListPreferenceSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data
        department = values.get("department")
        preference, _ = ListPreference.objects.update_or_create(
            user=request.user, view=values["view"], department_id=department, defaults={"data": values["data"]}
        )
        return Response({"view": preference.view, "department": department, "data": preference.data})


class SavedListViewSerializer(ListPreferenceSerializer):
    """A named view; ``view`` and ``department`` are fixed once it exists."""

    MAX_PER_LIST = 30

    id = serializers.IntegerField(read_only=True)
    name = serializers.CharField(max_length=60)

    def validate(self, attrs):
        if self.instance is not None:
            attrs["view"] = self.instance.view
            attrs["department"] = self.instance.department_id
        if "data" in attrs:
            attrs = super().validate(attrs)
        siblings = SavedListView.objects.filter(
            user=self.context["request"].user, view=attrs["view"], department_id=attrs.get("department")
        )
        if self.instance is None and siblings.count() >= self.MAX_PER_LIST:
            raise serializers.ValidationError({"name": f"Mehr als {self.MAX_PER_LIST} Ansichten sind nicht möglich."})
        if self.instance is not None:
            siblings = siblings.exclude(pk=self.instance.pk)
        if "name" in attrs and siblings.filter(name__iexact=attrs["name"]).exists():
            raise serializers.ValidationError({"name": "Eine Ansicht mit diesem Namen gibt es schon."})
        return attrs

    def create(self, validated_data):
        return SavedListView.objects.create(
            user=self.context["request"].user,
            view=validated_data["view"],
            department_id=validated_data.get("department"),
            name=validated_data["name"],
            data=validated_data["data"],
        )

    def update(self, instance, validated_data):
        instance.name = validated_data.get("name", instance.name)
        instance.data = validated_data.get("data", instance.data)
        instance.save(update_fields=["name", "data", "updated_at"])
        return instance

    def to_representation(self, instance):
        return {
            "id": instance.pk,
            "view": instance.view,
            "department": instance.department_id,
            "name": instance.name,
            "data": instance.data,
        }


class SavedListViewViewSet(
    OwnListSettingsMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    mixins.DestroyModelMixin,
    mixins.ListModelMixin,
    viewsets.GenericViewSet,
):
    """The signed-in account's own named table views."""

    serializer_class = SavedListViewSerializer
    queryset = SavedListView.objects.none()
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_queryset(self):
        views = SavedListView.objects.filter(user=self.request.user)
        if self.action != "list":
            return views
        return views.filter(
            view=self.request.query_params.get("view", ""),
            department_id=self._department(self.request.query_params.get("department")),
        )
