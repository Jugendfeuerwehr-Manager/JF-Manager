import json

from django.contrib.auth import get_user_model
from drf_spectacular.utils import extend_schema_field, extend_schema_serializer
from rest_framework import serializers

from jf_manager_backend.media_fields import PrivateAvatarField
from jf_manager_backend.private_media import private_media_url
from membership.models import MembershipEvent

from .field_access import MemberFieldAccessMixin, has_member_right
from .models import Attachment, Event, EventType, Group, GroupPolicy, Member, Parent, Status

User = get_user_model()


class StatusSerializer(serializers.ModelSerializer):
    class Meta:
        model = Status
        fields = ["id", "name", "color", "category", "department", "sort_order"]


class GroupSerializer(serializers.ModelSerializer):
    # Whether a member may be in this group and further groups of its department (GroupPolicy).
    allows_multiple = serializers.SerializerMethodField()

    class Meta:
        model = Group
        fields = ["id", "name", "department", "allows_multiple"]

    def get_allows_multiple(self, obj) -> bool:
        # One query per response: nested serializers share the root's context.
        policies = self.context.get("_group_policies")
        if policies is None:
            policies = dict(GroupPolicy.objects.values_list("department_id", "allow_multiple_groups"))
            self.context["_group_policies"] = policies
        return policies.get(obj.department_id, policies.get(None, False))


class ParentSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(source="get_full_name", read_only=True)

    class Meta:
        model = Parent
        fields = [
            "id",
            "name",
            "lastname",
            "full_name",
            "email",
            "email2",
            "phone",
            "mobile",
            "street",
            "zip_code",
            "city",
            "notes",
            "share_contact_with_coparent",
            "children",
        ]
        read_only_fields = ["id", "full_name"]


def members_in_response(root_instance):
    """All members a response shows, for lookups that run once instead of per member."""
    from members.models import MemberList

    if isinstance(root_instance, Member):
        return [root_instance]
    if isinstance(root_instance, MemberList):
        return list(Member.objects.filter(list_entries__member_list=root_instance).distinct())
    return list(root_instance)


def visible_parent_data(member, context, root_instance):
    """Serialize visible contacts once for all members in the response."""
    request = context.get("request")
    if request is None or not request.user.is_authenticated:
        return []

    if "_visible_parent_data_by_member" not in context:
        from rest_framework.request import clone_request

        from members.api.viewsets.parent_viewsets import ParentViewSet

        members = members_in_response(root_instance)
        parent_data = {item.pk: [] for item in members}
        parent_view = ParentViewSet()
        parent_view.request = clone_request(request, "GET")
        parents = parent_view.get_queryset().filter(children__pk__in=parent_data).distinct()
        for parent in parents:
            serialized = ParentSerializer(parent, context=context).data
            for child in parent.children.all():
                if child.pk in parent_data:
                    parent_data[child.pk].append(serialized)
        context["_visible_parent_data_by_member"] = parent_data

    return context["_visible_parent_data_by_member"].get(member.pk, [])


class MemberQualificationStateSerializer(serializers.Serializer):
    """State of one qualification type for one member (``members.services.member_table``)."""

    type = serializers.IntegerField()
    name = serializers.CharField()
    state = serializers.ChoiceField(choices=["valid", "expiring", "expired"])
    date_expires = serializers.DateField(allow_null=True)
    via = serializers.CharField(allow_null=True, help_text="Higher qualification that includes this one")
    held = serializers.BooleanField(help_text="The member has a record of this type itself")


