"""
ViewSet for MemberList and MemberListEntry management.
"""

from datetime import date
from io import BytesIO

import openpyxl
from django.db import transaction
from django.db.models import Exists, OuterRef, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.workbook.child import INVALID_TITLE_REGEX
from rest_framework import serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from jf_manager_backend.export_audit import ExportAuditMixin
from jf_manager_backend.permissions import DepartmentRoleModelPermissions
from jf_manager_backend.renderers import PassthroughRenderer
from jf_manager_backend.safe_exports import write_safe_cell
from members.api.serializers.list_serializers import (
    BulkAddInputSerializer,
    BulkAddResultSerializer,
    BulkCheckInputSerializer,
    BulkCheckResultSerializer,
    CreateFromEventTypeInputSerializer,
    EntryCheckInputSerializer,
    EntryConflictSerializer,
    EntryNotesInputSerializer,
    EntryStateSerializer,
    LegacyListPendingSerializer,
    LegacyListResolutionResultSerializer,
    MemberListCreateUpdateSerializer,
    MemberListDetailSerializer,
    MemberListSerializer,
    ResolveLegacyListInputSerializer,
    can_write_list_department,
    validate_organization_wide_target,
)
from members.api.viewsets.member_viewsets import MEMBER_EXPORT_COLUMNS, MEMBER_EXPORT_DEFAULT_COLUMNS
from members.api_serializers import AttachmentSerializer
from members.field_access import hidden_fields
from members.models import Attachment, Event, EventType, Member, MemberList, MemberListEntry
from members.services.legacy_list_resolution import pending_resolution_data, resolve_legacy_list
from members.services.member_list_entries import (
    EntryNotFound,
    EntryVersionConflict,
    bulk_check_candidates,
    bulk_set_check,
    entry_state,
    set_entry_check,
    set_entry_notes,
)
from users.step_up import StepUpForExports

LIST_EXTRA_COLUMNS = {
    "list_checked": "Anwesend",
    "list_checked_at": "Anwesend seit",
    "list_notes": "Notiz (Liste)",
}
LIST_EXTRA_DEFAULT_COLUMNS = ["list_checked", "list_notes"]

ALL_LIST_EXPORT_COLUMNS = {**MEMBER_EXPORT_COLUMNS, **LIST_EXTRA_COLUMNS}


class MemberListRolePermissions(DepartmentRoleModelPermissions):
    """List actions use their actual write or export permission."""

    def has_permission(self, request, view):
        if getattr(view, "action", None) in ("pending_resolution", "resolve_legacy"):
            return bool(request.user and request.user.is_authenticated and request.user.is_superuser)
        return super().has_permission(request, view)

    def _required_permissions(self, request, view):
        if request.method == "OPTIONS":
            return []
        action = getattr(view, "action", None)
        if action in ("create", "create_from_event_type") and request.method == "POST":
            codenames = ("add_memberlist",)
        elif action == "destroy" and request.method == "DELETE":
            codenames = ("delete_memberlist",)
        elif action == "export_excel" and request.method in ("GET", "HEAD"):
            codenames = ("view_memberlist", "export_memberlist")
        elif action in ("list", "retrieve", "attachments") and request.method in ("GET", "HEAD"):
            codenames = ("view_memberlist",)
        elif (
            (action in ("update", "partial_update") and request.method in ("PUT", "PATCH"))
            or (action == "attachments" and request.method == "POST")
            or (action == "delete_attachment" and request.method == "DELETE")
            or (
                action
                in ("add_member", "remove_member", "bulk_add", "toggle_check", "set_check", "check_all", "uncheck_all")
                and request.method == "POST"
            )
            or (action == "update_entry_notes" and request.method == "PATCH")
        ):
            codenames = ("change_memberlist",)
        else:
            return None
        return [f"members.{codename}" for codename in codenames]


