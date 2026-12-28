"""
Enhanced ViewSets for Qualifications API.
Follows modular pattern from orders.api.viewsets with custom actions.
"""

from datetime import date

from dateutil.relativedelta import relativedelta
from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import DjangoModelPermissions, IsAuthenticated
from rest_framework.response import Response

from departments.mixins import DepartmentScopeViewSetMixin
from jf_manager_backend.permissions import DepartmentRoleModelPermissions, OrgWideWritePermission
from members.api_serializers import AttachmentSerializer
from members.models import Attachment
from qualifications.models import Qualification, QualificationType, SpecialTask, SpecialTaskType

from ..filters import (
    EXPIRY_WINDOWS,
    QualificationFilter,
    SpecialTaskFilter,
    current_qualifications,
    expiring_within,
    without_evidence,
)
from ..serializers import (
    QualificationCreateSerializer,
    QualificationDetailSerializer,
    QualificationListSerializer,
    QualificationTypeListSerializer,
    QualificationTypeSerializer,
    QualificationUpdateSerializer,
    SpecialTaskCreateSerializer,
    SpecialTaskDetailSerializer,
    SpecialTaskListSerializer,
    SpecialTaskTypeSerializer,
    SpecialTaskUpdateSerializer,
)


class PersonDepartmentRoleModelPermissions(DepartmentRoleModelPermissions):
    """Check the real department of a qualification's member or task's member."""

    def _required_permissions(self, request, view):
        if view.action == "end_task":
            return ["qualifications.change_specialtask"]
        if view.action in ("attachments", "delete_attachment") and request.method not in ("GET", "HEAD", "OPTIONS"):
            return [f"qualifications.change_{view.queryset.model._meta.model_name}"]
        return super()._required_permissions(request, view)

    def has_object_permission(self, request, view, obj):
        user = request.user
        if user.is_superuser:
            return True
        required = self._required_permissions(request, view)
        if required is None:
            return False
        if obj.member_id is None:
            return (
                obj.user_id == user.pk
                and all(user.has_perm(name) or name in self._department_role_permissions(request) for name in required)
            ) or (view._user_is_org_wide(user) and all(user.has_perm(name) for name in required))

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


class PersonDepartmentScopeMixin(DepartmentScopeViewSetMixin):
    """Apply member department and action rights to person-linked records."""

    def _validate_person_target(self, serializer):
        member = serializer.validated_data.get("member", getattr(serializer.instance, "member", None))
        person = serializer.validated_data.get("user", getattr(serializer.instance, "user", None))
        candidate = self.queryset.model(member=member, user=person)
        permission = PersonDepartmentRoleModelPermissions()
        if not permission.has_object_permission(self.request, self, candidate):
            raise ValidationError({"member": "Keine Schreibberechtigung für die Zielperson."})

    def _deny_own(self, member_id=None, person_user_id=None):
        """Four-eyes (PORTAL-04, E14): evidence about oneself or one's own children is kept by someone else."""
        from portal.self_records import deny_own_evidence

        deny_own_evidence(self.request.user, member_id=member_id, person_user_id=person_user_id)

    def _deny_own_object(self, obj):
        self._deny_own(member_id=obj.member_id, person_user_id=obj.user_id)

    def perform_create(self, serializer):
        self._validate_person_target(serializer)
        member = serializer.validated_data.get("member")
        person = serializer.validated_data.get("user")
        self._deny_own(member_id=getattr(member, "pk", None), person_user_id=getattr(person, "pk", None))
        serializer.save(created_by=self.request.user)

    def perform_update(self, serializer):
        self._validate_person_target(serializer)
        self._deny_own_object(serializer.instance)
        member = serializer.validated_data.get("member")
        person = serializer.validated_data.get("user")
        self._deny_own(member_id=getattr(member, "pk", None), person_user_id=getattr(person, "pk", None))
        serializer.save()

    def perform_destroy(self, instance):
        self._deny_own_object(instance)
        instance.delete()

    def _scope_person_queryset(self, queryset, permission, *, filter_permission=True):
        user = self.request.user
        requested_dept = self._resolve_requested_department(user)
        org_wide = self._user_is_org_wide(user)
        global_right = user.is_superuser or user.has_perm(permission)

        if org_wide and requested_dept is None and (global_right or not filter_permission):
            return queryset

        department_ids = {requested_dept} if requested_dept is not None else set(self._user_department_ids(user))
        if filter_permission and not global_right:
            app_label, codename = permission.split(".", 1)
            right_ids = set(
                user.department_roles.filter(
                    groups__permissions__content_type__app_label=app_label,
                    groups__permissions__codename=codename,
                ).values_list("department_id", flat=True)
            )
            if org_wide and requested_dept is None:
                department_ids = right_ids
            else:
                department_ids &= right_ids

        scope = Q(member__departments__id__in=department_ids)
        if requested_dept is None and (global_right or department_ids):
            scope |= Q(user=user)
        return queryset.filter(scope).distinct()