@extend_schema_serializer(component_name="MemberSummary")
class MemberListSerializer(MemberFieldAccessMixin, serializers.ModelSerializer):
    """Lightweight serializer for list views.

    ``OPTIONAL_FIELDS`` travel only on request (``?include=qualifications,…``): for table columns
    and for the member page, which opens with the row before its own answer arrives.
    """

    OPTIONAL_FIELDS = ("street", "zip_code", "canSwimm", "extra_fields", "qualifications")

    qualifications = serializers.SerializerMethodField()
    extra_fields = serializers.SerializerMethodField()

    status = StatusSerializer(read_only=True)
    groups = GroupSerializer(many=True, read_only=True)
    parents = serializers.SerializerMethodField()
    age = serializers.IntegerField(source="get_age", read_only=True)
    full_name = serializers.CharField(source="get_full_name", read_only=True)
    avatar_url = serializers.SerializerMethodField()
    has_alert = serializers.SerializerMethodField()
    department_ids = serializers.PrimaryKeyRelatedField(source="departments", many=True, read_only=True)

    class Meta:
        model = Member
        fields = [
            "id",
            "name",
            "lastname",
            "full_name",
            "birthday",
            "age",
            "email",
            "phone",
            "mobile",
            "street",
            "zip_code",
            "city",
            "joined",
            "left_at",
            "anonymized_at",
            "gender",
            "status",
            "groups",
            "parents",
            "avatar_url",
            "has_alert",
            "department_ids",
            "canSwimm",
            "extra_fields",
            "qualifications",
        ]
        read_only_fields = ["id", "age", "full_name", "parents", "avatar_url", "has_alert", "anonymized_at"]

    def get_fields(self):
        fields = super().get_fields()
        request = self.context.get("request")
        if request is None:
            return fields
        included = request.query_params.get("include", "").split(",")
        for name in self.OPTIONAL_FIELDS:
            if name not in included:
                fields.pop(name)
        return fields

    @extend_schema_field(serializers.DictField())
    def get_extra_fields(self, obj):
        """Only active fields of the caller's departments; the detail page has the rest."""
        definitions = self.context.get("_visible_extra_fields")
        if definitions is None:
            from departments.mixins import DepartmentScopeViewSetMixin
            from members.services.member_table import visible_definitions

            definitions = visible_definitions(DepartmentScopeViewSetMixin(), self.context["request"].user)
            self.context["_visible_extra_fields"] = definitions
        return {key: value for key, value in (obj.extra_fields or {}).items() if key in definitions}

    @extend_schema_field(MemberQualificationStateSerializer(many=True, allow_null=True))
    def get_qualifications(self, obj):
        """``None`` where the caller may not see the member's qualifications (not the same as none)."""
        from members.services.member_table import VIEW_QUALIFICATION, qualification_overview

        user = self.context["request"].user
        if not has_member_right(user, obj, VIEW_QUALIFICATION, self.context.setdefault("_member_field_rights", {})):
            return None
        overview = self.context.get("_qualification_overview")
        if overview is None:
            root = self.root.instance
            members = [root] if isinstance(root, Member) else root
            overview = qualification_overview([member.pk for member in members])
            self.context["_qualification_overview"] = overview
        return MemberQualificationStateSerializer(overview.get(obj.pk, []), many=True).data

    @extend_schema_field(serializers.URLField(allow_null=True))
    def get_avatar_url(self, obj):
        if obj.avatar:
            request = self.context.get("request")
            if request:
                return private_media_url("member-avatar", obj.pk, request)
        return None

    @extend_schema_field(ParentSerializer(many=True))
    def get_parents(self, obj):
        return visible_parent_data(obj, self.context, self.root.instance)

    @extend_schema_field(serializers.BooleanField())
    def get_has_alert(self, obj):
        try:
            alerts = self.context.get("_attendance_alerts")
            if alerts is None:
                from servicebook.selectors import attendance_alert_member_ids

                members = members_in_response(self.root.instance)
                alerts = attendance_alert_member_ids([member.pk for member in members])
                self.context["_attendance_alerts"] = alerts
            return obj.pk in alerts
        except Exception:
            return False