@extend_schema_view(
    list=extend_schema(summary="List all member lists"),
    retrieve=extend_schema(summary="Get a member list with all entries"),
    create=extend_schema(summary="Create a new member list"),
    update=extend_schema(summary="Update a member list"),
    partial_update=extend_schema(summary="Partially update a member list"),
    destroy=extend_schema(summary="Delete a member list"),
)
class MemberListViewSet(ExportAuditMixin, viewsets.ModelViewSet):
    queryset = MemberList.objects.all()
    permission_classes = [IsAuthenticated, MemberListRolePermissions, StepUpForExports]

    def destroy(self, request, *args, **kwargs):
        member_list = self.get_object()
        if (
            member_list.is_unresolved_legacy
            or hasattr(member_list, "legacy_source_mapping")
            or member_list.legacy_targets.exists()
        ):
            return Response(
                {"detail": "Altlisten und ihre Zuordnungen dürfen nicht gelöscht werden."},
                status=status.HTTP_409_CONFLICT,
            )
        return super().destroy(request, *args, **kwargs)

    @extend_schema(responses=LegacyListPendingSerializer(many=True))
    @action(detail=False, methods=["get"], url_path="pending-resolution", pagination_class=None)
    def pending_resolution(self, request):
        sources = MemberList.objects.filter(
            department__isnull=True, organization_wide=False, legacy_resolved_at__isnull=True
        ).order_by("pk")
        return Response([pending_resolution_data(source) for source in sources])

    @extend_schema(responses=LegacyListPendingSerializer, methods=["GET"])
    @extend_schema(
        request=ResolveLegacyListInputSerializer,
        responses=LegacyListResolutionResultSerializer,
        methods=["POST"],
    )
    @action(detail=True, methods=["get", "post"], url_path="resolve-legacy")
    def resolve_legacy(self, request, pk=None):
        source = get_object_or_404(
            MemberList, pk=pk, department__isnull=True, organization_wide=False, legacy_resolved_at__isnull=True
        )
        if request.method == "GET":
            return Response(pending_resolution_data(source))
        serializer = ResolveLegacyListInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(resolve_legacy_list(source.pk, serializer.validated_data))

    def get_queryset(self):
        queryset = super().get_queryset()
        user = self.request.user
        requested = self.request.query_params.get("department")
        if requested is not None:
            try:
                department_id = int(requested)
            except (TypeError, ValueError) as exc:
                raise serializers.ValidationError({"department": "Ungültige Abteilung."}) from exc
            if (
                not user.is_superuser
                and not user.has_perm("departments.can_access_all_departments")
                and not (user.department_roles.filter(department_id=department_id).exists())
            ):
                raise PermissionDenied("Keine Berechtigung für diese Abteilung.")
            queryset = queryset.filter(department_id=department_id)

        # Unassigned legacy lists remain in a superuser-only migration queue.
        if user.is_superuser:
            return queryset
        queryset = queryset.filter(Q(department__isnull=False) | Q(organization_wide=True))
        invalid_entries = MemberListEntry.objects.filter(member_list_id=OuterRef("pk")).exclude(
            member__departments__id=OuterRef("department_id")
        )
        queryset = queryset.annotate(_has_invalid_entries=Exists(invalid_entries)).filter(
            Q(organization_wide=True) | Q(_has_invalid_entries=False)
        )

        required = MemberListRolePermissions()._required_permissions(self.request, self)
        if required is None:
            return queryset.none()
        if user.has_perm("departments.can_access_all_departments") and all(
            user.has_perm(permission) for permission in required
        ):
            return queryset
        # Organization-wide lists need the organization-wide scope and global rights.
        queryset = queryset.filter(organization_wide=False)

        allowed_ids = set(user.department_roles.values_list("department_id", flat=True))
        for permission in required:
            if user.has_perm(permission):
                continue
            app_label, codename = permission.split(".", 1)
            allowed_ids &= set(
                user.department_roles.filter(
                    groups__permissions__content_type__app_label=app_label,
                    groups__permissions__codename=codename,
                ).values_list("department_id", flat=True)
            )
        return queryset.filter(department_id__in=allowed_ids)

    def _require_list_write(self, member_list):
        if member_list.is_unresolved_legacy or not can_write_list_department(
            self.request.user, member_list.department, "change"
        ):
            raise PermissionDenied("Keine Schreibberechtigung für die Listenabteilung.")

    @staticmethod
    def _require_member_in_list_department(member_list, member):
        if member_list.organization_wide:
            return
        if not member.departments.filter(pk=member_list.department_id).exists():
            raise serializers.ValidationError({"member_id": "Das Mitglied gehört nicht zur Listenabteilung."})

    def get_serializer_class(self):
        if self.action in ("create", "update", "partial_update"):
            return MemberListCreateUpdateSerializer
        if self.action == "retrieve":
            return MemberListDetailSerializer
        return MemberListSerializer

    @action(detail=True, methods=["get", "post"], url_path="attachments", parser_classes=[MultiPartParser, FormParser])
    def attachments(self, request, pk=None):
        """
        GET: List attachments for a member list
        POST: Upload an attachment for a member list
        """
        member_list = self.get_object()

        if request.method == "GET":
            attachments = member_list.attachments.all().order_by("-uploaded_at")
            serializer = AttachmentSerializer(attachments, many=True, context={"request": request})
            return Response(serializer.data)

        self._require_list_write(member_list)

        file_obj = request.FILES.get("file")
        name = request.data.get("name") or (file_obj.name if file_obj else None)
        description = request.data.get("description", "")

        if not file_obj or not name:
            return Response({"detail": "Datei und Name sind erforderlich."}, status=status.HTTP_400_BAD_REQUEST)

        attachment = Attachment.objects.create(
            content_object=member_list,
            file=file_obj,
            name=name,
            description=description,
            uploaded_by=request.user,
        )

        serializer = AttachmentSerializer(attachment, context={"request": request})
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @extend_schema(parameters=[OpenApiParameter("attachment_id", OpenApiTypes.INT, location=OpenApiParameter.PATH)])
    @action(detail=True, methods=["delete"], url_path="attachments/(?P<attachment_id>[^/.]+)")
    def delete_attachment(self, request, pk=None, attachment_id=None):
        """Delete an attachment from a member list."""
        member_list = self.get_object()

        self._require_list_write(member_list)

        attachment = get_object_or_404(member_list.attachments, pk=attachment_id)
        attachment.delete()

        return Response(status=status.HTTP_204_NO_CONTENT)

    # ── Membership management ──────────────────────────────────────────────

    @action(detail=True, methods=["post"])
    def add_member(self, request, pk=None):
        """POST /api/v1/member-lists/{id}/add_member/ — add a member to this list."""
        member_list = self.get_object()
        self._require_list_write(member_list)
        member_id = request.data.get("member_id")
        if not member_id:
            return Response({"error": "member_id erforderlich."}, status=status.HTTP_400_BAD_REQUEST)
        member_id = serializers.IntegerField(min_value=1).run_validation(member_id)
        member = get_object_or_404(Member, pk=member_id)
        self._require_member_in_list_department(member_list, member)

        with transaction.atomic():
            _, created = MemberListEntry.objects.get_or_create(member_list=member_list, member=member)
        return Response(
            {"added": created, "member_count": member_list.member_count},
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )

    @action(detail=True, methods=["post"])
    def remove_member(self, request, pk=None):
        """POST /api/v1/member-lists/{id}/remove_member/ — remove a member from this list."""
        member_list = self.get_object()
        self._require_list_write(member_list)
        member_id = request.data.get("member_id")
        deleted, _ = MemberListEntry.objects.filter(member_list=member_list, member_id=member_id).delete()
        return Response({"removed": bool(deleted), "member_count": member_list.member_count})

    @extend_schema(request=BulkAddInputSerializer, responses=BulkAddResultSerializer)
    @action(detail=True, methods=["post"])
    def bulk_add(self, request, pk=None):
        """POST /api/v1/member-lists/{id}/bulk_add/ — add multiple members at once.

        With ``dry_run`` nothing is written; the answer names who would be added.
        """
        member_list = self.get_object()
        self._require_list_write(member_list)
        if not isinstance(request.data.get("member_ids", []), list):
            return Response({"error": "member_ids muss eine Liste sein."}, status=status.HTTP_400_BAD_REQUEST)
        data = BulkAddInputSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        member_ids = set(data.validated_data["member_ids"])
        members = Member.objects.filter(pk__in=member_ids)
        if not member_list.organization_wide:
            members = members.filter(departments=member_list.department)
        members = list(members.distinct().order_by("lastname", "name"))
        if {member.pk for member in members} != member_ids:
            raise serializers.ValidationError({"member_ids": "Alle Mitglieder müssen zur Listenabteilung gehören."})

        existing = set(member_list.entries.filter(member_id__in=member_ids).values_list("member_id", flat=True))
        new_members = [member for member in members if member.pk not in existing]
        if data.validated_data["dry_run"]:
            return Response(
                {
                    "dry_run": True,
                    "added": len(new_members),
                    "already_in_list": len(existing),
                    "members": [{"member_id": m.pk, "name": m.get_full_name()} for m in new_members],
                    "member_count": member_list.member_count,
                }
            )

        with transaction.atomic():
            added = 0
            for member in members:
                _, created = MemberListEntry.objects.get_or_create(member_list=member_list, member=member)
                added += int(created)

        return Response(
            {
                "dry_run": False,
                "added": added,
                "already_in_list": len(members) - added,
                "members": [],
                "member_count": member_list.member_count,
            }
        )

    # ── Check/uncheck ──────────────────────────────────────────────────────

    @staticmethod
    def _conflict(exc):
        return Response(
            {
                "detail": "Der Eintrag wurde inzwischen von jemand anderem geändert. Der aktuelle Stand wird angezeigt.",
                "code": "conflict",
                "current": entry_state(exc.entry),
            },
            status=status.HTTP_409_CONFLICT,
        )

    @staticmethod
    def _entry_not_found():
        return Response({"error": "Mitglied nicht in dieser Liste."}, status=status.HTTP_404_NOT_FOUND)

    @extend_schema(
        request=EntryCheckInputSerializer,
        responses={200: EntryStateSerializer, 409: EntryConflictSerializer},
    )
    @action(detail=True, methods=["post"])
    def toggle_check(self, request, pk=None):
        """POST /api/v1/member-lists/{id}/toggle_check/ — toggle checked state for one member."""
        member_list = self.get_object()
        self._require_list_write(member_list)
        data = EntryCheckInputSerializer(data=request.data, context={"require_checked": False})
        data.is_valid(raise_exception=True)
        try:
            entry = set_entry_check(
                member_list, data.validated_data["member_id"], None, data.validated_data.get("expected_version")
            )
        except EntryNotFound:
            return self._entry_not_found()
        except EntryVersionConflict as exc:
            return self._conflict(exc)
        return Response(entry_state(entry))

    @extend_schema(
        request=EntryCheckInputSerializer,
        responses={200: EntryStateSerializer, 409: EntryConflictSerializer},
    )
    @action(detail=True, methods=["post"])
    def set_check(self, request, pk=None):
        """POST /api/v1/member-lists/{id}/set_check/ — set checked state for one member explicitly.

        ``expected_version`` (optional) is the version the client saw; a newer
        version on the server answers 409 with the current state.
        """
        member_list = self.get_object()
        self._require_list_write(member_list)
        if request.data.get("checked") is None:
            return Response({"error": "checked erforderlich."}, status=status.HTTP_400_BAD_REQUEST)
        data = EntryCheckInputSerializer(data=request.data, context={"require_checked": True})
        data.is_valid(raise_exception=True)
        try:
            entry = set_entry_check(
                member_list,
                data.validated_data["member_id"],
                data.validated_data["checked"],
                data.validated_data.get("expected_version"),
            )
        except EntryNotFound:
            return self._entry_not_found()
        except EntryVersionConflict as exc:
            return self._conflict(exc)
        return Response(entry_state(entry))

    def _bulk_check(self, request, checked):
        member_list = self.get_object()
        self._require_list_write(member_list)
        data = BulkCheckInputSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        member_ids = data.validated_data.get("member_ids")
        if data.validated_data["dry_run"]:
            candidates = bulk_check_candidates(member_list, checked, member_ids).select_related("member")
            candidates = candidates.order_by("member__lastname", "member__name")
            return Response(
                {
                    "dry_run": True,
                    "count": len(candidates),
                    "entries": [
                        {"member_id": entry.member_id, "name": entry.member.get_full_name(), "version": entry.version}
                        for entry in candidates
                    ],
                }
            )
        if member_ids is None:
            raise serializers.ValidationError(
                {"member_ids": "Sammelaktionen brauchen die Auswahl aus der Vorschau (dry_run)."}
            )
        changed = bulk_set_check(member_list, checked, member_ids)
        entries = member_list.entries.order_by("pk")
        return Response(
            {
                "dry_run": False,
                "changed": changed,
                "skipped": len(set(member_ids)) - changed,
                "checked_count": entries.filter(checked=True).count(),
                "entries": [entry_state(entry) for entry in entries],
            }
        )

    @extend_schema(request=BulkCheckInputSerializer, responses=BulkCheckResultSerializer)
    @action(detail=True, methods=["post"])
    def check_all(self, request, pk=None):
        """POST /api/v1/member-lists/{id}/check_all/ — preview (``dry_run``) or check the previewed members."""
        return self._bulk_check(request, True)

    @extend_schema(request=BulkCheckInputSerializer, responses=BulkCheckResultSerializer)
    @action(detail=True, methods=["post"])
    def uncheck_all(self, request, pk=None):
        """POST /api/v1/member-lists/{id}/uncheck_all/ — preview (``dry_run``) or reset the previewed members."""
        return self._bulk_check(request, False)

    @extend_schema(
        request=EntryNotesInputSerializer,
        responses={200: EntryStateSerializer, 409: EntryConflictSerializer},
    )
    @action(detail=True, methods=["patch"])
    def update_entry_notes(self, request, pk=None):
        """PATCH /api/v1/member-lists/{id}/update_entry_notes/ — set notes on a list entry."""
        member_list = self.get_object()
        self._require_list_write(member_list)
        data = EntryNotesInputSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        try:
            entry = set_entry_notes(
                member_list,
                data.validated_data["member_id"],
                data.validated_data["notes"],
                data.validated_data.get("expected_version"),
            )
        except EntryNotFound:
            return Response({"error": "Eintrag nicht gefunden."}, status=status.HTTP_404_NOT_FOUND)
        except EntryVersionConflict as exc:
            return self._conflict(exc)
        return Response(entry_state(entry))

    @extend_schema(request=CreateFromEventTypeInputSerializer, responses={201: MemberListSerializer})
    @action(detail=False, methods=["post"], url_path="create_from_event_type")
    def create_from_event_type(self, request):
        """
        POST /api/v1/member-lists/create_from_event_type/

        Create a MemberList pre-populated by filtering members based on whether
        they have (or don't have) a log entry of a given type, optionally within
        a date range.
        """
        serializer = CreateFromEventTypeInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        name = data["name"]
        department = data["department"]
        description = data.get("description", "")
        event_type_id = data.get("event_type_id")
        invert = data.get("invert", False)
        date_from = data.get("date_from")
        date_to = data.get("date_to")

        if department is None:
            validate_organization_wide_target()
        if not can_write_list_department(request.user, department, "add"):
            raise PermissionDenied("Keine Schreibberechtigung für die Listenabteilung.")

        # The query parameter can narrow a request, but must never select a
        # different owner than the explicit body field.
        dept_raw = request.query_params.get("department")
        if dept_raw is not None and (department is None or dept_raw != str(department.pk)):
            raise serializers.ValidationError({"department": "Abteilung in URL und Inhalt stimmen nicht überein."})

        if event_type_id is not None:
            event_type = get_object_or_404(EventType, pk=event_type_id)
            if department is not None and event_type.department_id not in (None, department.pk):
                raise serializers.ValidationError({"event_type_id": "Ereignistyp gehört zu einer anderen Abteilung."})

        if department is None:
            base_members = Member.objects.all()
            events_qs = Event.objects.filter(member__in=base_members, type__isnull=False)
        else:
            base_members = Member.objects.filter(departments=department).distinct()
            events_qs = Event.objects.filter(member__in=base_members).filter(
                Q(type__department=department) | Q(type__isnull=False, type__department__isnull=True)
            )

        # Entries shown to parents only count for holders of the parent-notes right (issue #58).
        from members.services.parent_notes import visible_entries_q

        events_qs = events_qs.filter(visible_entries_q(request.user))

        # Filter events matching the criteria
        if event_type_id is not None:
            events_qs = events_qs.filter(type_id=event_type_id)
        if date_from:
            events_qs = events_qs.filter(datetime__gte=date_from)
        if date_to:
            events_qs = events_qs.filter(datetime__lte=date_to)

        member_ids_with_events = set(events_qs.values_list("member_id", flat=True))

        if invert:
            selected_members = list(base_members.exclude(id__in=member_ids_with_events))
        else:
            selected_members = list(base_members.filter(id__in=member_ids_with_events))

        with transaction.atomic():
            member_list = MemberList.objects.create(
                name=name, description=description, department=department, organization_wide=department is None
            )
            MemberListEntry.objects.bulk_create(
                [MemberListEntry(member_list=member_list, member=m) for m in selected_members]
            )

        output_serializer = MemberListSerializer(member_list)
        return Response(output_serializer.data, status=status.HTTP_201_CREATED)

    @extend_schema(
        summary="Export member list entries to Excel with column selection",
        parameters=[
            OpenApiParameter(
                "columns",
                OpenApiTypes.STR,
                description=(
                    "Comma-separated list of column keys to include. "
                    f"Available: {', '.join(ALL_LIST_EXPORT_COLUMNS.keys())}. "
                    "Defaults to basic member fields + checked/notes when omitted."
                ),
            ),
        ],
        responses={(200, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"): OpenApiTypes.BINARY},
    )
    @action(detail=True, methods=["get"], url_path="export-excel", renderer_classes=[PassthroughRenderer])
    def export_excel(self, request, pk=None):
        member_list = self.get_object()
        self.export_department_ids = [member_list.department_id] if member_list.department_id else []
        from rest_framework.request import clone_request

        from members.api.viewsets.parent_viewsets import ParentViewSet

        parent_view = ParentViewSet()
        parent_view.request = clone_request(request, "GET")
        parent_view.action = "list"
        if DepartmentRoleModelPermissions().has_permission(parent_view.request, parent_view):
            visible_parents = parent_view.get_queryset()
        else:
            visible_parents = parent_view.queryset.none()

        # Determine which columns to export
        columns_param = request.query_params.get("columns", "")
        if columns_param:
            requested = [c.strip() for c in columns_param.split(",") if c.strip()]
            selected_columns = [c for c in requested if c in ALL_LIST_EXPORT_COLUMNS]
        else:
            selected_columns = [*MEMBER_EXPORT_DEFAULT_COLUMNS, *LIST_EXTRA_DEFAULT_COLUMNS]
        if not selected_columns:
            selected_columns = [*MEMBER_EXPORT_DEFAULT_COLUMNS, *LIST_EXTRA_DEFAULT_COLUMNS]

        entries = (
            MemberListEntry.objects.filter(member_list=member_list)
            .select_related("member", "member__status")
            .prefetch_related("member__parent_set", "member__departments", "member__groups")
            .order_by("member__lastname", "member__name")
        )

        wb = openpyxl.Workbook()
        ws = wb.active
        # List names are free text; worksheet titles have additional restrictions.
        sheet_name = ILLEGAL_CHARACTERS_RE.sub("", member_list.name)
        ws.title = INVALID_TITLE_REGEX.sub("-", sheet_name).strip()[:31] or "Liste"

        header_fill = PatternFill(start_color="CC0000", end_color="CC0000", fill_type="solid")
        header_font = Font(color="FFFFFF", bold=True)

        for col_idx, col_key in enumerate(selected_columns, start=1):
            cell = ws.cell(row=1, column=col_idx, value=ALL_LIST_EXPORT_COLUMNS[col_key])
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center")

        today = date.today()
        field_context = {"request": request}

        for row_idx, entry in enumerate(entries, start=2):
            member = entry.member
            # Need-to-know: columns without the field right stay empty for this member.
            hidden = hidden_fields(member, field_context)
            parents = list(visible_parents.filter(children=member)[:2])
            p1 = parents[0] if len(parents) > 0 else None
            p2 = parents[1] if len(parents) > 1 else None

            for col_idx, col_key in enumerate(selected_columns, start=1):
                value: str | int = ""
                if col_key in hidden:
                    value = ""
                elif col_key == "list_checked":
                    value = "Ja" if entry.checked else "Nein"
                elif col_key == "list_checked_at":
                    value = entry.checked_at or ""
                elif col_key == "list_notes":
                    value = entry.notes or ""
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
        safe_name = member_list.name.replace("/", "-").replace("\\", "-")[:40]
        response = HttpResponse(
            output.getvalue(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        response["Content-Disposition"] = f'attachment; filename="{safe_name}_{date_str}.xlsx"'
        return response
