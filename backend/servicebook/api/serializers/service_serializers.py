"""Service serializers with computed fields and attendance summaries."""

from django.db.models import Count
from rest_framework import serializers

from members.models import Member
from servicebook.models import Attendance, ReportTopic, Service
from servicebook.selectors import attendance_counts_by_service
from users.models import CustomUser


class OperationsManagerSerializer(serializers.ModelSerializer):
    """Minimal serializer for operations managers."""

    full_name = serializers.CharField(source="get_full_name", read_only=True)

    class Meta:
        model = CustomUser
        fields = ["id", "username", "full_name", "email"]


class AttendanceSummarySerializer(serializers.Serializer):
    """Serializer for attendance summary statistics."""

    present = serializers.IntegerField()
    excused = serializers.IntegerField()
    absent = serializers.IntegerField()
    total = serializers.IntegerField()


class ServiceListSerializer(serializers.ModelSerializer):
    training_status = serializers.CharField(source="training_session.status", read_only=True, default=None)
    """Lightweight serializer for service lists with attendance summary."""

    operations_manager = OperationsManagerSerializer(many=True, read_only=True)
    operations_manager_ids = serializers.PrimaryKeyRelatedField(
        queryset=CustomUser.objects.all(), source="operations_manager", many=True, write_only=True, required=False
    )

    # Attendance summary
    attendance_summary = serializers.SerializerMethodField()
    has_events = serializers.BooleanField(read_only=True)

    class Meta:
        model = Service
        fields = [
            "id",
            "start",
            "end",
            "place",
            "topic",
            "department",
            "restricted",
            "training_session",
            "training_status",
            "operations_manager",
            "operations_manager_ids",
            "attendance_summary",
            "has_events",
            "report_category",
            "report_topics",
        ]

    def _attendance_counts(self):
        """Counts of all services in this response, read once."""
        counts = self.context.get("_attendance_counts")
        if counts is None:
            root = self.root.instance
            services = [root] if isinstance(root, Service) else root
            counts = attendance_counts_by_service([service.pk for service in services])
            self.context["_attendance_counts"] = counts
        return counts

    def get_attendance_summary(self, obj):
        """Calculate attendance summary for this service."""
        # Try to use pre-calculated summary if available
        if hasattr(obj, "attendance_summary"):
            return {
                "present": obj.attendance_summary.get("A", 0),
                "excused": obj.attendance_summary.get("E", 0),
                "absent": obj.attendance_summary.get("F", 0),
                "total": sum(obj.attendance_summary.values()),
            }

        # Otherwise calculate from database
        counts = {"A": 0, "E": 0, "F": 0, **self._attendance_counts().get(obj.pk, {})}

        return {
            "present": counts["A"],
            "excused": counts["E"],
            "absent": counts["F"],
            "total": sum(counts.values()),
        }


class AttendeeDetailSerializer(serializers.ModelSerializer):
    """Serializer for attendee information in service details."""

    full_name = serializers.CharField(source="get_full_name", read_only=True)
    status = serializers.SerializerMethodField()

    class Meta:
        model = Member
        fields = ["id", "name", "lastname", "full_name", "status"]

    def get_status(self, obj):
        """Get attendance status for this member."""
        service = self.context.get("service")
        if service:
            attendance = Attendance.objects.filter(service=service, person=obj).first()
            if attendance:
                return attendance.state
        return None