class QualificationTypeViewSet(viewsets.ModelViewSet):
    """ViewSet for QualificationType"""

    queryset = QualificationType.objects.prefetch_related("includes").order_by("name")
    permission_classes = [IsAuthenticated, DjangoModelPermissions, OrgWideWritePermission]
    filterset_fields = ["expires"]
    search_fields = ["name", "description"]
    ordering_fields = ["name"]

    def get_serializer_class(self):
        if self.action == "list":
            return QualificationTypeListSerializer
        return QualificationTypeSerializer

    def perform_destroy(self, instance):
        # Mit MPF verknüpft und in Gebrauch: Löschen würde alle Nachweise (auch in MPF) mitlöschen.
        from django.contrib.contenttypes.models import ContentType

        from external_sync.models import SyncBinding

        used = Qualification.objects.filter(type=instance).count()
        linked = SyncBinding.objects.filter(
            content_type=ContentType.objects.get_for_model(QualificationType), object_id=instance.pk
        ).exists()
        if used and linked:
            raise ValidationError(
                {
                    "detail": f"„{instance.name}“ wird von {used} Nachweis(en) verwendet und ist mit MPF verknüpft. "
                    "Bitte zuerst die Nachweise einem anderen Typ zuordnen oder einzeln entfernen."
                }
            )
        instance.delete()