class MemberDetailSerializer(MemberFieldAccessMixin, serializers.ModelSerializer):
    avatar = PrivateAvatarField(kind="member-avatar", required=False, allow_null=True)
    """Detailed serializer for single member views"""

    status = StatusSerializer(read_only=True)
    status_id = serializers.PrimaryKeyRelatedField(
        queryset=Status.objects.all(), source="status", write_only=True, required=False
    )
    groups = GroupSerializer(many=True, read_only=True)
    parents = serializers.SerializerMethodField()
    age = serializers.IntegerField(source="get_age", read_only=True)
    full_name = serializers.CharField(source="get_full_name", read_only=True)
    avatar_url = serializers.SerializerMethodField()
    has_health_notes = serializers.SerializerMethodField()
    can_manage_parent_notes = serializers.SerializerMethodField()
    anonymize_due = serializers.SerializerMethodField()
    movement = serializers.SerializerMethodField()

    class Meta:
        model = Member
        fields = [
            "id",
            "name",
            "lastname",
            "full_name",
            "birthday",
            "age",
            "email",
            "street",
            "zip_code",
            "city",
            "phone",
            "mobile",
            "notes",
            "joined",
            "left_at",
            "anonymized_at",
            "identityCardNumber",
            "member_number",
            "rank",
            "fit_for_duty",
            "fit_for_respiratory",
            "fit_for_exercise",
            "canSwimm",
            "gender",
            "status",
            "status_id",
            "groups",
            "storage_location",
            "parents",
            "avatar",
            "avatar_url",
            "departments",
            "has_health_notes",
            "can_manage_parent_notes",
            "anonymize_due",
            "movement",
            "extra_fields",
        ]
        read_only_fields = ["id", "age", "full_name", "parents", "avatar_url", "anonymized_at"]

    def get_avatar_url(self, obj):
        if obj.avatar:
            request = self.context.get("request")
            if request:
                return private_media_url("member-avatar", obj.pk, request)
        return None

    def get_has_health_notes(self, obj) -> bool:
        return bool(obj.health_notes)

    def get_can_manage_parent_notes(self, obj) -> bool:
        from members.services.parent_notes import may_manage

        request = self.context.get("request")
        return bool(request) and may_manage(request.user, obj, self.context.setdefault("_member_field_rights", {}))

    def get_anonymize_due(self, obj):
        from members.services.membership_leave import anonymize_due

        return anonymize_due(obj)

    @extend_schema_field(
        {
            "type": "object",
            "properties": {
                "join_kind": {"type": "string", "nullable": True},
                "exit_kind": {"type": "string", "nullable": True},
                "exit_reason": {"type": "string"},
            },
        }
    )
    def get_movement(self, obj):
        """How join and leave date count in the annual report, to prefill the member form."""
        from membership.services.lifecycle import current_exit

        join = None
        if obj.joined is not None:
            join = obj.membership_events.filter(kind__in=MembershipEvent.JOIN_KINDS, date=obj.joined).first()
        leave = current_exit(obj)
        return {
            "join_kind": join.kind if join else None,
            "exit_kind": leave.kind if leave else None,
            "exit_reason": leave.exit_reason if leave else "",
        }

    def get_parents(self, obj):
        return visible_parent_data(obj, self.context, self.root.instance)


class ExtraFieldsField(serializers.JSONField):
    """Additional field values; the member form sends multipart, so a JSON text is accepted too."""

    def to_internal_value(self, data):
        if isinstance(data, str):
            try:
                data = json.loads(data or "{}")
            except ValueError as exc:
                raise serializers.ValidationError("Zusatzangaben konnten nicht gelesen werden.") from exc
        return super().to_internal_value(data)


class GroupIdsField(serializers.Field):
    """Group ids of a member; the member form sends multipart, so a JSON list text is accepted too.

    A JSON text is the only way to send "no group" in multipart (an empty list leaves no field).
    """

    default_error_messages = {
        "invalid": "Gruppen konnten nicht gelesen werden.",
        "does_not_exist": "Unbekannte Gruppe.",
    }

    def get_value(self, dictionary):
        if self.field_name not in dictionary:
            return serializers.empty
        if hasattr(dictionary, "getlist"):
            values = dictionary.getlist(self.field_name)
            return values[0] if len(values) == 1 and str(values[0]).lstrip().startswith("[") else values
        return dictionary[self.field_name]

    def to_internal_value(self, data):
        if isinstance(data, str):
            try:
                data = json.loads(data or "[]")
            except ValueError:
                self.fail("invalid")
        if not isinstance(data, list):
            self.fail("invalid")
        try:
            ids = {int(value) for value in data if value not in ("", None)}
        except (TypeError, ValueError):
            self.fail("invalid")
        groups = list(Group.objects.filter(pk__in=ids))
        if len(groups) != len(ids):
            self.fail("does_not_exist")
        return groups

    def to_representation(self, value):
        return [group.pk for group in value.all()]


class MemberGroupChangeSerializer(serializers.Serializer):
    """Groups to add to and remove from one member (board: a move sends both)."""

    add = serializers.PrimaryKeyRelatedField(queryset=Group.objects.all(), many=True, required=False, default=list)
    remove = serializers.PrimaryKeyRelatedField(queryset=Group.objects.all(), many=True, required=False, default=list)

    def validate(self, attrs):
        if not attrs["add"] and not attrs["remove"]:
            raise serializers.ValidationError("Keine Gruppe angegeben.")
        if {group.pk for group in attrs["add"]} & {group.pk for group in attrs["remove"]}:
            raise serializers.ValidationError("Eine Gruppe kann nicht gleichzeitig hinzugefügt und entfernt werden.")
        return attrs


