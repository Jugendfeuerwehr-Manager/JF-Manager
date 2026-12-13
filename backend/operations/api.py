"""Einsätze und Einweisungen.

Rechte je Abteilung (``scoped_permission``): ``operations.view/add/change/delete_operation``,
``operations.finalize_operation`` (abschließen, Atemschutz bestätigen, nach dem Abschluss ändern),
``operations.view/add/change/delete_briefing``. Selbst einbuchen bzw. Einweisung bestätigen darf jedes Mitglied mit
bestätigter Kontoverknüpfung – nur für sich selbst.
"""

from datetime import timedelta

from django.db import transaction
from django.utils import timezone
from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import SAFE_METHODS, IsAuthenticated
from rest_framework.response import Response

from departments.models import Department
from departments.role_assignments import scoped_permission
from equipment.models import Asset
from members.models import Member
from operations import services
from operations.models import (
    Briefing,
    BriefingMaterial,
    BriefingParticipant,
    DiaryEntry,
    Operation,
    OperationChange,
    OperationEquipment,
    OperationPerson,
    OperationVehicle,
)
from portal.people import portal_self


def _allowed_departments(user, perm):
    return [
        d.pk
        for d in Department.objects.filter(is_active=True)
        if user.is_superuser or scoped_permission(user, perm, d.pk)
    ]


def _asset_ref(asset):
    if asset is None:
        return None
    return {"id": asset.pk, "name": asset.name, "number": asset.number, "plate": asset.plate}


class PersonSerializer(serializers.ModelSerializer):
    member_name = serializers.SerializerMethodField()
    vehicle_ref = serializers.SerializerMethodField()
    apparatus_ref = serializers.SerializerMethodField()
    mask_ref = serializers.SerializerMethodField()

    class Meta:
        model = OperationPerson
        fields = [
            "id",
            "member",
            "member_name",
            "vehicle",
            "vehicle_ref",
            "task",
            "started_at",
            "ended_at",
            "self_checked_in",
            "respiratory",
            "breathing_apparatus",
            "apparatus_ref",
            "mask",
            "mask_ref",
            "respiratory_minutes",
            "pressure_start",
            "pressure_end",
            "confirmed_at",
            "notes",
        ]
        read_only_fields = ["self_checked_in", "confirmed_at"]

    def get_member_name(self, obj):
        return f"{obj.member.name} {obj.member.lastname}".strip()

    def get_vehicle_ref(self, obj):
        return _asset_ref(obj.vehicle)

    def get_apparatus_ref(self, obj):
        return _asset_ref(obj.breathing_apparatus)

    def get_mask_ref(self, obj):
        return _asset_ref(obj.mask)


class VehicleSerializer(serializers.ModelSerializer):
    vehicle_ref = serializers.SerializerMethodField()

    class Meta:
        model = OperationVehicle
        fields = [
            "id",
            "vehicle",
            "vehicle_ref",
            "departed_at",
            "arrived_at",
            "left_at",
            "returned_at",
            "kilometres",
            "notes",
        ]

    def get_vehicle_ref(self, obj):
        return _asset_ref(obj.vehicle)

    def validate_vehicle(self, value):
        if not value.is_vehicle:
            raise ValidationError("Bitte ein Fahrzeug wählen.")
        return value


class EquipmentSerializer(serializers.ModelSerializer):
    asset_ref = serializers.SerializerMethodField()

    class Meta:
        model = OperationEquipment
        fields = ["id", "asset", "asset_ref", "quantity", "check_requested", "notes"]

    def get_asset_ref(self, obj):
        return _asset_ref(obj.asset)


class DiarySerializer(serializers.ModelSerializer):
    class Meta:
        model = DiaryEntry
        fields = ["id", "at", "sender", "recipient", "message"]


OPERATION_FIELDS = [
    "id",
    "department",
    "number",
    "category",
    "kind",
    "keyword",
    "alarmed_by",
    "leader",
    "emergency_call_at",
    "alarm_at",
    "ended_at",
    "place_object",
    "street",
    "postal_code",
    "city",
    "district",
    "place_note",
    "latitude",
    "longitude",
    "situation",
    "cause",
    "course",
    "weather",
    "report",
    "rescued_people",
    "injured_people",
    "dead_people",
    "rescued_animals",
    "notes",
    "status",
    "finalized_at",
    "self_check_in",
]


