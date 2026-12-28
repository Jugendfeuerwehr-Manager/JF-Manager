from django.db.models import Q
from rest_framework.filters import BaseFilterBackend, SearchFilter

from members.field_access import FIELD_RIGHTS, members_with_right
from members.models import Member
from members.services.member_table import MemberTableQuery


class MemberSearchFilter(SearchFilter):
    """``?search=`` over the name and, only where the caller may see them, protected fields.

    A match in a hidden field would confirm its content, e.g. whose e-mail address contains "müller".
    """

    protected_fields = ("email", "identityCardNumber")

    def get_search_fields(self, view, request):
        return ["name", "lastname"]

    def filter_queryset(self, request, queryset, view):
        terms = self.get_search_terms(request)
        if not terms:
            return queryset
        permission_by_field = {field: right for right, fields in FIELD_RIGHTS.items() for field in fields}
        allowed = {
            field: members_with_right(request.user, Member.objects.all(), permission_by_field[field]).values("pk")
            for field in self.protected_fields
        }
        for term in terms:
            condition = Q(name__icontains=term) | Q(lastname__icontains=term)
            for field, members in allowed.items():
                condition |= Q(**{f"{field}__icontains": term}, pk__in=members)
            queryset = queryset.filter(condition)
        return queryset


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
            parameter("qualification.{id}.days", "Days ahead for expiring, default 30"),
            parameter("qualifications", "Qualification type ids, comma-separated; empty: any type"),
            parameter("qualifications.state", "valid (default), missing, expiring or expired"),
            parameter("qualifications.match", "any (default) or all of the types"),
            parameter("qualifications.days", "Days ahead for expiring, default 30"),
            parameter("extra.{key}", "Value of an additional field; .min, .max and .set as above"),
            parameter(
                "ordering",
                "name, lastname, age, birthday, joined, left_at, gender, city, status, group, extra.{key}; "
                "prefix - for descending",
            ),
        ]