class MemberCreateUpdateSerializer(MemberFieldAccessMixin, serializers.ModelSerializer):
    """Serializer for create/update operations.

    ``join_kind``, ``exit_kind`` and ``exit_reason`` are no member fields: they say how the
    join and leave date count in the annual report. The viewset hands them to
    ``membership.services.lifecycle`` and leaves them out of the member itself.
    """

    MOVEMENT_FIELDS = ("join_kind", "exit_kind", "exit_reason")

    avatar = PrivateAvatarField(kind="member-avatar", required=False, allow_null=True)
    extra_fields = ExtraFieldsField(required=False)
    groups = GroupIdsField(required=False)
    join_kind = serializers.ChoiceField(
        choices=[(kind.value, kind.label) for kind in MembershipEvent.JOIN_KINDS], required=False, write_only=True
    )
    exit_kind = serializers.ChoiceField(
        choices=[(kind.value, kind.label) for kind in MembershipEvent.EXIT_KINDS], required=False, write_only=True
    )
    exit_reason = serializers.ChoiceField(
        choices=MembershipEvent.ExitReason.choices, required=False, allow_blank=True, write_only=True
    )

    def validate(self, attrs):
        attrs = super().validate(attrs)

        departments = attrs.get("departments", serializers.empty)

        if departments is serializers.empty:
            if self.instance:
                departments = list(self.instance.departments.all())
            else:
                departments = []

        if "groups" in attrs:
            # Checked again when saving (members.services.groups is the only write path).
            from members.services.groups import validate_groups

            validate_groups([department.id for department in departments], attrs["groups"])

        if "extra_fields" in attrs:
            attrs["extra_fields"] = self._clean_extra_fields(attrs["extra_fields"], departments)

        status = attrs.get("status")
        if status is not None and status.department_id not in {None, *(department.id for department in departments)}:
            raise serializers.ValidationError(
                {"status": "Der gewählte Status gehört nicht zu den zugewiesenen Abteilungen."}
            )

        return attrs

    def _clean_extra_fields(self, values, departments):
        from members.services.extra_fields import clean_values, definitions_for

        current = self.instance.extra_fields if self.instance else {}
        merged, errors = clean_values(values, definitions_for([d.pk for d in departments]), current)
        if errors:
            raise serializers.ValidationError({"extra_fields": errors})
        return merged

    class Meta:
        model = Member
        fields = [
            "id",
            "name",
            "lastname",
            "birthday",
            "email",
            "street",
            "zip_code",
            "city",
            "phone",
            "mobile",
            "notes",
            "joined",
            "left_at",
            "identityCardNumber",
            "member_number",
            "rank",
            "fit_for_duty",
            "fit_for_respiratory",
            "fit_for_exercise",
            "canSwimm",
            "gender",
            "status",
            "groups",
            "storage_location",
            "avatar",
            "departments",
            "extra_fields",
            "join_kind",
            "exit_kind",
            "exit_reason",
        ]
        read_only_fields = ["id"]


class EventTypeSerializer(serializers.ModelSerializer):
    event_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = EventType
        fields = ["id", "name", "department", "parent_visible", "event_count"]


class EventNoteField(serializers.CharField):
    """Rich text of an entry: formatting, lists and links, never images (issue #58)."""

    def to_internal_value(self, data):
        from jf_manager_backend.html_safety import sanitize_note_html

        return sanitize_note_html(super().to_internal_value(data))