class OperationListSerializer(serializers.ModelSerializer):
    people_count = serializers.IntegerField(source="people.count", read_only=True)

    class Meta:
        model = Operation
        fields = [
            "id",
            "department",
            "number",
            "keyword",
            "kind",
            "alarm_at",
            "city",
            "street",
            "status",
            "people_count",
        ]


class OperationSerializer(serializers.ModelSerializer):
    vehicles = VehicleSerializer(many=True, read_only=True)
    people = PersonSerializer(many=True, read_only=True)
    equipment = EquipmentSerializer(many=True, read_only=True)
    diary = DiarySerializer(many=True, read_only=True)
    changes = serializers.SerializerMethodField()
    may = serializers.SerializerMethodField()

    class Meta:
        model = Operation
        fields = [*OPERATION_FIELDS, "vehicles", "people", "equipment", "diary", "changes", "may"]
        read_only_fields = ["status", "finalized_at"]
        extra_kwargs = {"alarm_at": {"required": False}}

    def get_changes(self, obj):
        return [{"at": c.at, "reason": c.reason, "fields": c.fields} for c in obj.changes.all()[:20]]

    def get_may(self, obj):
        user = self.context["request"].user
        return {
            "change": user.is_superuser or scoped_permission(user, "operations.change_operation", obj.department_id),
            "finalize": user.is_superuser
            or scoped_permission(user, "operations.finalize_operation", obj.department_id),
        }


