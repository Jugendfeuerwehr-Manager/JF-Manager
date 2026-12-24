from rest_framework.filters import BaseFilterBackend

from members.services.member_table import MemberTableQuery


class MemberTableFilterBackend(BaseFilterBackend):
    """Column filters and ``?ordering=`` of the member table (issue #70)."""

    def filter_queryset(self, request, queryset, view):
        if view.detail:
            return queryset
        table = MemberTableQuery(view, request.user)
        terms = [term.strip() for term in request.query_params.get("ordering", "").split(",") if term.strip()]
        return table.order(table.filter(queryset, request.query_params), terms or view.ordering)

    def get_schema_operation_parameters(self, view):
        def parameter(name, description):
            return {
                "name": name,
                "in": "query",
                "required": False,
                "description": description,
                "schema": {"type": "string"},
            }

        return [
            parameter("status", "Status ids, comma-separated"),
            parameter("group", "Group ids, comma-separated"),
            parameter("departments", "Department ids, comma-separated"),
            parameter("gender", "male, female, diverse; comma-separated"),
            parameter("canSwimm", "true or false"),
            parameter("city", "Part of the city name"),
            parameter("age.min", "Minimum age in whole years (also age.max)"),
            parameter("joined.min", "Joined on or after, YYYY-MM-DD (also joined.max, left_at.min, left_at.max)"),
            parameter("email.set", "true: value present, false: missing. Works for every column but the name"),
            parameter("qualification.{id}", "valid, missing, expiring or expired"),
            parameter("extra.{key}", "Value of an additional field; .min, .max and .set as above"),
            parameter(
                "ordering",
                "name, lastname, age, birthday, joined, left_at, gender, city, status, group, extra.{key}; "
                "prefix - for descending",
            ),
        ]
