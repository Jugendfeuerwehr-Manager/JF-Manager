"""Saved list filters per user and department (UX-02.3)."""

import re

from django.db.models import Q
from rest_framework import mixins, serializers, status, viewsets
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from departments.models import Department
from portal.invitations import departments_with_permission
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


# View -> (right to read the list, right to share views of it); both count per department.
SHARED_VIEW_RIGHTS = {"members": ("members.view_member", "members.manage_member_table")}


def _has_right(user, permission, department_id):
    """Without a department ("Alle Abteilungen") the right is needed organisation-wide."""
    departments = departments_with_permission(user, permission)
    return departments is None or department_id in departments


def may_share_views(user, view, department_id):
    return _has_right(user, SHARED_VIEW_RIGHTS[view][1], department_id)


def may_see_shared_views(user, view, department_id):
    if department_id is None:
        scope = departments_with_permission(user, SHARED_VIEW_RIGHTS[view][0])
        return scope is None or bool(scope)
    return _has_right(user, SHARED_VIEW_RIGHTS[view][0], department_id)


class SavedListViewSerializer(ListPreferenceSerializer):
    """A named view; ``view`` and ``department`` are fixed once it exists.

    ``shared`` moves a view between the own account and everybody in the department.
    """

    MAX_PER_LIST = 30

    id = serializers.IntegerField(read_only=True)
    name = serializers.CharField(max_length=60)
    shared = serializers.BooleanField(required=False)

    def _shared(self, attrs):
        return attrs.get("shared", self.instance is not None and self.instance.user_id is None)

    def validate(self, attrs):
        if self.instance is not None:
            attrs["view"] = self.instance.view
            attrs["department"] = self.instance.department_id
        if "data" in attrs:
            attrs = super().validate(attrs)
        user = self.context["request"].user
        shared = self._shared(attrs)
        if shared and not may_share_views(user, attrs["view"], attrs.get("department")):
            raise PermissionDenied("Du darfst Ansichten hier nicht für andere freigeben.")
        siblings = SavedListView.objects.filter(
            user=None if shared else user, view=attrs["view"], department_id=attrs.get("department")
        )
        if self.instance is not None:
            siblings = siblings.exclude(pk=self.instance.pk)
        if siblings.count() >= self.MAX_PER_LIST:
            raise serializers.ValidationError({"name": f"Mehr als {self.MAX_PER_LIST} Ansichten sind nicht möglich."})
        name = attrs.get("name", self.instance.name if self.instance else "")
        if siblings.filter(name__iexact=name).exists():
            raise serializers.ValidationError({"name": "Eine Ansicht mit diesem Namen gibt es schon."})
        return attrs

    def create(self, validated_data):
        return SavedListView.objects.create(
            user=None if validated_data.get("shared") else self.context["request"].user,
            view=validated_data["view"],
            department_id=validated_data.get("department"),
            name=validated_data["name"],
            data=validated_data["data"],
        )

    def update(self, instance, validated_data):
        instance.name = validated_data.get("name", instance.name)
        instance.data = validated_data.get("data", instance.data)
        if "shared" in validated_data:
            instance.user = None if validated_data["shared"] else self.context["request"].user
        instance.save(update_fields=["user", "name", "data", "updated_at"])
        return instance

    def to_representation(self, instance):
        return {
            "id": instance.pk,
            "view": instance.view,
            "department": instance.department_id,
            "name": instance.name,
            "shared": instance.user_id is None,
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
    """Own named table views and those shared in the department.

    Everybody who reads the list there sees a shared view; changing it needs the sharing right.
    """

    serializer_class = SavedListViewSerializer
    queryset = SavedListView.objects.none()
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_queryset(self):
        user = self.request.user
        if self.action != "list":
            return SavedListView.objects.filter(Q(user=user) | Q(user__isnull=True))
        view = self.request.query_params.get("view", "")
        if view not in SHARED_VIEW_RIGHTS:
            return SavedListView.objects.none()
        department = self._department(self.request.query_params.get("department"))
        owner = Q(user=user)
        if may_see_shared_views(user, view, department):
            owner |= Q(user__isnull=True)
        return SavedListView.objects.filter(owner, view=view, department_id=department)

    def check_object_permissions(self, request, obj):
        super().check_object_permissions(request, obj)
        if obj.user_id is not None or may_share_views(request.user, obj.view, obj.department_id):
            return
        # Whoever does not even see the view learns nothing about it.
        if not may_see_shared_views(request.user, obj.view, obj.department_id):
            raise NotFound
        raise PermissionDenied("Freigegebene Ansichten ändert nur, wer sie auch freigeben darf.")
