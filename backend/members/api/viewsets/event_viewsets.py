"""
EventViewSet and EventTypeViewSet — member lifecycle event tracking.
"""

from django.db.models import Count, Q
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import filters, serializers, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from departments.mixins import DepartmentScopeViewSetMixin
from jf_manager_backend.permissions import DepartmentRoleModelPermissions
from members.api_serializers import EventSerializer, EventTypeSerializer
from members.models import Event, EventType
from members.services import parent_notes


class EventRolePermissions(DepartmentRoleModelPermissions):
    """Check an event against the departments of its actual member."""

    def has_object_permission(self, request, view, obj):
        user = request.user
        if user.is_superuser:
            return True
        required = self._required_permissions(request, view)
        if required is None:
            return False
        department_ids = set(obj.member.departments.values_list("id", flat=True))
        if not view._user_is_org_wide(user):
            department_ids &= set(view._user_department_ids(user))
        return any(
            all(
                user.has_perm(name) or name in self._department_role_permissions(request, department_id)
                for name in required
            )
            for department_id in department_ids
        )


@extend_schema_view(
    list=extend_schema(summary="List all event types"),
    retrieve=extend_schema(summary="Get event type details"),
    create=extend_schema(summary="Create new event type"),
    update=extend_schema(summary="Update event type"),
    partial_update=extend_schema(summary="Partially update event type"),
    destroy=extend_schema(summary="Delete event type"),
)
class EventTypeViewSet(DepartmentScopeViewSetMixin, viewsets.ModelViewSet):
    queryset = EventType.objects.all()
    serializer_class = EventTypeSerializer
    permission_classes = [IsAuthenticated, DepartmentRoleModelPermissions]
    include_central_records = True
    ordering = ["name"]

    def get_queryset(self):
        """
        Keep global (department=NULL) event types visible even when an org-wide
        user selects a concrete active department.
        """
        user = self.request.user
        qs = EventType.objects.annotate(event_count=Count("event"))
        requested_dept = self._resolve_requested_department(user)

        if self._user_is_org_wide(user):
            if requested_dept is not None:
                return qs.filter(Q(department_id=requested_dept) | Q(department__isnull=True)).order_by("name")
            return qs.order_by("name")

        # Department-scoped users keep central + allowed departments.
        allowed_ids = self._user_department_ids(user)
        if requested_dept is not None:
            return qs.filter(Q(department_id=requested_dept) | Q(department__isnull=True)).order_by("name")

        return qs.filter(Q(department_id__in=allowed_ids) | Q(department__isnull=True)).order_by("name")

    def _validate_parent_default(self, serializer):
        """Only holders of the parent-notes right decide that a type is shown to parents."""
        before = bool(serializer.instance and serializer.instance.parent_visible)
        after = serializer.validated_data.get("parent_visible", before)
        if after == before:
            return
        department = serializer.validated_data.get(
            "department", getattr(serializer.instance, "department", None) if serializer.instance else None
        )
        department_id = (
            department.pk if department is not None else self._resolve_requested_department(self.request.user)
        )
        if not self._has_right_in_department(self.request.user, parent_notes.PERMISSION, department_id):
            raise PermissionDenied("Keine Berechtigung für Elternrückmeldungen.")

    def perform_create(self, serializer):
        self._validate_target_department(serializer)
        self._validate_parent_default(serializer)
        super().perform_create(serializer)

    def perform_update(self, serializer):
        self._validate_target_department(serializer)
        self._validate_parent_default(serializer)
        super().perform_update(serializer)


