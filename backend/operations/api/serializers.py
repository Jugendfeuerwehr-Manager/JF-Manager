from rest_framework import serializers
from rest_framework.exceptions import ValidationError

from equipment.models import Asset
from members.models import Member
from operations import crew, report_schema, reports
from operations.access import (
    CHANGE,
    FINALIZE,
    crew_candidates,
    is_respiratory,
    may,
    may_write_vehicle_report,
    usable_assets,
)
from operations.models import (
    DiaryEntry,
    Operation,
    OperationEquipment,
    OperationPerson,
    OperationUnit,
    OperationVehicle,
    ReportTemplate,
    ReportTextBlock,
    SeatPlan,
)
from operations.seats import clean_seats


def asset_ref(asset):
    if asset is None:
        return None
    return {"id": asset.pk, "name": asset.name, "number": asset.number, "plate": asset.plate}


def member_name(member):
    return f"{member.name} {member.lastname}".strip()


class LineSerializer(serializers.ModelSerializer):
    """Unterobjekt eines Einsatzes. ``operation`` und ``user`` im Kontext begrenzen, was sich auswählen lässt:
    Alles andere beantwortet DRF wie eine unbekannte ID, ohne den Namen zu verraten."""

    member_fields: tuple[str, ...] = ()
    asset_fields: tuple[str, ...] = ()

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        operation, user = self.context.get("operation"), self.context.get("user")
        for name in self.member_fields:
            self.fields[name].queryset = (
                crew_candidates(operation, all_departments=True) if operation else Member.objects.none()
            )
        for name in self.asset_fields:
            self.fields[name].queryset = usable_assets(user, operation) if operation else Asset.objects.none()


class PersonSerializer(LineSerializer):
    member_fields = ("member",)
    asset_fields = ("vehicle", "breathing_apparatus", "mask")
    member_name = serializers.SerializerMethodField()
    seat_label = serializers.SerializerMethodField()
    vehicle_ref = serializers.SerializerMethodField()
    apparatus_ref = serializers.SerializerMethodField()
    mask_ref = serializers.SerializerMethodField()
    additional = serializers.BooleanField(write_only=True, required=False, default=False)

    class Meta:
        model = OperationPerson
        fields = [
            "id",
            "member",
            "member_name",
            "place",
            "vehicle",
            "vehicle_ref",
            "seat",
            "seat_label",
            "task",
            "started_at",
            "ended_at",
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
            "additional",
        ]
        read_only_fields = ["confirmed_at"]
        extra_kwargs = {"member": {"required": True, "allow_null": False}}

    def get_member_name(self, obj):
        return crew.person_name(obj)

    def get_seat_label(self, obj):
        return crew.seat_label(obj)

    def get_vehicle_ref(self, obj):
        return asset_ref(obj.vehicle)

    def get_apparatus_ref(self, obj):
        return asset_ref(obj.breathing_apparatus)

    def get_mask_ref(self, obj):
        return asset_ref(obj.mask)

    def validate_vehicle(self, value):
        operation = self.context["operation"]
        if value is not None and not operation.vehicles.filter(vehicle=value).exists():
            raise ValidationError("Dieses Fahrzeug ist nicht im Einsatz.")
        return value

    def validate(self, attrs):
        additional = attrs.pop("additional", False)
        if self.instance is None:
            crew.ensure_new_section(self.context["operation"], attrs["member"], additional=additional)
            if attrs.get("vehicle") is None and "place" not in attrs:
                attrs["place"] = OperationPerson.Place.SCENE
        elif self.instance.confirmed_at:
            raise ValidationError("Der Atemschutzeintrag ist bestätigt und lässt sich nicht mehr ändern.")
        elif "member" in attrs and attrs["member"] != self.instance.member:
            raise ValidationError({"member": "Die Person eines Eintrags lässt sich nicht tauschen."})
        for key in ("breathing_apparatus", "mask"):
            if attrs.get(key) is not None and not is_respiratory(attrs[key]):
                raise ValidationError({key: "Bitte ein Atemschutzgerät wählen."})
        return attrs


class VehicleSerializer(LineSerializer):
    asset_fields = ("vehicle",)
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
        return asset_ref(obj.vehicle)

    def validate_vehicle(self, value):
        if not value.is_vehicle:
            raise ValidationError("Bitte ein Fahrzeug wählen.")
        return value


class EquipmentSerializer(LineSerializer):
    asset_fields = ("asset",)
    asset_ref = serializers.SerializerMethodField()

    class Meta:
        model = OperationEquipment
        fields = ["id", "asset", "asset_ref", "quantity", "check_requested", "notes"]

    def get_asset_ref(self, obj):
        return asset_ref(obj.asset)


class UnitSerializer(LineSerializer):
    class Meta:
        model = OperationUnit
        fields = ["id", "name", "leaders", "crew", "respiratory", "notes"]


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
    "leader_member",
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
]