class OperationViewSet(viewsets.ModelViewSet):
    """``/operations/``: Einsätze; Unterobjekte über ``people``/``vehicles``/``equipment``/``diary``."""

    permission_classes = [IsAuthenticated]
    pagination_class = None
    lookup_value_regex = r"\d+"

    def get_serializer_class(self):
        return OperationListSerializer if self.action == "list" else OperationSerializer

    def get_queryset(self):
        qs = Operation.objects.filter(
            department_id__in=_allowed_departments(self.request.user, "operations.view_operation")
        )
        if self.action == "list":
            year = self.request.query_params.get("year")
            if year and year.isdigit():
                qs = qs.filter(alarm_at__year=int(year))
            return qs.prefetch_related("people")
        return qs.prefetch_related(
            "vehicles__vehicle",
            "people__member",
            "people__vehicle",
            "people__breathing_apparatus",
            "people__mask",
            "equipment__asset",
            "diary",
            "changes",
        )

    def _require(self, operation_or_department, perm):
        department_id = getattr(operation_or_department, "department_id", operation_or_department)
        user = self.request.user
        if not (user.is_superuser or scoped_permission(user, perm, department_id)):
            raise PermissionDenied("Keine Berechtigung für diesen Einsatz.")

    def _editable(self, operation, reason=""):
        """Laufender Einsatz: Recht „ändern“. Abgeschlossen: Recht „abschließen“ und eine Begründung."""
        if not operation.is_locked:
            self._require(operation, "operations.change_operation")
            return
        self._require(operation, "operations.finalize_operation")
        if not reason.strip():
            raise ValidationError(
                {"reason": "Der Einsatz ist abgeschlossen. Bitte eine Begründung für die Änderung angeben."}
            )

    def _log_change(self, operation, reason, fields):
        if operation.is_locked:
            OperationChange.objects.create(
                operation=operation, by=self.request.user, reason=reason.strip()[:200], fields=fields
            )

    def perform_create(self, serializer):
        department = serializer.validated_data.get("department")
        if department is None:
            raise ValidationError({"department": "Bitte eine Abteilung wählen."})
        self._require(department.pk, "operations.add_operation")
        serializer.save(
            created_by=self.request.user, alarm_at=serializer.validated_data.get("alarm_at") or timezone.now()
        )

    def update(self, request, *args, **kwargs):
        operation = self.get_object()
        reason = str(request.data.get("reason") or "")
        self._editable(operation, reason)
        data = {k: v for k, v in request.data.items() if k != "reason"}
        serializer = OperationSerializer(operation, data=data, partial=True, context=self.get_serializer_context())
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            serializer.save()
            self._log_change(operation, reason, sorted(data))
        return Response(OperationSerializer(self.get_object(), context=self.get_serializer_context()).data)

    def perform_destroy(self, instance):
        self._require(instance, "operations.delete_operation")
        if instance.is_locked:
            raise ValidationError("Abgeschlossene Einsätze werden nicht gelöscht.")
        instance.delete()

    def _detail(self, operation):
        return Response(
            OperationSerializer(self.get_queryset().get(pk=operation.pk), context=self.get_serializer_context()).data
        )

    def _line(self, request, pk, line_id, model, serializer_class, name):
        operation = self.get_object()
        self._editable(operation, str(request.data.get("reason") or ""))
        data = {k: v for k, v in request.data.items() if k != "reason"}
        with transaction.atomic():
            if request.method == "DELETE":
                model.objects.filter(operation=operation, pk=line_id).delete()
            else:
                instance = model.objects.filter(operation=operation, pk=line_id).first() if line_id else None
                serializer = serializer_class(instance, data=data, partial=instance is not None)
                serializer.is_valid(raise_exception=True)
                serializer.save(operation=operation)
            self._log_change(operation, str(request.data.get("reason") or ""), [name])
        return self._detail(operation)

    @action(detail=True, methods=["post"], url_path="people")
    def add_person(self, request, pk=None):
        return self._line(request, pk, None, OperationPerson, PersonSerializer, "Einsatzkräfte")

    @action(detail=True, methods=["patch", "delete"], url_path=r"people/(?P<line_id>\d+)")
    def person(self, request, pk=None, line_id=None):
        return self._line(request, pk, int(line_id), OperationPerson, PersonSerializer, "Einsatzkräfte")

    @action(detail=True, methods=["post"], url_path="vehicles")
    def add_vehicle(self, request, pk=None):
        return self._line(request, pk, None, OperationVehicle, VehicleSerializer, "Fahrzeuge")

    @action(detail=True, methods=["patch", "delete"], url_path=r"vehicles/(?P<line_id>\d+)")
    def vehicle(self, request, pk=None, line_id=None):
        return self._line(request, pk, int(line_id), OperationVehicle, VehicleSerializer, "Fahrzeuge")

    @action(detail=True, methods=["post"], url_path="equipment")
    def add_equipment(self, request, pk=None):
        return self._line(request, pk, None, OperationEquipment, EquipmentSerializer, "Geräte")

    @action(detail=True, methods=["patch", "delete"], url_path=r"equipment/(?P<line_id>\d+)")
    def equipment_line(self, request, pk=None, line_id=None):
        return self._line(request, pk, int(line_id), OperationEquipment, EquipmentSerializer, "Geräte")

    @action(detail=True, methods=["post"])
    def diary(self, request, pk=None):
        operation = self.get_object()
        self._editable(operation, str(request.data.get("reason") or ""))
        serializer = DiarySerializer(data={**request.data, "at": request.data.get("at") or timezone.now()})
        serializer.is_valid(raise_exception=True)
        serializer.save(operation=operation, created_by=request.user)
        return self._detail(operation)

    @action(detail=True, methods=["post"])
    def confirm(self, request, pk=None):
        """Atemschutz bestätigen (einzeln mit ``people: [ids]`` oder alle)."""
        operation = self.get_object()
        self._require(operation, "operations.finalize_operation")
        ids = request.data.get("people")
        services.confirm_respiratory(operation, request.user, [int(i) for i in ids] if isinstance(ids, list) else None)
        return self._detail(operation)

    @action(detail=True, methods=["post"])
    def finalize(self, request, pk=None):
        operation = self.get_object()
        self._require(operation, "operations.finalize_operation")
        if operation.is_locked:
            raise ValidationError("Der Einsatz ist schon abgeschlossen.")
        open_respiratory = operation.people.filter(respiratory=True, confirmed_at__isnull=True).count()
        if open_respiratory and not request.data.get("confirm_all"):
            raise ValidationError({"confirm_all": f"{open_respiratory} Atemschutz-Einträge sind noch nicht bestätigt."})
        checks = services.finalize(operation, request.user, confirm_all=bool(request.data.get("confirm_all")))
        response = self._detail(operation)
        response.data["checks_requested"] = checks
        return response

    # --- Selbst einbuchen ----------------------------------------------------------------------

    def _own_member(self):
        member = portal_self(self.request.user)
        if member is None:
            raise PermissionDenied("Dein Konto ist mit keinem Mitglied verknüpft.")
        return member

    @action(detail=False, methods=["get"], url_path="open-for-me", permission_classes=[IsAuthenticated])
    def open_for_me(self, request):
        """Laufende Einsätze der eigenen Abteilungen (letzte 24 Stunden), in die man sich einbuchen kann."""
        member = portal_self(request.user)
        if member is None:
            return Response([])
        operations = Operation.objects.filter(
            department__in=member.departments.all(),
            status=Operation.Status.OPEN,
            self_check_in=True,
            alarm_at__gte=timezone.now() - timedelta(hours=24),
        ).prefetch_related("people")
        return Response(
            [
                {
                    "id": o.id,
                    "keyword": o.keyword or o.kind,
                    "alarm_at": o.alarm_at,
                    "place": ", ".join(p for p in (o.street, o.city) if p),
                    "checked_in": any(p.member_id == member.pk for p in o.people.all()),
                }
                for o in operations
            ]
        )

    @action(detail=True, methods=["post"], url_path="check-in", permission_classes=[IsAuthenticated])
    def check_in(self, request, pk=None):
        """Selbst einbuchen, optional mit Fahrzeug und Atemschutzgerät/Maske (z. B. per QR-Code gescannt)."""
        member = self._own_member()
        operation = Operation.objects.filter(pk=pk).first()
        if operation is None or not member.departments.filter(pk=operation.department_id).exists():
            raise PermissionDenied("Kein Einsatz deiner Abteilung.")
        if operation.is_locked or not operation.self_check_in:
            raise ValidationError("In diesen Einsatz kann man sich nicht mehr selbst einbuchen.")

        def asset(key, vehicle=False):
            value = request.data.get(key)
            if not value:
                return None
            found = Asset.objects.filter(pk=value).first()
            if found is None or (vehicle and not found.is_vehicle):
                raise ValidationError({key: "Unbekanntes Gerät."})
            return found

        person, _ = OperationPerson.objects.get_or_create(
            operation=operation, member=member, defaults={"started_at": timezone.now(), "self_checked_in": True}
        )
        if person.confirmed_at:
            raise ValidationError("Dein Eintrag ist schon bestätigt.")
        person.vehicle = asset("vehicle", vehicle=True) or person.vehicle
        if request.data.get("respiratory") is not None:
            person.respiratory = bool(request.data.get("respiratory"))
        person.breathing_apparatus = asset("breathing_apparatus") or person.breathing_apparatus
        person.mask = asset("mask") or person.mask
        for key in ("respiratory_minutes", "pressure_start", "pressure_end"):
            if request.data.get(key) not in (None, ""):
                setattr(person, key, int(request.data[key]))
        person.save()
        return Response(PersonSerializer(person).data, status=201)


