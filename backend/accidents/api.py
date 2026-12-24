"""Accident reports: anyone with the right may report, reading needs its own right and is logged."""

from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from . import access, services
from .models import AccidentReport

TEXT = 4000
HEALTH_FIELDS = ["description", "injury", "first_aid", "treatment", "witnesses"]


class AccidentRowSerializer(serializers.ModelSerializer):
    """List: who, when and where, but nothing about the injury."""

    department_name = serializers.CharField(source="department.name")
    source = serializers.SerializerMethodField()

    class Meta:
        model = AccidentReport
        fields = ["id", "department", "department_name", "person_name", "happened_at", "place", "status", "source"]

    def get_source(self, obj):
        if obj.operation_id:
            return f"Einsatz {obj.operation.keyword or obj.operation.kind}".strip()
        return obj.session.title if obj.session_id else ""


class AccidentSerializer(AccidentRowSerializer):
    created_by_name = serializers.SerializerMethodField()
    may_change = serializers.SerializerMethodField()

    class Meta(AccidentRowSerializer.Meta):
        fields = [
            *AccidentRowSerializer.Meta.fields,
            *HEALTH_FIELDS,
            "reported_on",
            "created_by_name",
            "created_at",
            "may_change",
        ]

    def get_created_by_name(self, obj):
        return (obj.created_by.get_full_name() or obj.created_by.username) if obj.created_by else ""

    def get_may_change(self, obj):
        return access.may(self.context["request"].user, access.CHANGE, obj.department_id)


class _TextInput(serializers.ModelSerializer):
    description = serializers.CharField(max_length=TEXT)
    injury = serializers.CharField(max_length=TEXT)
    first_aid = serializers.CharField(max_length=TEXT, required=False, allow_blank=True)
    witnesses = serializers.CharField(max_length=TEXT, required=False, allow_blank=True)
    treatment = serializers.ChoiceField(choices=AccidentReport.Treatment.choices, required=False)

    def validate_happened_at(self, value):
        if value > timezone.now():
            raise serializers.ValidationError("Der Unfall kann nicht in der Zukunft liegen.")
        return value


class AccidentInput(_TextInput):
    """Operation, session and person are looked up among what the account may use, never by id alone."""

    member = serializers.IntegerField()
    operation = serializers.IntegerField(required=False, allow_null=True)
    session = serializers.IntegerField(required=False, allow_null=True)

    class Meta:
        model = AccidentReport
        fields = ["department", "member", "operation", "session", "happened_at", "place", *HEALTH_FIELDS]
        extra_kwargs = {"department": {"required": False}}

    def validate(self, attrs):
        user = self.context["request"].user
        source = None
        for field, usable in (("operation", access.usable_operations), ("session", access.usable_sessions)):
            pk = attrs.get(field)
            attrs[field] = usable(user).filter(pk=pk).first() if pk else None
            if pk and attrs[field] is None:
                raise serializers.ValidationError({field: "Nicht gefunden."})
            source = source or attrs[field]
        if source is not None:
            attrs["department"] = source.department
        if attrs.get("department") is None:
            raise serializers.ValidationError({"department": "Bitte eine Abteilung wählen."})
        if not access.may(user, access.ADD, attrs["department"].pk):
            raise PermissionDenied("Du darfst in dieser Abteilung keine Unfälle melden.")
        member = access.people(attrs["department"].pk, attrs["operation"]).filter(pk=attrs["member"]).first()
        if member is None:
            raise serializers.ValidationError({"member": "Diese Person kann hier nicht eingetragen werden."})
        return {**attrs, "member": member}


class AccidentChange(_TextInput):
    class Meta:
        model = AccidentReport
        fields = ["happened_at", "place", *HEALTH_FIELDS, "status", "reported_on"]