class QualificationViewSet(PersonDepartmentScopeMixin, viewsets.ModelViewSet):
    """ViewSet for Qualifications with custom actions"""

    queryset = Qualification.objects.select_related("member", "user", "type", "created_by").prefetch_related(
        "attachments__uploaded_by"
    )
    permission_classes = [IsAuthenticated, PersonDepartmentRoleModelPermissions]
    filterset_class = QualificationFilter
    search_fields = [
        "member__first_name",
        "member__last_name",
        "user__first_name",
        "user__last_name",
        "type__name",
        "issued_by",
    ]
    ordering_fields = ["date_acquired", "date_expires"]
    ordering = ["-date_acquired"]

    def get_queryset(self):
        base_qs = Qualification.objects.select_related("member", "user", "type", "created_by").prefetch_related(
            "attachments__uploaded_by"
        )
        return self._hide_medical(
            self._scope_person_queryset(
                base_qs,
                "qualifications.view_qualification",
                filter_permission=self.action not in ("retrieve", "update", "partial_update", "destroy")
                and not (self.action in ("attachments", "delete_attachment") and self.request.method != "GET"),
            )
        )

    def _hide_medical(self, queryset):
        """Medizinische Nachweise (z. B. G26, Art. 9 DSGVO) nur mit dem Gesundheitsrecht in einer Abteilung des
        Mitglieds. Anhänge erben das, weil ihre Sichtbarkeit aus diesem Queryset abgeleitet wird."""
        user = self.request.user
        permission = "members.view_member_health"
        if user.is_superuser or (self._user_is_org_wide(user) and user.has_perm(permission)):
            return queryset
        if user.has_perm(permission):
            department_ids = set(self._user_department_ids(user))
        else:
            department_ids = set(
                user.department_roles.filter(
                    groups__permissions__content_type__app_label="members",
                    groups__permissions__codename="view_member_health",
                ).values_list("department_id", flat=True)
            )
        visible = (
            Q(type__is_medical=False)
            | Q(member__departments__id__in=department_ids)
            | Q(member__isnull=True, user=user)
        )
        return queryset.filter(visible).distinct()

    def get_serializer_class(self):
        if self.action == "list":
            return QualificationListSerializer
        elif self.action == "create":
            return QualificationCreateSerializer
        elif self.action in ["update", "partial_update"]:
            return QualificationUpdateSerializer
        return QualificationDetailSerializer

    @action(detail=False, methods=["get"])
    def statistics(self, request):
        """
        GET /api/v1/qualifications/statistics/

        Returns dashboard statistics
        """
        qualifications_qs = self._hide_medical(
            self._scope_person_queryset(Qualification.objects.all(), "qualifications.view_qualification")
        )
        special_tasks_qs = self._scope_person_queryset(SpecialTask.objects.all(), "qualifications.view_specialtask")

        today = date.today()
        # Renewed qualifications keep their old record as history; only the latest one counts.
        current_qs = current_qualifications(qualifications_qs)

        # Calculate statistics
        expired = current_qs.filter(date_expires__lt=today)
        expiring = expiring_within(current_qs, EXPIRY_WINDOWS[0], today)
        active_tasks = special_tasks_qs.filter(Q(end_date__isnull=True) | Q(end_date__gt=today))
        completed_tasks = special_tasks_qs.filter(end_date__lte=today)

        # Recent and expiring lists
        recent = qualifications_qs.select_related("member", "user", "type").order_by("-date_acquired")[:5]
        expiring_list = expiring.select_related("member", "user", "type").order_by("date_expires")[:10]
        active_tasks_list = active_tasks.select_related("member", "user", "task").order_by("-start_date")[:10]

        return Response(
            {
                "total_qualifications": qualifications_qs.count(),
                "expired_qualifications": expired.count(),
                "expiring_qualifications": expiring.count(),
                "expiring_by_window": {
                    str(days): expiring_within(current_qs, days, today).count() for days in EXPIRY_WINDOWS
                },
                "without_evidence": without_evidence(current_qs).count(),
                "active_special_tasks": active_tasks.count(),
                "completed_special_tasks": completed_tasks.count(),
                "recent_qualifications": QualificationListSerializer(recent, many=True).data,
                "expiring_qualifications_list": QualificationListSerializer(expiring_list, many=True).data,
                "active_special_tasks_list": SpecialTaskListSerializer(active_tasks_list, many=True).data,
            }
        )

    @action(detail=False, methods=["post"])
    def calculate_expiry(self, request):
        """
        POST /api/v1/qualifications/calculate-expiry/

        Body: {
            "type_id": 1,
            "date_acquired": "2025-10-17"
        }

        Returns: {
            "date_expires": "2027-10-17" or null
        }
        """
        type_id = request.data.get("type_id")
        date_acquired_str = request.data.get("date_acquired")

        if not type_id or not date_acquired_str:
            return Response(
                {"error": "Qualifikationstyp und Erwerbsdatum sind erforderlich."}, status=status.HTTP_400_BAD_REQUEST
            )

        try:
            qual_type = QualificationType.objects.get(id=type_id)
            date_acquired = date.fromisoformat(date_acquired_str)
        except QualificationType.DoesNotExist:
            return Response({"error": "Qualifikationstyp nicht gefunden."}, status=status.HTTP_400_BAD_REQUEST)
        except ValueError:
            return Response({"error": "Das Erwerbsdatum ist ungültig."}, status=status.HTTP_400_BAD_REQUEST)

        if qual_type.expires and qual_type.validity_period:
            date_expires = date_acquired + relativedelta(months=qual_type.validity_period)
            return Response({"date_expires": date_expires.isoformat()})

        return Response({"date_expires": None})

    @action(detail=True, methods=["get", "post"], url_path="attachments", parser_classes=[MultiPartParser, FormParser])
    def attachments(self, request, pk=None):
        """
        GET: List attachments for a qualification
        POST: Upload an attachment for a qualification
        """
        qualification = self.get_object()
        if request.method != "GET":
            self._deny_own_object(qualification)

        if request.method == "GET":
            # List attachments
            attachments = qualification.attachments.select_related("uploaded_by").order_by("-uploaded_at")
            serializer = AttachmentSerializer(attachments, many=True, context={"request": request})
            return Response(serializer.data)

        elif request.method == "POST":
            # Upload attachment
            file_obj = request.FILES.get("file")
            name = request.data.get("name") or (file_obj.name if file_obj else None)
            description = request.data.get("description", "")

            if not file_obj or not name:
                return Response({"detail": "Datei und Name sind erforderlich."}, status=status.HTTP_400_BAD_REQUEST)

            attachment = Attachment.objects.create(
                content_object=qualification,
                file=file_obj,
                name=name,
                description=description,
                uploaded_by=request.user,
            )

            serializer = AttachmentSerializer(attachment, context={"request": request})
            return Response(serializer.data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["delete"], url_path="attachments/(?P<attachment_id>[^/.]+)")
    def delete_attachment(self, request, pk=None, attachment_id=None):
        """Delete an attachment from a qualification."""
        qualification = self.get_object()
        self._deny_own_object(qualification)

        attachment = get_object_or_404(qualification.attachments, pk=attachment_id)
        attachment.delete()

        return Response(status=status.HTTP_204_NO_CONTENT)


