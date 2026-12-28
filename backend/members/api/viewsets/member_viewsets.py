"""
MemberViewSet — CRUD + custom statistics/export actions.
"""

from datetime import date
from io import BytesIO

import openpyxl
from django.db import transaction
from django.db.models import ProtectedError, Q
from django.http import HttpResponse
from django.utils import timezone
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from openpyxl.styles import Alignment, Font, PatternFill
from rest_framework import serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from departments.mixins import DepartmentScopeViewSetMixin
from jf_manager_backend.export_audit import ExportAuditMixin
from jf_manager_backend.permissions import DepartmentRoleModelPermissions
from jf_manager_backend.renderers import PassthroughRenderer
from jf_manager_backend.safe_exports import write_safe_cell
from members.api.filters import MemberSearchFilter, MemberTableFilterBackend
from members.api_serializers import (
    AttachmentSerializer,
    EventSerializer,
    GroupSerializer,
    MemberCreateUpdateSerializer,
    MemberDetailSerializer,
    MemberGroupChangeSerializer,
    MemberListSerializer,
    ParentSerializer,
)
from members.field_access import BIRTHDAY_RIGHT, has_member_right, hidden_fields, members_with_right
from members.models import Attachment, Group, Member, Status
from members.selectors import current_members
from members.services.member_table import VIEW_QUALIFICATION, qualification_overview, visible_definitions
from members.services.member_table_text import extra_field_text, qualification_text
from membership.models import MembershipEvent
from privacy.services.erasure import ErasureError, anonymize_member, erase_member
from qualifications.models import QualificationType
from users.step_up import StepUpForExports


class MemberActionPermissions(DepartmentRoleModelPermissions):
    def _required_permissions(self, request, view):
        if getattr(view, "action", None) == "export_excel" and request.method in ("GET", "HEAD"):
            return ["members.view_member", "members.export_member"]
        if getattr(view, "action", None) == "delete_with_strategy":
            return ["members.delete_member"]
        if getattr(view, "action", None) == "groups":
            return ["members.change_member"]
        return super()._required_permissions(request, view)


MEMBER_EXPORT_COLUMNS = {
    "name": "Vorname",
    "lastname": "Nachname",
    "gender": "Geschlecht",
    "birthday": "Geburtsdatum",
    "age": "Alter",
    "email": "E-Mail",
    "phone": "Telefon",
    "mobile": "Mobil",
    "street": "Straße",
    "zip_code": "PLZ",
    "city": "Stadt",
    "joined": "Eingetreten am",
    "status": "Status",
    "group": "Gruppen",
    "identityCardNumber": "Ausweisnummer",
    "canSwimm": "Schwimmer",
    "notes": "Notizen",
    "departments": "Abteilungen",
    "parent1_name": "Elternteil 1 Vorname",
    "parent1_lastname": "Elternteil 1 Nachname",
    "parent1_email": "Elternteil 1 E-Mail",
    "parent1_email2": "Elternteil 1 E-Mail 2",
    "parent1_phone": "Elternteil 1 Telefon",
    "parent1_mobile": "Elternteil 1 Mobil",
    "parent1_street": "Elternteil 1 Straße",
    "parent1_zip_code": "Elternteil 1 PLZ",
    "parent1_city": "Elternteil 1 Stadt",
    "parent2_name": "Elternteil 2 Vorname",
    "parent2_lastname": "Elternteil 2 Nachname",
    "parent2_email": "Elternteil 2 E-Mail",
    "parent2_email2": "Elternteil 2 E-Mail 2",
    "parent2_phone": "Elternteil 2 Telefon",
    "parent2_mobile": "Elternteil 2 Mobil",
    "parent2_street": "Elternteil 2 Straße",
    "parent2_zip_code": "Elternteil 2 PLZ",
    "parent2_city": "Elternteil 2 Stadt",
}

MEMBER_EXPORT_DEFAULT_COLUMNS = [
    "name",
    "lastname",
    "gender",
    "birthday",
    "email",
    "phone",
    "mobile",
    "street",
    "zip_code",
    "city",
    "joined",
    "status",
    "group",
]


