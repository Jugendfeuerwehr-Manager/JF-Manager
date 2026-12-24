"""Demand per function, matrix, bulk recording and handed-in evidence.

Rights are checked per department with ``qualifications.access``; the ``department`` parameter only chooses among the
departments the account may read.
"""

from django.db.models import Prefetch
from django.shortcuts import get_object_or_404
from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.permissions import BasePermission, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from departments.models import Department
from jf_manager_backend.private_media import private_file_response
from portal.people import portal_self
from portal.permissions import PortalAccountRequired, StaffAccountRequired

from ... import access, bulk, own, readiness, submissions
from ...models import EvidenceSubmission, FunctionRequirement, QualificationType


class EvidenceAccess(StaffAccountRequired):
    """Staff accounts that may read evidence in at least one department; each action checks the exact one."""

    message = "Keine Berechtigung für Nachweise."

    def has_permission(self, request, view):
        if not request.user.is_authenticated or not super().has_permission(request, view):
            return False
        return request.user.is_superuser or bool(access.departments_for(request.user, access.VIEW))


def chosen_department(request, permission=access.VIEW):
    """The department asked for, or the first one allowed; a foreign one looks like an unknown one."""
    allowed = [d.pk for d in access.departments_for(request.user, permission)]
    wanted = request.query_params.get("department")
    if wanted:
        if not wanted.isdigit() or int(wanted) not in allowed:
            raise NotFound("Abteilung nicht gefunden.")
        return int(wanted)
    if not allowed:
        raise PermissionDenied("Keine Berechtigung für Nachweise.")
    favorite = request.user.favorite_department_id
    return favorite if favorite in allowed else allowed[0]


class FunctionInput(serializers.ModelSerializer):
    types = serializers.PrimaryKeyRelatedField(many=True, queryset=QualificationType.objects.all(), allow_empty=False)
    needed = serializers.IntegerField(min_value=0, max_value=500)
    department = serializers.PrimaryKeyRelatedField(queryset=Department.objects.filter(is_active=True))

    class Meta:
        model = FunctionRequirement
        fields = ["id", "department", "name", "needed", "types", "sort_order"]
        extra_kwargs = {"sort_order": {"required": False}}
        validators = []

    def validate(self, attrs):
        department = attrs.get("department", getattr(self.instance, "department", None))
        name = attrs.get("name", getattr(self.instance, "name", ""))
        same = FunctionRequirement.objects.filter(department=department, name__iexact=name)
        if self.instance:
            if department != self.instance.department:
                raise serializers.ValidationError({"department": "Die Abteilung lässt sich nicht ändern."})
            same = same.exclude(pk=self.instance.pk)
        if same.exists():
            raise serializers.ValidationError({"name": "Diese Funktion gibt es schon."})
        return attrs


class ReadinessViewSet(viewsets.GenericViewSet):
    """GET /readiness/ — people per function; POST, PATCH, DELETE — the demand (own right)."""

    permission_classes = [IsAuthenticated, EvidenceAccess]
    serializer_class = FunctionInput
    queryset = FunctionRequirement.objects.none()

    def list(self, request):
        return Response(readiness.overview(request.user, chosen_department(request)))

    def _require_manage(self, department_id):
        if not access.may(self.request.user, access.MANAGE_DEMAND, department_id):
            raise PermissionDenied("Den Bedarf legt eine berechtigte Führungskraft fest.")

    def _function(self, pk):
        allowed = [d.pk for d in access.departments_for(self.request.user, access.VIEW)]
        row = get_object_or_404(FunctionRequirement, pk=pk, department__in=allowed)
        self._require_manage(row.department_id)
        return row

    def create(self, request):
        data = FunctionInput(data=request.data)
        data.is_valid(raise_exception=True)
        self._require_manage(data.validated_data["department"].pk)
        data.save()
        return Response(data.data, status=201)

    def partial_update(self, request, pk=None):
        row = self._function(pk)
        data = FunctionInput(row, data=request.data, partial=True)
        data.is_valid(raise_exception=True)
        types = data.validated_data.get("types")
        if types is not None and not access.may(request.user, access.HEALTH, row.department_id):
            # Not visible to this account, so it cannot have meant to drop it.
            data.validated_data["types"] = [*types, *row.types.filter(is_medical=True)]
        data.save()
        return Response(data.data)

    def destroy(self, request, pk=None):
        self._function(pk).delete()
        return Response(status=204)


class MatrixView(APIView):
    """GET /qualifications/matrix/?department= — people by type."""

    permission_classes = [IsAuthenticated, EvidenceAccess]

    def get(self, request):
        return Response(readiness.matrix(request.user, chosen_department(request)))


class BulkRow(serializers.Serializer):
    member = serializers.IntegerField(min_value=1)
    passed = serializers.BooleanField(default=True)


class BulkInput(serializers.Serializer):
    type = serializers.PrimaryKeyRelatedField(queryset=QualificationType.objects.all())
    date_acquired = serializers.DateField()
    date_expires = serializers.DateField(required=False, allow_null=True)
    issued_by = serializers.CharField(max_length=200, allow_blank=True, required=False, default="")
    note = serializers.CharField(max_length=500, allow_blank=True, required=False, default="")
    people = BulkRow(many=True, allow_empty=False, max_length=bulk.MAX_PEOPLE)

    def validate(self, attrs):
        expires = attrs.get("date_expires")
        if expires and expires < attrs["date_acquired"]:
            raise serializers.ValidationError({"date_expires": "Das Ablaufdatum liegt vor dem Erwerb."})
        return attrs