class SpecialTaskTypeViewSet(viewsets.ModelViewSet):
    """ViewSet for SpecialTaskType"""

    queryset = SpecialTaskType.objects.all().order_by("name")
    serializer_class = SpecialTaskTypeSerializer
    permission_classes = [IsAuthenticated, DjangoModelPermissions, OrgWideWritePermission]
    search_fields = ["name", "description"]
    ordering_fields = ["name"]


class SpecialTaskViewSet(PersonDepartmentScopeMixin, viewsets.ModelViewSet):
    """ViewSet for Special Tasks with custom actions"""

    queryset = SpecialTask.objects.select_related("member", "user", "task", "created_by").prefetch_related(
        "attachments__uploaded_by"
    )
    permission_classes = [IsAuthenticated, PersonDepartmentRoleModelPermissions]
    filterset_class = SpecialTaskFilter
    search_fields = ["member__first_name", "member__last_name", "user__first_name", "user__last_name", "task__name"]
    ordering_fields = ["start_date", "end_date"]
    ordering = ["-start_date"]

    def get_queryset(self):
        base_qs = SpecialTask.objects.select_related("member", "user", "task", "created_by").prefetch_related(
            "attachments__uploaded_by"
        )
        return self._scope_person_queryset(
            base_qs,
            "qualifications.view_specialtask",
            filter_permission=self.action not in ("retrieve", "update", "partial_update", "destroy", "end_task")
            and not (self.action in ("attachments", "delete_attachment") and self.request.method != "GET"),
        )

    def get_serializer_class(self):
        if self.action == "list":
            return SpecialTaskListSerializer
        elif self.action == "create":
            return SpecialTaskCreateSerializer
        elif self.action in ["update", "partial_update"]:
            return SpecialTaskUpdateSerializer
        return SpecialTaskDetailSerializer

    @action(detail=True, methods=["post"])
    def end_task(self, request, pk=None):
        """
        POST /api/v1/specialtasks/{id}/end-task/

        Sets end_date to today
        """
        task = self.get_object()
        self._deny_own_object(task)

        if task.end_date and task.end_date <= date.today():
            return Response({"error": "Die Sonderaufgabe ist schon beendet."}, status=status.HTTP_400_BAD_REQUEST)

        task.end_date = date.today()
        task.save()

        serializer = self.get_serializer(task)
        return Response(serializer.data)

    @action(detail=True, methods=["get", "post"], url_path="attachments", parser_classes=[MultiPartParser, FormParser])
    def attachments(self, request, pk=None):
        """
        GET: List attachments for a special task
        POST: Upload an attachment for a special task
        """
        task = self.get_object()
        if request.method != "GET":
            self._deny_own_object(task)

        if request.method == "GET":
            # List attachments
            attachments = task.attachments.select_related("uploaded_by").order_by("-uploaded_at")
            serializer = AttachmentSerializer(attachments, many=True, context={"request": request})
            return Response(serializer.data)

        elif request.method == "POST":
            # Upload attachment
            file_obj = request.FILES.get("file")
            name = request.data.get("name") or (file_obj.name if file_obj else None)
            description = request.data.get("description", "")

            if not file_obj or not name:
                return Response({"detail": "Datei und Name sind erforderlich."}, status=status.HTTP_400_BAD_REQUEST)

            attachment = Attachment.objects.create(
                content_object=task, file=file_obj, name=name, description=description, uploaded_by=request.user
            )

            serializer = AttachmentSerializer(attachment, context={"request": request})
            return Response(serializer.data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["delete"], url_path="attachments/(?P<attachment_id>[^/.]+)")
    def delete_attachment(self, request, pk=None, attachment_id=None):
        """Delete an attachment from a special task."""
        task = self.get_object()
        self._deny_own_object(task)

        attachment = get_object_or_404(task.attachments, pk=attachment_id)
        attachment.delete()

        return Response(status=status.HTTP_204_NO_CONTENT)
