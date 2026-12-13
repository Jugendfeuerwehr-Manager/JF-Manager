import json

from django.core.serializers.json import DjangoJSONEncoder
from django.db import transaction
from django.utils import timezone
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from external_sync.api.connector import ConnectorDeviceSerializer
from external_sync.api.serializers import (
    SpondGroupsLookupSerializer,
    SpondTopLevelGroupSerializer,
    SyncBindingSerializer,
    SyncJobActionSerializer,
    SyncJobDetailSerializer,
    SyncJobListSerializer,
    SyncRunSerializer,
)
from external_sync.models import ConnectorDevice, ConnectorSession, SyncBinding, SyncJob, SyncRun
from external_sync.mpf.conflicts import outages
from external_sync.mpf.enrollment import EnrollmentError, create_enrollment_token
from external_sync.services import ProviderNotImplementedError, ProviderRuntimeError, get_provider
from jf_manager_backend.permissions import DepartmentRoleModelPermissions


def _conflict_row(conflict):
    """Konflikt für die Oberfläche: mit dem Datensatz im JF Manager, soweit verknüpft."""
    binding = SyncBinding.objects.filter(job_id=conflict.job_id, external_id=conflict.external_id).first()
    target = binding.content_object if binding else None
    return {
        "id": conflict.pk,
        "entity": conflict.entity,
        "label": str(target) if target is not None else conflict.external_id,
        "field": conflict.field,
        "base": conflict.base,
        "mpf": conflict.mpf_value,
        "jfm": conflict.jfm_value,
        "detected_at": conflict.detected_at,
        "decision": conflict.decision,
        "decided_at": conflict.decided_at,
    }


class ExternalSyncScopeMixin:
    def _user_is_org_wide(self, user):
        return user.is_superuser or user.has_perm("departments.can_access_all_departments")

    def _user_department_ids(self, user):
        return list(user.department_roles.values_list("department_id", flat=True))

    def _filter_by_scope_permission(self, queryset, department_field, permission):
        user = self.request.user
        org_wide = self._user_is_org_wide(user)
        if org_wide and user.has_perm(permission):
            return queryset

        allowed_ids = set(self._user_department_ids(user))
        if not user.has_perm(permission):
            app_label, codename = permission.split(".", 1)
            role_ids = set(
                user.department_roles.filter(
                    groups__permissions__content_type__app_label=app_label,
                    groups__permissions__codename=codename,
                ).values_list("department_id", flat=True)
            )
            allowed_ids = role_ids if org_wide else allowed_ids & role_ids
        return queryset.filter(**{f"{department_field}__in": allowed_ids})


class SyncJobActionPermissions(DepartmentRoleModelPermissions):
    action_permissions = {
        "run_now": "external_sync.run_syncjob",
        "preview": "external_sync.run_syncjob",
        "test_connection": "external_sync.test_syncjob",
        "spond_top_level_groups": "external_sync.test_syncjob",
        "garbage_collect": "external_sync.garbage_collect_syncjob",
        "garbage_collection_preview": "external_sync.garbage_collect_syncjob",
        "connector_token": "external_sync.change_syncjob",
        "connector_devices": "external_sync.view_syncjob",
        "connector_status": "external_sync.view_syncjob",
        "connector_decide": "external_sync.change_syncjob",
        "connector_revoke_device": "external_sync.change_syncjob",
    }

    def _required_permissions(self, request, view):
        action_permission = self.action_permissions.get(view.action)
        if action_permission:
            return [action_permission]
        return super()._required_permissions(request, view)

    def has_permission(self, request, view):
        if view.action == "spond_top_level_groups":
            return view._user_is_org_wide(request.user) and request.user.has_perm("external_sync.test_syncjob")
        return super().has_permission(request, view)

    def has_object_permission(self, request, view, obj):
        if obj.department_id is None:
            required = self._required_permissions(request, view)
            return (
                view._user_is_org_wide(request.user)
                and required is not None
                and all(request.user.has_perm(permission) for permission in required)
            )
        return super().has_object_permission(request, view, obj)