# --- Einweisungen -------------------------------------------------------------------------------


class ParticipantSerializer(serializers.ModelSerializer):
    member_name = serializers.SerializerMethodField()

    class Meta:
        model = BriefingParticipant
        fields = ["id", "member", "member_name", "attended", "answer", "answer_text", "answered_at"]
        read_only_fields = ["answered_at"]

    def get_member_name(self, obj):
        return f"{obj.member.name} {obj.member.lastname}".strip()


class BriefingSerializer(serializers.ModelSerializer):
    participants = ParticipantSerializer(many=True, read_only=True)
    materials = serializers.SerializerMethodField()
    member_ids = serializers.ListField(child=serializers.IntegerField(), write_only=True, required=False)
    asset_ids = serializers.ListField(child=serializers.IntegerField(), write_only=True, required=False)

    class Meta:
        model = Briefing
        fields = [
            "id",
            "department",
            "number",
            "title",
            "kind",
            "topic",
            "starts_at",
            "ends_at",
            "repeat_on",
            "leader",
            "place",
            "report",
            "participants",
            "materials",
            "member_ids",
            "asset_ids",
        ]

    def get_materials(self, obj):
        return [_asset_ref(m.asset) for m in obj.materials.select_related("asset")]

    def _links(self, briefing, member_ids, asset_ids):
        if member_ids is not None:
            members = Member.objects.filter(pk__in=member_ids, departments=briefing.department_id)
            briefing.participants.exclude(member__in=members).delete()
            for member in members:
                BriefingParticipant.objects.get_or_create(briefing=briefing, member=member)
        if asset_ids is not None:
            briefing.materials.exclude(asset_id__in=asset_ids).delete()
            for asset in Asset.objects.filter(pk__in=asset_ids):
                BriefingMaterial.objects.get_or_create(briefing=briefing, asset=asset)

    def create(self, validated_data):
        member_ids, asset_ids = validated_data.pop("member_ids", None), validated_data.pop("asset_ids", None)
        briefing = super().create(validated_data)
        self._links(briefing, member_ids, asset_ids)
        return briefing

    def update(self, instance, validated_data):
        member_ids, asset_ids = validated_data.pop("member_ids", None), validated_data.pop("asset_ids", None)
        briefing = super().update(instance, validated_data)
        self._links(briefing, member_ids, asset_ids)
        return briefing