@extend_schema_view(
    list=extend_schema(summary="List all events"),
    retrieve=extend_schema(summary="Get event details"),
    create=extend_schema(summary="Create new event"),
    update=extend_schema(summary="Update event"),
    partial_update=extend_schema(summary="Partially update event"),
    destroy=extend_schema(summary="Delete event"),
)
class EventViewSet(DepartmentScopeViewSetMixin, viewsets.ModelViewSet):
    queryset = Event.objects.select_related("member", "type", "created_by").order_by("-datetime")
    serializer_class = EventSerializer
    permission_classes = [IsAuthenticated, EventRolePermissions]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["member", "type", "service", "parent_visible"]
    # Encrypted texts are not searchable; plain internal texts are (setting privacy__encrypt_entry_notes).
    search_fields = ["member__name", "member__lastname", "notes", "type__name"]
    ordering_fields = ["datetime"]
    ordering = ["-datetime"]

    def get_queryset(self):
        user = self.request.user
        base_qs = (
            Event.objects.select_related("member", "type", "created_by", "updated_by", "service")
            .prefetch_related("member__departments")
            # Entries shown to parents exist only for holders of the parent-notes right (issue #58).
            .filter(parent_notes.visible_entries_q(user))
            .distinct()
        )
        requested_dept = self._resolve_requested_department(user)
        org_wide = self._user_is_org_wide(user)
        if org_wide and requested_dept is None and user.has_perm("members.view_event"):
            return base_qs

        allowed_ids = {requested_dept} if requested_dept is not None else set(self._user_department_ids(user))
        if org_wide and requested_dept is None:
            allowed_ids = set(user.department_roles.values_list("department_id", flat=True))
        if self.request.method in ("GET", "HEAD", "OPTIONS") and not user.has_perm("members.view_event"):
            permitted_ids = set(
                user.department_roles.filter(
                    groups__permissions__content_type__app_label="members",
                    groups__permissions__codename="view_event",
                ).values_list("department_id", flat=True)
            )
            allowed_ids &= permitted_ids
        return base_qs.filter(member__departments__id__in=allowed_ids).distinct()

    def _validate_target_member(self, serializer):
        """The event's member must belong to a department where the caller may
        add (create) or change (update) events; shared members need one."""
        member = serializer.validated_data.get("member", getattr(serializer.instance, "member", None))
        permission = "members.add_event" if serializer.instance is None else "members.change_event"
        department_ids = list(member.departments.values_list("id", flat=True)) if member else []
        if not department_ids:
            department_ids = [None]
        if not any(self._has_right_in_department(self.request.user, permission, pk) for pk in department_ids):
            raise ValidationError({"member": "Keine Berechtigung für Ereignisse dieses Mitglieds."})

    def _validate_parent_notes(self, serializer):
        """Creating, changing or showing an entry to parents needs the parent-notes right for the member."""
        instance = serializer.instance
        member = serializer.validated_data.get("member", getattr(instance, "member", None))
        touches_parents = serializer.validated_data.get("parent_visible", False) or bool(
            instance and instance.parent_visible
        )
        if touches_parents and not parent_notes.may_manage(self.request.user, member):
            raise PermissionDenied("Keine Berechtigung für Elternrückmeldungen.")

    def perform_create(self, serializer):
        self._validate_target_member(serializer)
        self._validate_parent_notes(serializer)
        event = serializer.save(created_by=self.request.user, updated_by=self.request.user)
        parent_notes.after_save(event, self.request.user, was_parent_visible=False)

    def perform_update(self, serializer):
        self._validate_target_member(serializer)
        self._validate_parent_notes(serializer)
        was_parent_visible = serializer.instance.parent_visible
        event = serializer.save(updated_by=self.request.user)
        parent_notes.after_save(event, self.request.user, was_parent_visible=was_parent_visible)

    def perform_destroy(self, instance):
        if instance.parent_visible and not parent_notes.may_manage(self.request.user, instance.member):
            raise PermissionDenied("Keine Berechtigung für Elternrückmeldungen.")
        member, was_parent_visible = instance.member, instance.parent_visible
        instance.delete()
        parent_notes.after_delete(member, self.request.user, was_parent_visible=was_parent_visible)

    class _TextSerializer(serializers.Serializer):
        notes = serializers.CharField()

    @extend_schema(
        summary="Text of an entry",
        description=(
            "Entries shown to parents need the parent-notes right and a fresh confirmation; "
            "every disclosure is logged (issue #58)."
        ),
        responses={200: _TextSerializer},
    )
    @action(detail=True, methods=["get"], url_path="text")
    def text(self, request, pk=None):
        from users.step_up import require_step_up

        event = self.get_object()
        if event.parent_visible:
            if not parent_notes.may_manage(request.user, event.member):
                raise PermissionDenied("Keine Berechtigung für Elternrückmeldungen.")
            require_step_up(request)
            parent_notes.audit(request.user, event.member, "parent_note_view")
        response = Response({"notes": event.text})
        response["Cache-Control"] = "private, no-store"
        return response