class BulkView(APIView):
    """GET — who can be chosen and who attended; POST — one record per person, all or nothing."""

    permission_classes = [IsAuthenticated, EvidenceAccess]

    def get(self, request):
        department_id = chosen_department(request, access.ADD)
        kind = None
        if wanted := request.query_params.get("type"):
            kind = get_object_or_404(QualificationType, pk=wanted if wanted.isdigit() else 0)
            if kind.is_medical and not access.may(request.user, access.HEALTH, department_id):
                raise PermissionDenied("Medizinische Nachweise darf nur sehen, wer das Gesundheitsrecht hat.")
        return Response(bulk.candidates(request.user, department_id, kind))

    def post(self, request):
        data = BulkInput(data=request.data)
        data.is_valid(raise_exception=True)
        values = data.validated_data
        rows = bulk.record(
            request.user,
            kind=values["type"],
            acquired=values["date_acquired"],
            expires=values.get("date_expires"),
            issued_by=values["issued_by"],
            note=values["note"],
            people=values["people"],
        )
        return Response({"created": len(rows)}, status=201)


class DecisionInput(serializers.Serializer):
    accept = serializers.BooleanField()
    date_acquired = serializers.DateField(required=False, allow_null=True)
    reason = serializers.CharField(max_length=300, allow_blank=True, required=False, default="")


class SubmissionViewSet(viewsets.GenericViewSet):
    """Handed-in evidence for those who may record it: list, file, decision."""

    permission_classes = [IsAuthenticated, EvidenceAccess]
    queryset = EvidenceSubmission.objects.none()
    serializer_class = DecisionInput

    def get_queryset(self):
        rows = EvidenceSubmission.objects.select_related("member", "type").prefetch_related(
            Prefetch("member__departments", queryset=Department.objects.order_by("name"))
        )
        return access.visible_submissions(self.request.user, rows)

    def list(self, request):
        rows = self.paginate_queryset(self.get_queryset().filter(status=EvidenceSubmission.Status.OPEN))
        return self.get_paginated_response(
            [
                {
                    "id": row.pk,
                    "member": row.member_id,
                    "name": readiness.member_name(row.member),
                    "departments": [d.name for d in row.member.departments.all()],
                    "type": row.type_id,
                    "type_name": row.type.name,
                    "date_acquired": row.date_acquired,
                    "submitted_at": row.submitted_at,
                    "is_pdf": row.file.name.lower().endswith(".pdf"),
                }
                for row in rows
            ]
        )

    @action(detail=True, methods=["get"])
    def file(self, request, pk=None):
        row = self.get_object()
        return private_file_response(row.file, filename=f"Nachweis-{row.pk}.{row.file.name.rsplit('.', 1)[-1]}")

    @action(detail=True, methods=["post"])
    def decide(self, request, pk=None):
        row = self.get_object()
        data = DecisionInput(data=request.data)
        data.is_valid(raise_exception=True)
        values = data.validated_data
        row = submissions.decide(
            request.user, row.pk, accept=values["accept"], acquired=values.get("date_acquired"), reason=values["reason"]
        )
        return Response({"id": row.pk, "status": row.status, "qualification": row.qualification_id})


class OwnMember(BasePermission):
    """A confirmed link to an own member record; in the portal also the release of qualifications (PORTAL-02)."""

    message = "Dein Konto ist mit keinem Mitgliedsdatensatz verknüpft."

    def has_permission(self, request, view):
        from portal.policy import PolicySet

        member = portal_self(request.user) if request.user.is_authenticated else None
        if member is None:
            return False
        if not request.user.is_portal_account:
            return True
        departments = member.departments.values_list("pk", flat=True)
        return PolicySet.load().visible("qualifications", "members", departments)


class HandInInput(serializers.Serializer):
    type = serializers.PrimaryKeyRelatedField(queryset=QualificationType.objects.all())
    date_acquired = serializers.DateField()
    file = serializers.FileField()


class OwnEvidenceView(APIView):
    """GET, POST /my/evidence/ — own evidence; a photo handed in waits for somebody else's check."""

    permission_classes = [StaffAccountRequired, IsAuthenticated, OwnMember]

    def get(self, request):
        data = own.payload(portal_self(request.user))
        kinds = QualificationType.objects.order_by("name")
        return Response({**data, "types": [{"id": t.pk, "name": t.name} for t in kinds]})

    def post(self, request):
        data = HandInInput(data=request.data)
        data.is_valid(raise_exception=True)
        values = data.validated_data
        member = portal_self(request.user)
        submissions.submit(
            request.user, member, kind=values["type"], acquired=values["date_acquired"], upload=values["file"]
        )
        return Response(own.payload(member), status=201)


class PortalEvidenceView(OwnEvidenceView):
    """The same for portal accounts of members at /portal/evidence/."""

    portal_access = True
    permission_classes = [PortalAccountRequired, OwnMember]