@extend_schema_view(
    list=extend_schema(
        summary="List all members",
        description="Get a paginated list of all members with filtering and sorting",
        parameters=[
            OpenApiParameter(
                "search",
                OpenApiTypes.STR,
                description="Name; e-mail and card number only where the caller may see them",
            ),
            OpenApiParameter(
                "include",
                OpenApiTypes.STR,
                description="Extra fields per member, comma-separated: canSwimm, extra_fields, qualifications",
            ),
        ],
    ),
    retrieve=extend_schema(summary="Get member details"),
    create=extend_schema(summary="Create new member"),
    update=extend_schema(summary="Update member"),
    partial_update=extend_schema(summary="Partially update member"),
    destroy=extend_schema(
        summary="Delete member",
        description=(
            "Deletes the member. Returns 409 if the member has linked inventory transactions. "
            "In that case use the delete-with-strategy action to resolve the conflict."
        ),
        responses={204: None, 409: None},
    ),
)
class MemberViewSet(ExportAuditMixin, DepartmentScopeViewSetMixin, viewsets.ModelViewSet):
    queryset = Member.objects.select_related("status", "storage_location").prefetch_related(
        "parent_set", "departments", "groups"
    )
    permission_classes = [IsAuthenticated, MemberActionPermissions, StepUpForExports]
    # The other columns filter and sort through MemberTableQuery, one parameter per column (issue #70).
    filter_backends = [DjangoFilterBackend, MemberSearchFilter, MemberTableFilterBackend]
    filterset_fields = ["birthday"]
    ordering = ["lastname", "name"]
    # Members use M2M so we override get_queryset below
    department_field = "departments"

    def filter_queryset(self, queryset):
        queryset = super().filter_queryset(queryset)
        if self.request.query_params.get("birthday"):
            # Otherwise the filter would confirm a guessed birthday.
            queryset = members_with_right(self.request.user, queryset, BIRTHDAY_RIGHT)
        # Anonymized former members stay for statistics but leave the everyday list.
        if self.action == "list" and self.request.query_params.get("include_anonymized") not in ("1", "true"):
            queryset = queryset.filter(anonymized_at__isnull=True)
        return queryset

    def get_queryset(self):
        """Filter members by department using M2M lookup."""
        user = self.request.user
        base_qs = Member.objects.select_related("status", "storage_location").prefetch_related(
            "parent_set", "departments", "groups"
        )

        if self._user_is_org_wide(user):
            requested_dept = self._resolve_requested_department(user)
            if requested_dept is not None:
                base_qs = base_qs.filter(departments__id=requested_dept)
            return self._filter_by_action_permission(base_qs.distinct(), user)

        allowed_ids = self._user_department_ids(user)
        requested_dept = self._resolve_requested_department(user)

        if requested_dept is not None:
            return self._filter_by_action_permission(base_qs.filter(departments__id=requested_dept).distinct(), user)

        # Department-scoped users only see members in their departments.
        # Members with no department are NOT surfaced (include_central_records=False).
        return self._filter_by_action_permission(base_qs.filter(departments__id__in=allowed_ids).distinct(), user)

    def _validate_department_changes(self, serializer):
        """Adding or removing a department needs the write right there, so a
        role in A cannot move a member into (or out of) department B."""
        if "departments" not in serializer.validated_data:
            return
        new_ids = {department.pk for department in serializer.validated_data["departments"]}
        old_ids = set(serializer.instance.departments.values_list("id", flat=True)) if serializer.instance else set()
        permission = "members.add_member" if serializer.instance is None else "members.change_member"
        if any(not self._has_right_in_department(self.request.user, permission, pk) for pk in new_ids ^ old_ids):
            raise ValidationError({"departments": "Keine Schreibberechtigung für diese Abteilungszuordnung."})

    @staticmethod
    def _movement_input(serializer):
        """Take the annual-report choices (and the leave date) out before the member is saved.

        The leave date goes through ``lifecycle.sync_exit`` like the leave dialog, so the form
        logs the exit with kind and reason instead of a bare date.
        """
        data = serializer.validated_data
        movement = {field: data.pop(field) for field in MemberCreateUpdateSerializer.MOVEMENT_FIELDS if field in data}
        if "left_at" in data:
            movement["left_at"] = data.pop("left_at")
        return movement

    def _record_exit_from_form(self, member, movement, department_ids=None):
        from membership.services import lifecycle

        if "left_at" not in movement:
            return
        lifecycle.sync_exit(
            member,
            left_at=movement["left_at"],
            kind=movement.get("exit_kind"),
            exit_reason=movement.get("exit_reason") or "",
            by=self.request.user,
            department_ids=department_ids,
        )

    def perform_update(self, serializer):
        from membership.services import lifecycle
        from portal.self_records import log_self_change, snapshot

        self._validate_department_changes(serializer)
        before = snapshot(serializer.instance)
        previous_status = serializer.instance.status
        previous_joined = serializer.instance.joined
        previous_departments = set(serializer.instance.departments.values_list("id", flat=True))
        movement = self._movement_input(serializer)
        groups = serializer.validated_data.pop("groups", None)
        # Member and movements belong together: a rejected leave date must not keep the other changes.
        with transaction.atomic():
            instance = serializer.save()
            self._save_groups(instance, groups, previous_departments)
            lifecycle.record_stage_change(instance, from_status=previous_status, by=self.request.user)
            # The leave first: it belongs to the departments the member had, and a former member
            # does not move between departments any more.
            self._record_exit_from_form(instance, movement, sorted(previous_departments))
            departments = set(instance.departments.values_list("id", flat=True))
            lifecycle.record_department_changes(
                instance,
                added=departments - previous_departments,
                removed=previous_departments - departments,
                by=self.request.user,
            )
            lifecycle.record_join_date(
                instance, previous_joined=previous_joined, kind=movement.get("join_kind"), by=self.request.user
            )
        # PORTAL-04 (E14): linked staff edit their own record directly, logged as "Eigenänderung".
        log_self_change(self.request.user, instance, before)

    @extend_schema(summary="Change log of the member (portal requests and own changes)")
    @action(detail=True, methods=["get"], url_path="change-log")
    def change_log(self, request, pk=None):
        from portal.self_records import change_log, log_payload

        member = self.get_object()
        hidden = hidden_fields(member, self.get_serializer_context())
        return Response({"results": [log_payload(row, hidden) for row in change_log("member", member.pk)]})

    def perform_create(self, serializer):
        """Auto-assign department on create for dept-scoped users."""
        self._validate_department_changes(serializer)
        movement = self._movement_input(serializer)
        groups = serializer.validated_data.pop("groups", None)
        with transaction.atomic():
            instance = serializer.save()
            self._assign_department(instance)
            self._save_groups(instance, groups, set())
            self._record_admission(instance, movement)

    def _save_groups(self, member, groups, previous_departments):
        """Form groups go through the group service; a department change alone drops groups of
        departments the member left, as the single group field did before."""
        from members.services import groups as group_service

        if groups is not None:
            self._check_group_rights(member, groups)
            group_service.set_groups(member, groups)
            return
        if set(member.departments.values_list("id", flat=True)) != previous_departments:
            group_service.prune_foreign_groups(member)

    def _check_group_rights(self, member, groups):
        """Changing membership in a department's group needs the member right in that department."""
        current = set(member.groups.all())
        changed = current.symmetric_difference(groups)
        user = self.request.user
        denied = [
            group.name
            for group in changed
            if group.department_id is not None
            and not self._has_right_in_department(user, "members.change_member", group.department_id)
        ]
        if denied:
            raise PermissionDenied(f"Keine Berechtigung für die Gruppe: {', '.join(denied)}.")

    @extend_schema(
        summary="Add or remove groups of a member",
        description=(
            "Changes only the named groups; a move is add plus remove in one call. "
            "400 with code single_group_only where the department allows one group only."
        ),
        request=MemberGroupChangeSerializer,
        responses={200: GroupSerializer(many=True)},
    )
    @action(detail=True, methods=["post"], url_path="groups")
    def groups(self, request, pk=None):
        from members.services import groups as group_service

        member = self.get_object()
        change = MemberGroupChangeSerializer(data=request.data)
        change.is_valid(raise_exception=True)
        add, remove = change.validated_data["add"], change.validated_data["remove"]
        remove_ids = {group.pk for group in remove}
        self._check_group_rights(member, {g for g in member.groups.all() if g.pk not in remove_ids} | set(add))
        result = group_service.change_groups(member, add=add, remove=remove)
        return Response(GroupSerializer(sorted(result, key=lambda group: group.name), many=True).data)

    def _assign_department(self, instance):
        user = self.request.user
        requested_dept = self._resolve_requested_department(user)
        if requested_dept is not None:
            from departments.models import Department

            try:
                dept = Department.objects.get(pk=requested_dept)
                instance.departments.add(dept)
            except Department.DoesNotExist:
                pass
        elif not self._user_is_org_wide(user):
            allowed_ids = self._user_department_ids(user)
            if len(allowed_ids) == 1:
                from departments.models import Department

                try:
                    dept = Department.objects.get(pk=allowed_ids[0])
                    instance.departments.add(dept)
                except Department.DoesNotExist:
                    pass

    def _record_admission(self, member, movement):
        """A member created with a join date joins on that day, as new unless the form says otherwise.

        Former members entered later also get their exit, so both count in the right year.
        """
        from membership.services import lifecycle

        if member.joined is not None:
            lifecycle.admit(
                member,
                on=member.joined,
                kind=movement.get("join_kind") or MembershipEvent.Kind.JOINED_NEW,
                by=self.request.user,
            )
        self._record_exit_from_form(member, movement)

    def get_serializer_class(self):
        if self.action == "list":
            return MemberListSerializer
        elif self.action in ["create", "update", "partial_update"]:
            return MemberCreateUpdateSerializer
        return MemberDetailSerializer

    @extend_schema(
        summary="Get member statistics",
        description=(
            "Statistics about current members: total, by gender, status, group, age, swim capability. "
            "Members who have left or were anonymized are not counted."
        ),
    )
    @action(detail=False, methods=["get"])
    def statistics(self, request):
        from collections import Counter

        from django.db.models import Count

        today = timezone.localdate()
        qs = current_members(self.get_queryset(), today)
        total = qs.count()

        # Gender distribution
        gender_counts = {g: 0 for g in ["male", "female", "diverse", ""]}
        for row in qs.values("gender").annotate(count=Count("id")):
            gender_counts[row["gender"] or ""] = row["count"]

        # Status distribution
        by_status = []
        for status_obj in Status.objects.filter(pk__in=qs.values_list("status_id", flat=True)):
            count = qs.filter(status=status_obj).count()
            by_status.append({"name": status_obj.name, "color": status_obj.color, "count": count})
        no_status_count = qs.filter(status__isnull=True).count()
        if no_status_count:
            by_status.append({"name": "Kein Status", "color": "#aaaaaa", "count": no_status_count})

        # Group distribution: memberships, so a member in two groups counts in both.
        by_group = []
        for group_obj in (
            Group.objects.filter(members__in=qs.values("pk")).annotate(count=Count("members")).order_by("name")
        ):
            by_group.append({"name": group_obj.name, "count": group_obj.count})
        no_group_count = qs.filter(groups__isnull=True).count()
        if no_group_count:
            by_group.append({"name": "Keine Gruppe", "count": no_group_count})

        # Age statistics
        ages = []
        for birthday in qs.filter(birthday__isnull=False).values_list("birthday", flat=True):
            age = today.year - birthday.year - ((today.month, today.day) < (birthday.month, birthday.day))
            ages.append(age)

        age_stats = {}
        if ages:
            age_counter = Counter(ages)
            age_stats = {
                "avg": round(sum(ages) / len(ages), 1),
                "min": min(ages),
                "max": max(ages),
                "buckets": [{"label": str(age), "count": count} for age, count in sorted(age_counter.items())],
            }

        return Response(
            {
                "total": total,
                "gender": {
                    "male": gender_counts.get("male", 0),
                    "female": gender_counts.get("female", 0),
                    "diverse": gender_counts.get("diverse", 0),
                    "unknown": gender_counts.get("", 0),
                },
                "by_status": by_status,
                "by_group": by_group,
                "age": age_stats,
                "can_swim": qs.filter(canSwimm=True).count(),
            }
        )

    @extend_schema(summary="Get member's parents")
    @action(detail=True, methods=["get"])
    def parents(self, request, pk=None):
        from rest_framework.exceptions import PermissionDenied
        from rest_framework.request import clone_request

        from members.api.viewsets.parent_viewsets import ParentViewSet

        member = self.get_object()
        parent_view = ParentViewSet()
        parent_view.request = clone_request(request, "GET")
        if not DepartmentRoleModelPermissions().has_permission(parent_view.request, parent_view):
            raise PermissionDenied("Keine Berechtigung zum Anzeigen von Elternkontakten.")
        serializer = ParentSerializer(
            parent_view.get_queryset().filter(children=member), many=True, context={"request": request}
        )
        return Response(serializer.data)

    @extend_schema(summary="Get member's events")
    @action(detail=True, methods=["get"])
    def events(self, request, pk=None):
        from rest_framework.exceptions import PermissionDenied
        from rest_framework.request import clone_request

        from members.api.viewsets.event_viewsets import EventRolePermissions, EventViewSet

        member = self.get_object()
        event_view = EventViewSet()
        event_view.request = clone_request(request, "GET")
        event_view.action = "list"
        if not EventRolePermissions().has_permission(event_view.request, event_view):
            raise PermissionDenied("Keine Berechtigung zum Anzeigen von Ereignissen.")
        events = event_view.get_queryset().filter(member=member).order_by("-datetime")
        serializer = EventSerializer(events, many=True, context={"request": request})
        return Response(serializer.data)

    @extend_schema(summary="Get or upload member attachments")
    @action(detail=True, methods=["get", "post"], permission_classes=[IsAuthenticated])
    def attachments(self, request, pk=None):
        from django.contrib.contenttypes.models import ContentType
        from rest_framework.exceptions import PermissionDenied
        from rest_framework.request import clone_request

        permission_request = clone_request(request, "PATCH" if request.method == "POST" else request.method)
        permission = DepartmentRoleModelPermissions()
        if not permission.has_permission(permission_request, self):
            raise PermissionDenied("Keine Berechtigung für die Anhänge dieses Mitglieds.")
        member = self.get_object()
        if not permission.has_object_permission(permission_request, self, member):
            raise PermissionDenied("Keine Berechtigung für die Anhänge dieses Mitglieds.")
        content_type = ContentType.objects.get_for_model(Member)
        if request.method == "POST":
            serializer = AttachmentSerializer(data=request.data, context={"request": request})
            serializer.is_valid(raise_exception=True)
            serializer.save(content_type=content_type, object_id=member.pk, uploaded_by=request.user)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        attachments = (
            Attachment.objects.filter(content_type=content_type, object_id=member.id)
            .select_related("uploaded_by")
            .order_by("-uploaded_at")
        )
        serializer = AttachmentSerializer(attachments, many=True, context={"request": request})
        return Response(serializer.data)

    def destroy(self, request, *args, **kwargs):
        """Delete member or return a 409 payload when inventory transactions are linked."""
        instance = self.get_object()
        transaction_count = self._get_member_transaction_count(instance)

        # Avoid hitting model-level ProtectedError in the default delete flow.
        if transaction_count:
            return self._member_protected_response(instance, transaction_count)
        if self._has_member_stock(instance):
            return self._member_stock_response()

        try:
            erase_member(instance)
        except ErasureError as error:
            return Response({"detail": str(error)}, status=status.HTTP_409_CONFLICT)
        except ProtectedError:
            # Race-condition fallback if a transaction is created concurrently.
            transaction_count = self._get_member_transaction_count(instance)
            return self._member_protected_response(instance, transaction_count)

        return Response(status=status.HTTP_204_NO_CONTENT)

    def _get_member_transaction_count(self, member):
        """Returns total number of transactions linked to member's storage location."""
        from inventory.models import Transaction

        storage_ids = self._get_member_storage_location_ids(member)
        if not storage_ids:
            return 0
        return Transaction.objects.filter(Q(source_id__in=storage_ids) | Q(target_id__in=storage_ids)).count()

    def _get_member_storage_location_ids(self, member):
        """Collect all storage location IDs that can reference the member."""
        from inventory.models import StorageLocation

        storage_ids = set()

        if member.storage_location_id:
            storage_ids.add(member.storage_location_id)

        personal_ids = StorageLocation.objects.filter(member_id=member.id).values_list("id", flat=True)
        storage_ids.update(personal_ids)

        return list(storage_ids)

    def _has_member_stock(self, member):
        from inventory.models import Stock

        return Stock.objects.filter(
            location_id__in=self._get_member_storage_location_ids(member), quantity__gt=0
        ).exists()

    def _member_stock_response(self):
        return Response(
            {"detail": "Vor dem Löschen müssen alle Bestände des Mitglieds zurückgebucht werden."},
            status=status.HTTP_409_CONFLICT,
        )

    def _member_protected_response(self, member, transaction_count):
        return Response(
            {
                "error": "protected",
                "detail": (
                    "Dieses Mitglied kann nicht gelöscht werden, da es mit Lagertransaktionen verknüpft ist. "
                    "Bitte wählen Sie eine Löschstrategie."
                ),
                "transaction_count": transaction_count,
                "member_name": f"{member.name} {member.lastname}".strip(),
            },
            status=status.HTTP_409_CONFLICT,
        )

    @extend_schema(
        summary="Anonymize a member (DSGVO)",
        description=(
            "Removes everything that identifies the member and keeps the row for statistics "
            "(gender, birth year, joined/left, departments, attendance, qualifications)."
        ),
        request=None,
        responses={200: MemberDetailSerializer},
    )
    # Model permissions would map POST to add_member; the dedicated right is checked
    # below against the member's own departments instead.
    @action(detail=True, methods=["post"], permission_classes=[IsAuthenticated])
    def anonymize(self, request, pk=None):
        member = self.get_object()
        department_ids = list(member.departments.values_list("id", flat=True)) or [None]
        if not any(
            self._has_right_in_department(request.user, "members.anonymize_member", department_id)
            for department_id in department_ids
        ):
            raise PermissionDenied("Keine Berechtigung zum Anonymisieren dieses Mitglieds.")
        try:
            member = anonymize_member(member, by=request.user)
        except ErasureError as error:
            return Response({"detail": str(error)}, status=status.HTTP_409_CONFLICT)
        return Response(MemberDetailSerializer(member, context=self.get_serializer_context()).data)

    class _LeaveSerializer(serializers.Serializer):
        left_at = serializers.DateField(allow_null=True)
        status_id = serializers.PrimaryKeyRelatedField(
            queryset=Status.objects.all(), source="status", required=False, allow_null=True
        )
        kind = serializers.ChoiceField(
            choices=[(k.value, k.label) for k in MembershipEvent.EXIT_KINDS],
            default=MembershipEvent.Kind.EXIT_OTHER,
        )
        exit_reason = serializers.ChoiceField(
            choices=MembershipEvent.ExitReason.choices, required=False, allow_blank=True, default=""
        )

    @extend_schema(
        summary="Record or withdraw a member's leave",
        description="Sets the leave date (null withdraws it) and optionally a new status.",
        request=_LeaveSerializer,
        responses={200: MemberDetailSerializer},
    )
    # Model permissions would map POST to add_member; changing the member is what
    # matters, checked against the member's own departments.
    @action(detail=True, methods=["post"], url_path="leave", permission_classes=[IsAuthenticated])
    def leave(self, request, pk=None):
        from membership.services.lifecycle import record_exit

        member = self.get_object()
        department_ids = list(member.departments.values_list("id", flat=True)) or [None]
        if not any(
            self._has_right_in_department(request.user, "members.change_member", department_id)
            for department_id in department_ids
        ):
            raise PermissionDenied("Keine Berechtigung zum Bearbeiten dieses Mitglieds.")
        if member.anonymized_at is not None:
            return Response({"detail": "Das Mitglied ist bereits anonymisiert."}, status=status.HTTP_409_CONFLICT)
        data = self._LeaveSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        member = record_exit(
            member,
            left_at=data.validated_data["left_at"],
            status=data.validated_data.get("status"),
            kind=data.validated_data["kind"],
            exit_reason=data.validated_data["exit_reason"],
            by=request.user,
        )
        return Response(MemberDetailSerializer(member, context=self.get_serializer_context()).data)

    class _HealthSerializer(serializers.Serializer):
        health_notes = serializers.CharField(allow_blank=True, max_length=4000)

    @extend_schema(
        summary="Health notes of a member (Art. 9 DSGVO)",
        description="Separate from the member data; needs the health right and a fresh confirmation each time.",
        request=_HealthSerializer,
        responses={200: _HealthSerializer},
    )
    # Model permissions do not fit (PUT would mean change_member only); the health
    # right is checked against the member's departments below, then step-up.
    @action(detail=True, methods=["get", "put"], url_path="health", permission_classes=[IsAuthenticated])
    def health(self, request, pk=None):
        from members.field_access import has_member_right
        from members.models import ExportAudit
        from users.step_up import require_step_up

        member = self.get_object()
        needed = ["members.view_member_health"] + (["members.change_member"] if request.method == "PUT" else [])
        if not all(has_member_right(request.user, member, permission) for permission in needed):
            raise PermissionDenied("Keine Berechtigung für Gesundheitsangaben.")
        require_step_up(request)
        if request.method == "PUT":
            data = self._HealthSerializer(data=request.data)
            data.is_valid(raise_exception=True)
            member.health_notes = data.validated_data["health_notes"]
            member.save(update_fields=["health_notes"])
        # Accountability: every disclosure and change of health data is logged.
        ExportAudit.objects.create(
            actor_id=request.user.pk,
            action="health_change" if request.method == "PUT" else "health_view",
            object_type="members.member",
            object_id=member.pk,
            department_ids=list(member.departments.values_list("id", flat=True)),
            status_code=200,
        )
        response = Response({"health_notes": member.health_notes})
        response["Cache-Control"] = "private, no-store"
        return response

    class _DeleteWithStrategySerializer(serializers.Serializer):
        STRATEGY_CHOICES = ["unlink", "anonymize"]
        strategy = serializers.ChoiceField(choices=STRATEGY_CHOICES)

    @extend_schema(
        summary="Delete member with strategy for linked transactions",
        description=(
            "Deletes the member and handles linked inventory transactions according to the chosen strategy:\n"
            "- **unlink**: Keeps the former personal storage location and its name in the booking history.\n"
            "- **anonymize**: Removes the member name from the former personal storage location.\n"
            "Locations with remaining stock must be cleared by a return booking first."
        ),
        request=_DeleteWithStrategySerializer,
        responses={204: None, 400: None},
    )
    @action(detail=True, methods=["post"], url_path="delete-with-strategy")
    def delete_with_strategy(self, request, pk=None):
        member = self.get_object()
        serializer = self._DeleteWithStrategySerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        strategy = serializer.validated_data["strategy"]
        try:
            erase_member(member, keep_inventory_name=strategy == "unlink")
        except ErasureError as error:
            if self._has_member_stock(member):
                return self._member_stock_response()
            return Response({"detail": str(error)}, status=status.HTTP_409_CONFLICT)
        except ProtectedError:
            transaction_count = self._get_member_transaction_count(member)
            return self._member_protected_response(member, transaction_count)
        return Response(status=status.HTTP_204_NO_CONTENT)

    def _dynamic_export_columns(self):
        """Columns that depend on the installation: qualification types and additional fields."""
        columns = {"left_at": "Ausgetreten am", "qualifications": "Qualifikationen"}
        for pk, name in QualificationType.objects.values_list("pk", "name"):
            columns[f"qualification.{pk}"] = name
        for key, definition in visible_definitions(self, self.request.user).items():
            columns[f"extra.{key}"] = definition.label
        return columns

    @extend_schema(
        summary="Export members to Excel with column selection",
        parameters=[
            OpenApiParameter(
                "columns",
                OpenApiTypes.STR,
                description=(
                    "Comma-separated list of column keys to include. "
                    f"Available: {', '.join(MEMBER_EXPORT_COLUMNS.keys())}, left_at, qualifications, "
                    "qualification.<type id>, extra.<field key>. "
                    "Defaults to basic member fields when omitted."
                ),
            ),
        ],
    )
    @action(detail=False, methods=["get"], url_path="export-excel", renderer_classes=[PassthroughRenderer])
    def export_excel(self, request):
        from rest_framework.request import clone_request

        from members.api.viewsets.parent_viewsets import ParentViewSet

        # Determine which columns to export
        columns_param = request.query_params.get("columns", "")
        if columns_param:
            requested = [c.strip() for c in columns_param.split(",") if c.strip()]
        else:
            requested = MEMBER_EXPORT_DEFAULT_COLUMNS
        titles = {**MEMBER_EXPORT_COLUMNS, **self._dynamic_export_columns()}
        selected_columns = [c for c in requested if c in titles]
        if not selected_columns:
            selected_columns = MEMBER_EXPORT_DEFAULT_COLUMNS

        # Apply the same filters as the list view
        qs = self.filter_queryset(self.get_queryset())
        self.export_department_ids = sorted(set(qs.values_list("departments__id", flat=True)) - {None})
        parent_view = ParentViewSet()
        parent_view.request = clone_request(request, "GET")
        parent_view.action = "list"
        if DepartmentRoleModelPermissions().has_permission(parent_view.request, parent_view):
            visible_parents = parent_view.get_queryset().filter(children__in=qs).distinct()
        else:
            visible_parents = parent_view.queryset.none()

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Mitglieder"

        header_fill = PatternFill(start_color="CC0000", end_color="CC0000", fill_type="solid")
        header_font = Font(color="FFFFFF", bold=True)

        for col_idx, col_key in enumerate(selected_columns, start=1):
            cell = ws.cell(row=1, column=col_idx, value=titles[col_key])
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center")

        today = date.today()
        field_context = {"request": request}
        members = list(qs)
        with_qualifications = any(c.startswith("qualification") for c in selected_columns)
        qualifications = qualification_overview([m.pk for m in members], today) if with_qualifications else {}

        for row_idx, member in enumerate(members, start=2):
            # Need-to-know: columns without the field right stay empty for this member.
            hidden = hidden_fields(member, field_context)
            held = None
            if with_qualifications and has_member_right(
                request.user, member, VIEW_QUALIFICATION, field_context["_member_field_rights"]
            ):
                held = qualifications.get(member.pk, [])
            parents = list(visible_parents.filter(children=member)[:2])
            p1 = parents[0] if len(parents) > 0 else None
            p2 = parents[1] if len(parents) > 1 else None

            for col_idx, col_key in enumerate(selected_columns, start=1):
                value: str | int = ""
                if col_key in hidden:
                    value = ""
                elif col_key.startswith("extra."):
                    value = extra_field_text(member.extra_fields.get(col_key.removeprefix("extra.")))
                elif col_key.startswith("qualification"):
                    value = qualification_text(col_key, held)
                elif col_key == "name":
                    value = member.name
                elif col_key == "lastname":
                    value = member.lastname
                elif col_key == "gender":
                    value = {"male": "Männlich", "female": "Weiblich", "diverse": "Divers"}.get(member.gender, "")
                elif col_key == "birthday":
                    value = member.birthday or ""
                elif col_key == "age":
                    if member.birthday:
                        value = (
                            today.year
                            - member.birthday.year
                            - ((today.month, today.day) < (member.birthday.month, member.birthday.day))
                        )
                elif col_key == "email":
                    value = member.email
                elif col_key == "phone":
                    value = member.phone
                elif col_key == "mobile":
                    value = member.mobile
                elif col_key == "street":
                    value = member.street
                elif col_key == "zip_code":
                    value = member.zip_code
                elif col_key == "city":
                    value = member.city
                elif col_key == "joined":
                    value = member.joined or ""
                elif col_key == "left_at":
                    value = member.left_at or ""
                elif col_key == "status":
                    value = member.status.name if member.status else ""
                elif col_key == "group":
                    value = ", ".join(group.name for group in member.groups.all())
                elif col_key == "identityCardNumber":
                    value = member.identityCardNumber
                elif col_key == "canSwimm":
                    value = "Ja" if member.canSwimm else "Nein"
                elif col_key == "notes":
                    value = member.notes
                elif col_key == "departments":
                    value = ", ".join(d.name for d in member.departments.all())
                elif col_key == "parent1_name":
                    value = p1.name if p1 else ""
                elif col_key == "parent1_lastname":
                    value = p1.lastname if p1 else ""
                elif col_key == "parent1_email":
                    value = p1.email if p1 else ""
                elif col_key == "parent1_email2":
                    value = p1.email2 if p1 else ""
                elif col_key == "parent1_phone":
                    value = p1.phone if p1 else ""
                elif col_key == "parent1_mobile":
                    value = p1.mobile if p1 else ""
                elif col_key == "parent1_street":
                    value = p1.street if p1 else ""
                elif col_key == "parent1_zip_code":
                    value = p1.zip_code if p1 else ""
                elif col_key == "parent1_city":
                    value = p1.city if p1 else ""
                elif col_key == "parent2_name":
                    value = p2.name if p2 else ""
                elif col_key == "parent2_lastname":
                    value = p2.lastname if p2 else ""
                elif col_key == "parent2_email":
                    value = p2.email if p2 else ""
                elif col_key == "parent2_email2":
                    value = p2.email2 if p2 else ""
                elif col_key == "parent2_phone":
                    value = p2.phone if p2 else ""
                elif col_key == "parent2_mobile":
                    value = p2.mobile if p2 else ""
                elif col_key == "parent2_street":
                    value = p2.street if p2 else ""
                elif col_key == "parent2_zip_code":
                    value = p2.zip_code if p2 else ""
                elif col_key == "parent2_city":
                    value = p2.city if p2 else ""

                write_safe_cell(ws, row_idx, col_idx, value)

        # Auto-fit column widths (capped at 50)
        for col in ws.columns:
            max_length = 0
            col_letter = col[0].column_letter
            for cell in col:
                try:
                    cell_len = len(str(cell.value)) if cell.value is not None else 0
                    if cell_len > max_length:
                        max_length = cell_len
                except Exception:
                    pass
            ws.column_dimensions[col_letter].width = min(max_length + 2, 50)

        output = BytesIO()
        wb.save(output)
        output.seek(0)

        date_str = today.strftime("%Y-%m-%d")
        response = HttpResponse(
            output.getvalue(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        response["Content-Disposition"] = f'attachment; filename="mitglieder_{date_str}.xlsx"'
        return response
