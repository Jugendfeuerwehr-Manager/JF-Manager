from rest_framework import serializers

from membership.models import AnnualReport, StatisticsProfile
from membership.services.report_activities import ANSWER_ROWS, COUNT_ROWS


class StatisticsProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = StatisticsProfile
        fields = ["id", "department", "djf_org_id", "org_kind", "founded_on", "include_status_categories"]
        read_only_fields = ["id"]

    def validate_include_status_categories(self, value):
        allowed = {"trial", "active", "passive"}
        if not isinstance(value, list) or not set(value) <= allowed or not value:
            raise serializers.ValidationError("Erlaubt sind Probezeit, Aktiv und Passiv.")
        return sorted(set(value))


class AnnualReportSerializer(serializers.ModelSerializer):
    class Meta:
        model = AnnualReport
        fields = ["id", "department", "year", "reference_date", "state", "finalized_at", "updated_at"]
        read_only_fields = fields


class ReportQuerySerializer(serializers.Serializer):
    department = serializers.IntegerField()
    year = serializers.IntegerField(min_value=2000, max_value=2100)


class SlidesSerializer(ReportQuerySerializer):
    # The browser sends the logo of the organisation along: the server knows only its address and
    # does not fetch addresses from the settings.
    logo = serializers.FileField(required=False)


class CountsSerializer(serializers.Serializer):
    m = serializers.IntegerField(min_value=0, max_value=9999, required=False, default=0)
    w = serializers.IntegerField(min_value=0, max_value=9999, required=False, default=0)
    d = serializers.IntegerField(min_value=0, max_value=9999, required=False, default=0)


class ActivitySerializer(serializers.Serializer):
    label = serializers.CharField(max_length=200)
    value = serializers.IntegerField(min_value=0, max_value=99999)


def _known(values, rows):
    """Entered values by key; ``null`` takes a value back, so the computed one counts again."""
    known = {key for key, _label in rows}
    unknown = set(values) - known
    if unknown:
        raise serializers.ValidationError(f"Unbekanntes Feld: {', '.join(sorted(unknown))}")
    return {key: value for key, value in values.items() if value is not None}


class ManualSerializer(ReportQuerySerializer):
    supervisors = CountsSerializer(required=False)
    under_27 = CountsSerializer(required=False, allow_null=True)
    answers = serializers.DictField(child=serializers.BooleanField(allow_null=True), required=False)
    counts = serializers.DictField(
        child=serializers.IntegerField(min_value=0, max_value=99999, allow_null=True), required=False
    )
    # Own numbers for the slides; the portal does not ask for them.
    activities = ActivitySerializer(many=True, required=False)

    def validate_answers(self, value):
        return _known(value, ANSWER_ROWS)

    def validate_counts(self, value):
        return _known(value, COUNT_ROWS)

    def validate(self, attrs):
        for name in ("supervisors", "under_27"):
            counts = attrs.get(name)
            if counts is not None:
                counts["total"] = counts["m"] + counts["w"] + counts["d"]
        return attrs