class OperationListSerializer(serializers.ModelSerializer):
    people_count = serializers.SerializerMethodField()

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

    def get_people_count(self, obj):
        return crew.people_count(obj)


class OperationSerializer(serializers.ModelSerializer):
    vehicles = serializers.SerializerMethodField()
    people = PersonSerializer(many=True, read_only=True)
    equipment = EquipmentSerializer(many=True, read_only=True)
    units = UnitSerializer(many=True, read_only=True)
    diary = DiarySerializer(many=True, read_only=True)
    people_count = serializers.SerializerMethodField()
    leader_name = serializers.SerializerMethodField()
    changes = serializers.SerializerMethodField()
    may = serializers.SerializerMethodField()

    class Meta:
        model = Operation
        fields = [
            *OPERATION_FIELDS,
            "leader_name",
            "people_count",
            "vehicles",
            "people",
            "equipment",
            "units",
            "diary",
            "changes",
            "may",
        ]
        read_only_fields = ["status", "finalized_at"]
        extra_kwargs = {"alarm_at": {"required": False}}

    def validate_leader_member(self, value):
        if value is None:
            return value
        operation = self.instance
        if operation is None or not crew_candidates(operation, all_departments=True).filter(pk=value.pk).exists():
            raise ValidationError(f'Ungültiger pk "{value.pk}" - Objekt existiert nicht.', code="does_not_exist")
        return value

    def validate_department(self, value):
        if self.instance is not None and value != self.instance.department:
            raise ValidationError("Ein Einsatz lässt sich keiner anderen Abteilung zuordnen.")
        return value

    def validate(self, attrs):
        leader = attrs.get("leader_member")
        if leader is not None:
            attrs["leader"] = member_name(leader)[:30]
        elif "leader" in attrs and "leader_member" not in attrs:
            attrs["leader_member"] = None  # von Hand eingetippt, z. B. Einsatzleitung einer anderen Wehr
        return attrs

    def get_people_count(self, obj):
        return crew.people_count(obj)

    def get_leader_name(self, obj):
        return member_name(obj.leader_member) if obj.leader_member_id else obj.leader

    def get_vehicles(self, obj):
        vehicle_reports = {report.vehicle_id: report for report in obj.reports.all() if report.vehicle_id}
        rows = []
        for line in obj.vehicles.all():
            report = vehicle_reports.get(line.pk)
            people = [person for person in obj.people.all() if person.vehicle_id == line.vehicle_id]
            rows.append(
                {
                    **VehicleSerializer(line).data,
                    "people_count": len({crew.person_key(person) for person in people}),
                    "respiratory_count": sum(1 for person in people if person.respiratory),
                    "report_status": report.status if report else "none",
                    "report_submitted_at": report.submitted_at if report else None,
                    "may_remind": report is None or reports.may_remind(report),
                }
            )
        return rows

    def get_changes(self, obj):
        return [{"at": c.at, "reason": c.reason, "fields": c.fields} for c in obj.changes.all()[:20]]

    def get_may(self, obj):
        user = self.context["request"].user
        return {
            "change": may(user, CHANGE, obj.department_id),
            "finalize": may(user, FINALIZE, obj.department_id),
            "vehicle_report": may_write_vehicle_report(user, obj),
        }


# --- Sitzpläne -------------------------------------------------------------------------------------------


class SeatPlanSerializer(serializers.ModelSerializer):
    vehicle_count = serializers.IntegerField(source="assignments.count", read_only=True)

    class Meta:
        model = SeatPlan
        fields = ["id", "department", "name", "seats", "vehicle_count", "updated_at"]

    def validate_seats(self, value):
        return clean_seats(value)

    def validate_department(self, value):
        if self.instance is not None and value != self.instance.department:
            raise ValidationError("Ein Sitzplan lässt sich keiner anderen Abteilung zuordnen.")
        return value


class SeatPlanAssignSerializer(serializers.Serializer):
    vehicle = serializers.IntegerField()
    plan = serializers.IntegerField(allow_null=True)


# --- Berichte --------------------------------------------------------------------------------------------


class SeatSerializer(serializers.Serializer):
    seat = serializers.CharField(max_length=20)
    member = serializers.IntegerField()
    switched = serializers.BooleanField(required=False, default=False)


class TimesSerializer(serializers.Serializer):
    departed_at = serializers.DateTimeField(required=False, allow_null=True)
    arrived_at = serializers.DateTimeField(required=False, allow_null=True)
    left_at = serializers.DateTimeField(required=False, allow_null=True)
    returned_at = serializers.DateTimeField(required=False, allow_null=True)
    kilometres = serializers.DecimalField(max_digits=7, decimal_places=1, min_value=0, required=False, allow_null=True)