class ServiceDetailSerializer(serializers.ModelSerializer):
    training_status = serializers.CharField(source="training_session.status", read_only=True, default=None)
    """Detailed serializer for individual service view."""

    operations_manager = OperationsManagerSerializer(many=True, read_only=True)
    operations_manager_ids = serializers.PrimaryKeyRelatedField(
        queryset=CustomUser.objects.all(), source="operations_manager", many=True, write_only=True, required=False
    )

    # Attendance information
    attendance_summary = serializers.SerializerMethodField()
    attendees_with_status = serializers.SerializerMethodField()
    has_events = serializers.BooleanField(read_only=True)

    # Computed fields
    duration_minutes = serializers.SerializerMethodField()
    can_write_parent_notes = serializers.SerializerMethodField()

    class Meta:
        model = Service
        fields = [
            "id",
            "start",
            "end",
            "place",
            "topic",
            "description",
            "events",
            "department",
            "restricted",
            "training_session",
            "training_status",
            "operations_manager",
            "operations_manager_ids",
            "attendance_summary",
            "attendees_with_status",
            "has_events",
            "duration_minutes",
            "can_write_parent_notes",
            "report_category",
            "report_topics",
        ]

    def get_can_write_parent_notes(self, obj) -> bool:
        """Whether the attendance shows feedback for parents (issue #58); the entry API checks per member."""
        from departments.mixins import DepartmentScopeViewSetMixin
        from members.services.parent_notes import PERMISSION

        request = self.context.get("request")
        user = getattr(request, "user", None)
        if not (user and user.is_authenticated):
            return False
        scope = DepartmentScopeViewSetMixin()
        return all(
            scope._has_right_in_department(user, name, obj.department_id)
            for name in (PERMISSION, "members.view_event", "members.add_event")
        )

    def get_attendance_summary(self, obj):
        """Calculate attendance summary."""
        attendance_counts = Attendance.objects.filter(service=obj).values("state").annotate(count=Count("id"))
        counts = {"A": 0, "E": 0, "F": 0}
        for item in attendance_counts:
            counts[item["state"]] = item["count"]

        return {
            "present": counts["A"],
            "excused": counts["E"],
            "absent": counts["F"],
            "total": sum(counts.values()),
        }

    def get_attendees_with_status(self, obj):
        """Get all attendees with their attendance status."""
        attendances = Attendance.objects.filter(service=obj).select_related("person")
        return [
            {
                "id": att.person.id,
                "name": att.person.name,
                "lastname": att.person.lastname,
                "full_name": att.person.get_full_name(),
                "state": att.state,
                "attendance_id": att.id,
            }
            for att in attendances
        ]

    def get_duration_minutes(self, obj):
        """Calculate service duration in minutes."""
        if obj.start and obj.end:
            delta = obj.end - obj.start
            return int(delta.total_seconds() / 60)
        return None


class ReportFieldsMixin(serializers.Serializer):
    """How the service counts in the DJF annual report."""

    report_topics = serializers.ListField(
        child=serializers.ChoiceField(choices=ReportTopic.choices), required=False, max_length=len(ReportTopic.choices)
    )

    def validate_report_topics(self, value):
        return [topic for topic in ReportTopic.values if topic in value]


STAFF_FIELDS = ("staff_circles", "staff_users", "staff_request")


class ServiceCreateSerializer(ReportFieldsMixin, serializers.ModelSerializer):
    """Serializer for creating new services."""

    operations_manager_ids = serializers.PrimaryKeyRelatedField(
        queryset=CustomUser.objects.all(), source="operations_manager", many=True, required=False
    )
    # Also publish the exercise in the training calendar; it then owns time, topic and place.
    create_training_session = serializers.BooleanField(write_only=True, required=False, default=False)
    # Only together with an exercise: who is asked, and whether others may know the service (issue #57).
    restricted = serializers.BooleanField(write_only=True, required=False, default=False)
    staff_circles = serializers.ListField(
        child=serializers.IntegerField(min_value=1), max_length=50, write_only=True, required=False
    )
    staff_users = serializers.ListField(
        child=serializers.IntegerField(min_value=1), max_length=200, write_only=True, required=False
    )
    staff_request = serializers.BooleanField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = Service
        fields = [
            "start",
            "end",
            "place",
            "topic",
            "description",
            "events",
            "department",
            "operations_manager_ids",
            "report_category",
            "report_topics",
            "create_training_session",
            "restricted",
            "staff_circles",
            "staff_users",
            "staff_request",
        ]

    def validate(self, data):
        """Validate service data."""
        if data.get("start") and data.get("end") and data["end"] <= data["start"]:
            raise serializers.ValidationError({"end": "Das Ende muss nach dem Beginn liegen."})
        planned = data.get("create_training_session")
        if not planned and (data.get("restricted") or any(data.get(name) is not None for name in STAFF_FIELDS)):
            raise serializers.ValidationError(
                {"create_training_session": "Ein Personenkreis braucht einen Termin im Ausbildungskalender."}
            )
        return data

    def create(self, validated_data):
        # Not model fields; the viewset routes a requested exercise before saving.
        for name in ("create_training_session", "restricted", *STAFF_FIELDS):
            validated_data.pop(name, None)
        return super().create(validated_data)


class ServiceUpdateSerializer(ReportFieldsMixin, serializers.ModelSerializer):
    """Serializer for updating services."""

    operations_manager_ids = serializers.PrimaryKeyRelatedField(
        queryset=CustomUser.objects.all(), source="operations_manager", many=True, required=False
    )

    class Meta:
        model = Service
        fields = [
            "start",
            "end",
            "place",
            "topic",
            "description",
            "events",
            "department",
            "operations_manager_ids",
            "report_category",
            "report_topics",
        ]

    def validate(self, data):
        """Validate service data."""
        start = data.get("start", self.instance.start if self.instance else None)
        end = data.get("end", self.instance.end if self.instance else None)

        if start and end and end <= start:
            raise serializers.ValidationError({"end": "Das Ende muss nach dem Beginn liegen."})
        return data