class AccidentViewSet(viewsets.GenericViewSet):
    """GET list/detail (view right), POST (add right), PATCH (change right), GET options/ for the form."""

    permission_classes = [IsAuthenticated, access.AccidentAccess]
    serializer_class = AccidentRowSerializer
    queryset = AccidentReport.objects.none()

    def get_queryset(self):
        departments = [d.pk for d in access.departments_for(self.request.user, access.VIEW)]
        rows = AccidentReport.objects.all() if self.request.user.is_superuser else AccidentReport.objects.none()
        rows = rows | AccidentReport.objects.filter(department__in=departments)
        return rows.select_related("department", "operation", "session", "created_by")

    def _require_view(self):
        if not self.request.user.is_superuser and not access.departments_for(self.request.user, access.VIEW):
            raise PermissionDenied("Unfallmeldungen darf nur lesen, wer das eigene Recht dafür hat.")

    def list(self, request):
        self._require_view()
        rows = self.get_queryset()
        department = request.query_params.get("department")
        if department:
            if not department.isdigit():
                raise NotFound("Abteilung nicht gefunden.")
            rows = rows.filter(department_id=int(department))
        if request.query_params.get("open") == "1":
            rows = rows.exclude(status=AccidentReport.Status.CLOSED)
        page = self.paginate_queryset(rows)
        return self.get_paginated_response(AccidentRowSerializer(page, many=True).data)

    def retrieve(self, request, pk=None):
        self._require_view()
        report = get_object_or_404(self.get_queryset(), pk=pk)
        services.audit(request.user, report, "accident_view")
        return Response(AccidentSerializer(report, context={"request": request}).data)

    def create(self, request):
        data = AccidentInput(data=request.data, context={"request": request})
        data.is_valid(raise_exception=True)
        report = services.submit(request.user, data.validated_data)
        # Only the id: whoever reports has no right to read health data because of that.
        return Response(
            {"id": report.pk, "may_view": access.may(request.user, access.VIEW, report.department_id)}, status=201
        )

    def partial_update(self, request, pk=None):
        self._require_view()
        report = get_object_or_404(self.get_queryset(), pk=pk)
        if not access.may(request.user, access.CHANGE, report.department_id):
            raise PermissionDenied("Keine Berechtigung, diese Meldung zu ändern.")
        data = AccidentChange(report, data=request.data, partial=True)
        data.is_valid(raise_exception=True)
        report = services.change(request.user, report, data.validated_data)
        return Response(AccidentSerializer(report, context={"request": request}).data)

    @action(detail=False, methods=["get"])
    def options(self, request):
        """What the form offers: departments to report in, and people (id and name only) for the chosen one."""
        source, found = None, {"operation": None, "session": None}
        for field, usable in (("operation", access.usable_operations), ("session", access.usable_sessions)):
            pk = request.query_params.get(field, "")
            if pk:
                if not pk.isdigit():
                    raise NotFound("Nicht gefunden.")
                source = found[field] = get_object_or_404(usable(request.user), pk=pk)
        departments = access.departments_for(request.user, access.ADD)
        if source is not None:
            departments = [d for d in departments if d.pk == source.department_id]
        if not departments:
            raise PermissionDenied("Du darfst hier keine Unfälle melden.")
        wanted = request.query_params.get("department", "")
        chosen = next((d for d in departments if str(d.pk) == wanted), None)
        if wanted and chosen is None:
            raise NotFound("Abteilung nicht gefunden.")
        chosen = chosen or departments[0]
        return Response(
            {
                "departments": [{"id": d.pk, "name": d.name} for d in departments],
                "department": chosen.pk,
                "source": self._source(**found),
                "people": [
                    {"id": m.pk, "name": f"{m.name} {m.lastname}".strip()}
                    for m in access.people(chosen.pk, found["operation"])
                ],
            }
        )

    @staticmethod
    def _source(operation, session):
        if operation is not None:
            place = ", ".join(filter(None, [operation.street, operation.city]))
            return {"title": str(operation), "place": place, "at": operation.alarm_at}
        if session is not None:
            return {"title": session.title, "place": session.location, "at": None}
        return None