class BriefingViewSet(viewsets.ModelViewSet):
    """``/operations/briefings/``: Einweisungen; ``due/`` = Wiederholung in den nächsten 60 Tagen oder überfällig."""

    permission_classes = [IsAuthenticated]
    serializer_class = BriefingSerializer
    pagination_class = None

    def get_queryset(self):
        return Briefing.objects.filter(
            department_id__in=_allowed_departments(self.request.user, "operations.view_briefing")
        ).prefetch_related("participants__member")

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        if request.method in SAFE_METHODS or getattr(self, "action", "") == "answer":
            return
        perm = {"POST": "add", "DELETE": "delete"}.get(request.method, "change")
        self._perm = f"operations.{perm}_briefing"

    def _check(self, department_id):
        user = self.request.user
        if not (user.is_superuser or scoped_permission(user, self._perm, department_id)):
            raise PermissionDenied("Keine Berechtigung für Einweisungen dieser Abteilung.")

    def perform_create(self, serializer):
        self._check(serializer.validated_data["department"].pk)
        serializer.save(created_by=self.request.user)

    def perform_update(self, serializer):
        self._check(serializer.instance.department_id)
        serializer.save()

    def perform_destroy(self, instance):
        self._check(instance.department_id)
        instance.delete()

    @action(detail=False, methods=["get"])
    def due(self, request):
        limit = timezone.localdate() + timedelta(days=60)
        rows = self.get_queryset().filter(repeat_on__isnull=False, repeat_on__lte=limit).order_by("repeat_on")
        # nur die jeweils letzte Einweisung zu einem Titel zählt
        latest = {}
        for briefing in self.get_queryset().order_by("starts_at"):
            latest[(briefing.department_id, briefing.title.casefold())] = briefing.pk
        return Response(
            [
                {"id": b.pk, "title": b.title, "repeat_on": b.repeat_on, "overdue": b.repeat_on < timezone.localdate()}
                for b in rows
                if latest.get((b.department_id, b.title.casefold())) == b.pk
            ]
        )

    @action(detail=True, methods=["post"], permission_classes=[IsAuthenticated])
    def answer(self, request, pk=None):
        """Eigene Rückmeldung zur Einweisung: verstanden (``yes``) oder Rückfrage (``no`` + Text)."""
        member = portal_self(request.user)
        participant = BriefingParticipant.objects.filter(briefing_id=pk, member=member).first() if member else None
        if participant is None:
            raise PermissionDenied("Du bist bei dieser Einweisung nicht eingetragen.")
        answer = request.data.get("answer")
        if answer not in ("yes", "no"):
            raise ValidationError({"answer": "yes oder no."})
        participant.answer = answer
        participant.answer_text = str(request.data.get("text") or "")[:255]
        participant.answered_at = timezone.now()
        participant.save()
        return Response(ParticipantSerializer(participant).data)