class RespiratorySerializer(serializers.Serializer):
    member = serializers.IntegerField()
    breathing_apparatus = serializers.IntegerField(required=False, allow_null=True)
    mask = serializers.IntegerField(required=False, allow_null=True)
    pressure_start = serializers.IntegerField(
        min_value=0, max_value=reports.PRESSURE_MAX, required=False, allow_null=True
    )
    pressure_end = serializers.IntegerField(
        min_value=0, max_value=reports.PRESSURE_MAX, required=False, allow_null=True
    )
    respiratory_minutes = serializers.IntegerField(min_value=0, max_value=600, required=False, allow_null=True)


class ProblemSerializer(serializers.Serializer):
    asset = serializers.IntegerField(required=False, allow_null=True)
    missing = serializers.BooleanField(required=False, default=False)
    text = serializers.CharField(required=False, allow_blank=True, max_length=120, default="")
    done = serializers.BooleanField(required=False, default=False)


class VehicleReportInput(serializers.Serializer):
    revision = serializers.IntegerField(required=False, allow_null=True)
    crew = SeatSerializer(many=True, required=False)
    times = TimesSerializer(required=False)
    respiratory = RespiratorySerializer(many=True, required=False)
    equipment = serializers.ListField(child=serializers.IntegerField(), required=False, max_length=200)
    problems = ProblemSerializer(many=True, required=False)
    answers = serializers.DictField(required=False)
    text = serializers.CharField(required=False, allow_blank=True, max_length=2000)


class TotalReportInput(serializers.Serializer):
    revision = serializers.IntegerField(required=False, allow_null=True)
    kind = serializers.CharField(required=False, max_length=30)
    answers = serializers.DictField(required=False)
    text = serializers.CharField(required=False, allow_blank=True, max_length=50000)


def report_payload(report):
    return {
        "id": report.pk,
        "kind": report.kind,
        "status": report.status,
        "revision": report.revision,
        "author_name": report.author.get_full_name() if report.author_id else "",
        "submitted_at": report.submitted_at,
        "template_name": report.template_version.template.name if report.template_version_id else "Allgemein",
        "schema": reports.schema_of(report),
        "answers": reports.answers_of(report),
        "text": report.text,
        "problems": report.problems,
    }


# --- Vorlagen --------------------------------------------------------------------------------------------


class ReportTemplateSerializer(serializers.ModelSerializer):
    version = serializers.SerializerMethodField()
    has_changes = serializers.SerializerMethodField()
    problems = serializers.SerializerMethodField()

    class Meta:
        model = ReportTemplate
        fields = [
            "id",
            "department",
            "kind",
            "name",
            "keywords",
            "is_default",
            "draft",
            "archived",
            "version",
            "has_changes",
            "problems",
        ]

    def _current(self, obj):
        versions = sorted(obj.versions.all(), key=lambda version: version.number)
        return versions[-1] if versions else None

    def get_version(self, obj):
        current = self._current(obj)
        return current.number if current else None

    def get_has_changes(self, obj):
        current = self._current(obj)
        return current is None or current.schema != obj.draft

    def get_problems(self, obj):
        return report_schema.check(obj.draft, obj.kind, for_publish=True)

    def validate_keywords(self, value):
        if not isinstance(value, list) or len(value) > 40:
            raise ValidationError("Bitte eine Liste mit höchstens 40 Stichwörtern angeben.")
        cleaned = [" ".join(str(item).split())[:30] for item in value]
        return list(dict.fromkeys(item for item in cleaned if item))

    def validate(self, attrs):
        instance = self.instance
        for field in ("department", "kind"):
            if instance is not None and field in attrs and attrs[field] != getattr(instance, field):
                raise ValidationError({field: "Lässt sich nachträglich nicht ändern."})
        kind = attrs.get("kind") or getattr(instance, "kind", "")
        if "draft" in attrs:
            problems = report_schema.check(attrs["draft"], kind)
            if problems and (not isinstance(attrs["draft"], dict) or not problems[0]["path"]):
                raise ValidationError({"draft": problems[0]["message"]})
        self._check_unique(attrs, instance, kind)
        return attrs

    def _check_unique(self, attrs, instance, kind):
        department = attrs.get("department", getattr(instance, "department", None))
        others = ReportTemplate.objects.filter(department=department, kind=kind, archived=False)
        others = others.exclude(pk=instance.pk) if instance else others
        name = attrs.get("name") or getattr(instance, "name", "")
        if others.filter(name__iexact=name).exists():
            raise ValidationError({"name": "Diese Einsatzart gibt es schon."})
        if attrs.get("is_default") and others.filter(is_default=True).exists():
            raise ValidationError({"is_default": "Es gibt schon eine allgemeine Vorlage."})


class ReportTextBlockSerializer(serializers.ModelSerializer):
    class Meta:
        model = ReportTextBlock
        fields = ["id", "department", "title", "text", "kinds", "in_suggestion", "sort_order"]

    def validate_kinds(self, value):
        if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
            raise ValidationError("Bitte eine Liste von Einsatzarten angeben.")
        return value

    def validate_department(self, value):
        if self.instance is not None and value != self.instance.department:
            raise ValidationError("Lässt sich nachträglich nicht ändern.")
        return value
