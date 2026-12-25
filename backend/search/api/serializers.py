from rest_framework import serializers

from search.text import MAX_QUERY_LENGTH, clean_query

MAX_RECENT = 8


class DepartmentContextSerializer(serializers.Serializer):
    department = serializers.IntegerField(required=False, allow_null=True, default=None, min_value=1)


class SearchRequestSerializer(DepartmentContextSerializer):
    query = serializers.CharField(max_length=MAX_QUERY_LENGTH)
    module = serializers.CharField(max_length=40, required=False, allow_blank=True, default="")
    kind = serializers.CharField(max_length=40, required=False, allow_blank=True, default="")

    def validate_query(self, value):
        query = clean_query(value)
        if not query:
            raise serializers.ValidationError("Bitte einen Suchtext eingeben.")
        return query


class CodeRequestSerializer(DepartmentContextSerializer):
    code = serializers.CharField(max_length=MAX_QUERY_LENGTH)

    def validate_code(self, value):
        code = clean_query(value)
        if not code:
            raise serializers.ValidationError("Bitte einen Code eingeben.")
        return code


class ReferenceSerializer(serializers.Serializer):
    kind = serializers.CharField(max_length=40)
    id = serializers.IntegerField(min_value=1, max_value=2**63 - 1)


class PreviewRequestSerializer(DepartmentContextSerializer, ReferenceSerializer):
    pass


class RecentRequestSerializer(DepartmentContextSerializer):
    items = ReferenceSerializer(many=True, max_length=MAX_RECENT)