class EventSerializer(serializers.ModelSerializer):
    """An entry; the text of entries shown to parents never travels here (own endpoint, step-up)."""

    event_type = EventTypeSerializer(source="type", read_only=True)
    type_id = serializers.PrimaryKeyRelatedField(
        queryset=EventType.objects.all(), source="type", write_only=True, required=False
    )
    member_name = serializers.CharField(source="member.get_full_name", read_only=True)
    created_by_name = serializers.StringRelatedField(source="created_by", read_only=True)
    synced_from = serializers.SerializerMethodField()
    updated_by_name = serializers.StringRelatedField(source="updated_by", read_only=True)
    notes = EventNoteField(source="text", required=False, allow_blank=True, max_length=20000)
    service_label = serializers.SerializerMethodField()
    concealed = serializers.SerializerMethodField()
    parent_visible = serializers.BooleanField(required=False)

    class Meta:
        model = Event
        fields = [
            "id",
            "member",
            "member_name",
            "type",
            "event_type",
            "type_id",
            "datetime",
            "end_date",
            "title",
            "notes",
            "synced_from",
            "concealed",
            "service",
            "service_label",
            "parent_visible",
            "published_at",
            "created_by_name",
            "created_at",
            "updated_by_name",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "published_at", "updated_at"]

    def get_fields(self):
        from servicebook.models import Service

        fields = super().get_fields()
        # Hidden services have no participants; an unknown and a hidden id get the same answer (issue #57).
        fields["service"].queryset = Service.objects.filter(restricted=False)
        return fields

    def _sees(self, service) -> bool:
        from training.visibility import can_see_service

        request = self.context.get("request")
        return not service.restricted or bool(request and can_see_service(request.user, service))

    def get_service_label(self, obj) -> str | None:
        service = obj.service
        if service is None or not self._sees(service):
            return None
        from django.utils import timezone

        day = timezone.localtime(service.start).strftime("%d.%m.%Y") if service.start else ""
        return " · ".join(part for part in (day, service.topic or "") if part)

    def get_concealed(self, obj) -> bool:
        return bool(obj.parent_visible)

    def to_representation(self, instance):
        from jf_manager_backend.html_safety import sanitize_note_html

        data = super().to_representation(instance)
        data["notes"] = sanitize_note_html(instance.text)
        if instance.service is not None and not self._sees(instance.service):
            data["service"] = None
        if instance.parent_visible:
            # Only whether there is a text; it has its own endpoint with confirmation and log.
            data["notes"] = None
            data["has_text"] = bool(instance.text)
        return data

    def get_synced_from(self, obj):
        """Name des Fremdsystems, wenn der Eintrag von dort gespiegelt wird (dann dort pflegen)."""
        cache = self.context.setdefault("_synced_event_ids", None)
        if cache is None:
            from django.contrib.contenttypes.models import ContentType

            from external_sync.models import SyncBinding

            cache = {
                int(object_id)
                for object_id in SyncBinding.objects.filter(
                    object_type=SyncBinding.ObjectType.MEMBER_EVENT,
                    content_type=ContentType.objects.get_for_model(Event),
                ).values_list("object_id", flat=True)
            }
            self.context["_synced_event_ids"] = cache
        return "MPF" if obj.pk in cache else None

    def validate(self, attrs):
        attrs = super().validate(attrs)
        start = attrs.get("datetime", self.instance.datetime if self.instance else None)
        end = attrs.get("end_date", self.instance.end_date if self.instance else None)
        if start and end and end < start:
            raise serializers.ValidationError({"end_date": "„Bis“ darf nicht vor dem Beginn liegen."})

        member = attrs.get("member", self.instance.member if self.instance else None)
        event_type = attrs.get("type", self.instance.type if self.instance else None)
        service = attrs.get("service", self.instance.service if self.instance else None)
        if self.instance is None and "parent_visible" not in attrs:
            attrs["parent_visible"] = bool(event_type and event_type.parent_visible)
        if not member:
            return attrs

        member_department_ids = set(member.departments.values_list("id", flat=True))
        if (
            event_type
            and event_type.department_id is not None
            and event_type.department_id not in member_department_ids
        ):
            raise serializers.ValidationError(
                {"type": "Der gewählte Ereignistyp gehört nicht zu den Abteilungen des Mitglieds."}
            )
        if service and service.department_id is not None and service.department_id not in member_department_ids:
            raise serializers.ValidationError({"service": "Der Dienst gehört nicht zu den Abteilungen des Mitglieds."})
        return attrs


class AttachmentSerializer(serializers.ModelSerializer):
    file_url = serializers.SerializerMethodField()
    mime_type = serializers.SerializerMethodField()
    file_size = serializers.SerializerMethodField()
    uploaded_by_name = serializers.StringRelatedField(source="uploaded_by", read_only=True)

    class Meta:
        model = Attachment
        fields = [
            "id",
            "name",
            "file",
            "file_url",
            "description",
            "uploaded_at",
            "uploaded_by_name",
            "content_type",
            "object_id",
            "mime_type",
            "file_size",
        ]
        # Generic relation is resolved by the target endpoint (e.g. /training/blocks/{id}/attachments/)
        # and must not be required from API clients.
        read_only_fields = [
            "id",
            "uploaded_at",
            "file_url",
            "mime_type",
            "file_size",
            "content_type",
            "object_id",
        ]

    def get_file_url(self, obj, width=None):
        if obj.file:
            from members.attachment_links import preview_url

            request = self.context.get("request")
            if request:
                return request.build_absolute_uri(preview_url(obj, width))
            return preview_url(obj, width)
        return None

    def to_representation(self, instance):
        representation = super().to_representation(instance)
        representation["file"] = representation["file_url"]
        # Große Fotos/Scans: der Browser zeigt verkleinerte Fassungen, das Original gibt es per Download.
        is_image = bool(instance.file) and instance.is_image()
        representation["preview_url"] = self.get_file_url(instance, 1600) if is_image else None
        representation["thumbnail_url"] = self.get_file_url(instance, 400) if is_image else None
        return representation

    def get_mime_type(self, obj):
        if obj.file:
            import mimetypes

            mime_type, _ = mimetypes.guess_type(obj.file.name)
            return mime_type
        return None

    def get_file_size(self, obj):
        if obj.file:
            return obj.file.size
        return None