class SyncJobViewSet(ExternalSyncScopeMixin, viewsets.ModelViewSet):
    queryset = SyncJob.objects.select_related("department", "created_by").prefetch_related("runs")
    lookup_value_regex = r"\d+"
    permission_classes = [IsAuthenticated, SyncJobActionPermissions]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["provider", "scope", "department", "run_mode", "enabled", "deletion_mode"]
    search_fields = ["name", "provider"]
    ordering_fields = ["name", "created_at", "updated_at", "last_run_at", "next_run_at"]
    ordering = ["name"]

    def get_queryset(self):
        queryset = super().get_queryset()
        required = SyncJobActionPermissions()._required_permissions(self.request, self)
        if required is None:
            return queryset.none()
        queryset = self._filter_by_scope_permission(queryset, "department_id", required[0])
        department_id = self.request.query_params.get("department")
        if department_id:
            queryset = queryset.filter(department_id=department_id)
        return queryset

    def get_serializer_class(self):
        if self.action in {"list"}:
            return SyncJobListSerializer
        if self.action in {"spond_top_level_groups"}:
            return SpondGroupsLookupSerializer
        if self.action in {
            "run_now",
            "preview",
            "test_connection",
            "garbage_collection_preview",
            "garbage_collect",
            "connector_token",
            "connector_revoke_device",
        }:
            return SyncJobActionSerializer
        if self.action == "connector_devices":
            return ConnectorDeviceSerializer
        return SyncJobDetailSerializer

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    def _json_safe_summary(self, payload):
        """Convert provider payload to JSON-safe data for JSONField storage."""
        return json.loads(json.dumps(payload, cls=DjangoJSONEncoder))

    def _record_failed_run(self, job, user, trigger, error_message):
        now = timezone.now()
        run = SyncRun.objects.create(
            job=job,
            triggered_by=user,
            status=SyncRun.Status.FAILED,
            trigger=trigger,
            started_at=now,
            finished_at=now,
            error_message=error_message,
            summary={"provider": job.provider, "implemented": False},
        )
        job.last_run_at = now
        job.last_error = error_message
        job.save(update_fields=["last_run_at", "last_error", "updated_at"])
        return run

    @action(detail=True, methods=["post"])
    def test_connection(self, request, pk=None):
        job = self.get_object()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        job.last_tested_at = timezone.now()

        try:
            provider = get_provider(job.provider)
            result = provider.test_connection(job)
            job.last_test_status = bool(result.get("ok"))
            job.last_error = "" if job.last_test_status else result.get("message", "")
            job.save(update_fields=["last_tested_at", "last_test_status", "last_error", "updated_at"])
            return Response(result)
        except ProviderRuntimeError as exc:
            job.last_test_status = False
            job.last_error = str(exc)
            job.save(update_fields=["last_tested_at", "last_test_status", "last_error", "updated_at"])
            return Response({"ok": False, "detail": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)
        except ProviderNotImplementedError as exc:
            job.last_test_status = False
            job.last_error = str(exc)
            job.save(update_fields=["last_tested_at", "last_test_status", "last_error", "updated_at"])
            return Response({"ok": False, "detail": str(exc)}, status=status.HTTP_501_NOT_IMPLEMENTED)

    @action(detail=True, methods=["post"])
    def run_now(self, request, pk=None):
        job = self.get_object()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            provider = get_provider(job.provider)
            result = provider.run(job=job, triggered_by=request.user)
            summary = self._json_safe_summary(result)
            run = SyncRun.objects.create(
                job=job,
                triggered_by=request.user,
                status=SyncRun.Status.SUCCEEDED,
                trigger="manual",
                started_at=result.get("started_at", timezone.now()),
                finished_at=result.get("finished_at", timezone.now()),
                summary=summary,
                imported_members=result.get("imported_members", 0),
                imported_groups=result.get("imported_groups", 0),
                updated_members=result.get("updated_members", 0),
                updated_groups=result.get("updated_groups", 0),
                flagged_for_review=result.get("flagged_for_review", 0),
                deleted_objects=result.get("deleted_objects", 0),
            )
            job.last_run_at = run.finished_at
            job.last_success_at = run.finished_at
            job.last_error = ""
            job.save(update_fields=["last_run_at", "last_success_at", "last_error", "updated_at"])
            return Response(SyncRunSerializer(run).data, status=status.HTTP_201_CREATED)
        except ProviderNotImplementedError as exc:
            run = self._record_failed_run(job, request.user, "manual", str(exc))
            return Response(SyncRunSerializer(run).data, status=status.HTTP_501_NOT_IMPLEMENTED)
        except ProviderRuntimeError as exc:
            run = self._record_failed_run(job, request.user, "manual", str(exc))
            return Response(SyncRunSerializer(run).data, status=status.HTTP_502_BAD_GATEWAY)

    @action(detail=True, methods=["post"])
    def preview(self, request, pk=None):
        """Change preview before a run (UX-08.1): the provider runs inside a transaction that is
        always rolled back, so the counts match a real run while nothing is stored."""
        job = self.get_object()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            with transaction.atomic():
                result = get_provider(job.provider).run(job=job, triggered_by=request.user)
                transaction.set_rollback(True)
        except ProviderNotImplementedError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_501_NOT_IMPLEMENTED)
        except ProviderRuntimeError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)
        keys = (
            "imported_members",
            "imported_groups",
            "updated_members",
            "updated_groups",
            "flagged_for_review",
            "deleted_objects",
        )
        return Response({"job": job.pk, "counts": {key: result.get(key, 0) for key in keys}})

    @action(detail=False, methods=["post"], url_path="spond-top-level-groups")
    def spond_top_level_groups(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            provider = get_provider("spond")
            groups = provider.list_top_level_groups(credentials=serializer.validated_data)
            return Response({"results": SpondTopLevelGroupSerializer(groups, many=True).data})
        except ProviderRuntimeError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)
        except ProviderNotImplementedError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_501_NOT_IMPLEMENTED)

    @action(detail=True, methods=["get"], url_path="garbage-collection-preview")
    def garbage_collection_preview(self, request, pk=None):
        job = self.get_object()
        bindings = job.bindings.filter(is_deleted_in_source=True, pending_garbage_collection=True).order_by(
            "object_type", "external_name", "external_id"
        )
        return Response(
            {
                "job": job.id,
                "pending_count": bindings.count(),
                "items": SyncBindingSerializer(bindings[:100], many=True).data,
            }
        )

    @action(detail=True, methods=["post"], url_path="garbage-collect")
    def garbage_collect(self, request, pk=None):
        job = self.get_object()
        bindings = job.bindings.filter(is_deleted_in_source=True, pending_garbage_collection=True)
        deleted_count = bindings.count()
        bindings.delete()
        return Response({"job": job.id, "deleted_count": deleted_count})

    @action(detail=True, methods=["post"], url_path="connector-token")
    def connector_token(self, request, pk=None):
        """Einmal-Kopplungscode für einen MPF-Connector; der Klartext wird nur hier einmal ausgegeben."""
        job = self.get_object()
        try:
            token, record = create_enrollment_token(job, created_by=request.user)
        except EnrollmentError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"token": token, "expires_at": record.expires_at}, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["get"], url_path="connector-devices")
    def connector_devices(self, request, pk=None):
        job = self.get_object()
        devices = job.connector_devices.all()
        return Response({"results": ConnectorDeviceSerializer(devices, many=True).data})

    @action(detail=True, methods=["get"], url_path="connector-status")
    def connector_status(self, request, pk=None):
        """Zustand der MPF-Anbindung für den Admin-Bereich: Geräte (verbunden?), offene Ausgänge, letzter Kontakt."""
        from datetime import timedelta

        job = self.get_object()
        now = timezone.now()
        online_after = now - timedelta(minutes=2)  # der Connector meldet sich mindestens jede Minute
        devices = []
        for device in job.connector_devices.order_by("-last_seen_at"):
            row = ConnectorDeviceSerializer(device).data
            row["connected"] = device.status == ConnectorDevice.Status.ACTIVE and bool(
                device.last_seen_at and device.last_seen_at >= online_after
            )
            devices.append(row)
        pending = job.outbox_events.filter(acked_at__isnull=True)
        oldest = pending.order_by("created_at").values_list("created_at", flat=True).first()
        return Response(
            {
                "job": {"id": job.pk, "name": job.name, "enabled": job.enabled},
                "devices": devices,
                "connected": any(d["connected"] for d in devices),
                "outbox": {
                    "pending": pending.count(),
                    "oldest_pending_at": oldest,
                    "sent_24h": job.outbox_events.filter(acked_at__gte=now - timedelta(hours=24)).count(),
                },
                "accounts_waiting": job.accounts.filter(approved_at__isnull=True, is_active_source=True).count(),
                "sessions": [
                    {
                        "connected_at": s.connected_at,
                        "disconnected_at": s.disconnected_at,
                        "reason": s.reason,
                        "device": s.device.name,
                    }
                    for s in ConnectorSession.objects.filter(device__job=job).select_related("device")[:10]
                ],
                "outages": outages(job),
                "conflicts": [_conflict_row(c) for c in job.conflicts.filter(resolved_at__isnull=True)[:200]],
            }
        )

    @action(detail=True, methods=["get", "post"], url_path="leading-modules")
    def leading_modules(self, request, pk=None):
        """Ablösung (Phase J): MPF-Module, die im JF Manager führend sind. In MPF setzt der Connector sie für alle
        Benutzer außer Administratoren auf „nur lesen“ (Recht 1) und merkt sich die vorherigen Rechte; ein entferntes
        Modul bekommt sie zurück."""
        from external_sync.mpf.leading import MODULES, clean_modules

        job = self.get_object()
        if request.method == "POST":
            modules = clean_modules(request.data.get("modules"))
            job.config = {**(job.config or {}), "leading_modules": modules}
            job.save(update_fields=["config", "updated_at"])
        config = job.config or {}
        return Response(
            {
                "modules": config.get("leading_modules", []),
                "applied": config.get("leading_applied", {}),
                "available": [{"code": code, "label": label} for code, label in MODULES],
            }
        )

    @action(detail=True, methods=["post"], url_path=r"conflicts/(?P<conflict_id>\d+)/decide")
    def connector_decide(self, request, pk=None, conflict_id=None):
        """Konflikt entscheiden: ``take`` = mpf | jfm. Der Connector setzt es beim nächsten Abgleich um."""
        job = self.get_object()
        conflict = job.conflicts.filter(pk=conflict_id, resolved_at__isnull=True).first()
        if conflict is None:
            return Response(
                {"detail": "Konflikt nicht gefunden oder schon erledigt."}, status=status.HTTP_404_NOT_FOUND
            )
        take = request.data.get("take")
        if take not in {"mpf", "jfm"}:
            return Response({"take": "mpf oder jfm"}, status=status.HTTP_400_BAD_REQUEST)
        conflict.decision = take
        conflict.decided_by = request.user
        conflict.decided_at = timezone.now()
        conflict.save(update_fields=["decision", "decided_by", "decided_at"])
        return Response(_conflict_row(conflict))

    @action(detail=True, methods=["post"], url_path=r"connector-devices/(?P<device_id>\d+)/revoke")
    def connector_revoke_device(self, request, pk=None, device_id=None):
        job = self.get_object()
        device = job.connector_devices.filter(pk=device_id).first()
        if device is None:
            return Response({"detail": "Gerät nicht gefunden."}, status=status.HTTP_404_NOT_FOUND)
        device.status = ConnectorDevice.Status.REVOKED
        device.save(update_fields=["status"])
        return Response(ConnectorDeviceSerializer(device).data)


class SyncRunViewSet(ExternalSyncScopeMixin, viewsets.ReadOnlyModelViewSet):
    queryset = SyncRun.objects.select_related("job", "job__department", "triggered_by")
    lookup_value_regex = r"\d+"
    serializer_class = SyncRunSerializer
    permission_classes = [IsAuthenticated, DepartmentRoleModelPermissions]
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ["job", "status", "trigger", "job__provider", "job__department"]
    ordering_fields = ["created_at", "started_at", "finished_at"]
    ordering = ["-created_at"]

    def get_queryset(self):
        queryset = super().get_queryset()
        return self._filter_by_scope_permission(queryset, "job__department_id", "external_sync.view_syncrun")
