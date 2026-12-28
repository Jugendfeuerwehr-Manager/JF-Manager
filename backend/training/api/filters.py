"""Django-filter FilterSets for Training API."""

from django.db.models import F, Q
from django_filters import rest_framework as filters
from rest_framework.filters import OrderingFilter

from training.library import DURATION_BUCKETS, duration_q, origin_q, usage_q
from training.models import LibraryBlock, LibraryBlockTag, TrainingBlock, TrainingSession


class NullsLastOrderingFilter(OrderingFilter):
    """Ordering that puts empty values last in both directions, on every database.

    PostgreSQL sorts NULL first when descending, SQLite last: without this, blocks that
    were never used would top the list "last used" in production only.
    """

    def filter_queryset(self, request, queryset, view):
        ordering = self.get_ordering(request, queryset, view)
        if not ordering:
            return queryset
        expressions = []
        for field in ordering:
            if not isinstance(field, str):
                expressions.append(field)
                continue
            if field.startswith("-"):
                expressions.append(F(field[1:]).desc(nulls_last=True))
                continue
            expressions.append(F(field).asc(nulls_last=True))
        return queryset.order_by(*expressions)


class TrainingSessionFilter(filters.FilterSet):
    date_from = filters.DateFilter(field_name="date", lookup_expr="gte")
    date_to = filters.DateFilter(field_name="date", lookup_expr="lte")
    group = filters.NumberFilter(field_name="groups__id")
    has_recurrence = filters.BooleanFilter(method="filter_has_recurrence")

    class Meta:
        model = TrainingSession
        fields = ["date_from", "date_to", "group", "has_recurrence"]

    def filter_has_recurrence(self, queryset, name, value):
        if value:
            return queryset.exclude(recurrence_rule__isnull=True)
        return queryset.filter(recurrence_rule__isnull=True)


class TrainingBlockFilter(filters.FilterSet):
    session = filters.NumberFilter(field_name="session__id")
    group = filters.NumberFilter(field_name="groups__id")

    class Meta:
        model = TrainingBlock
        fields = ["session", "group"]


class LibraryBlockFilter(filters.FilterSet):
    """Library search: one text query plus facets. Values of one facet are OR-ed, facets are AND-ed."""

    category = filters.NumberFilter(field_name="category__id")
    tag = filters.ModelMultipleChoiceFilter(field_name="tags", queryset=LibraryBlockTag.objects.all())
    duration = filters.MultipleChoiceFilter(choices=[(key, key) for key in DURATION_BUCKETS], method="filter_duration")
    usage = filters.MultipleChoiceFilter(choices=[("unused", "unused"), ("stale", "stale")], method="filter_usage")
    origin = filters.MultipleChoiceFilter(choices=[("own", "own"), ("imported", "imported")], method="filter_origin")
    is_public = filters.BooleanFilter()
    search = filters.CharFilter(method="filter_search")

    class Meta:
        model = LibraryBlock
        fields = ["category", "tag", "is_public"]

    def filter_search(self, queryset, name, value):
        value = value.strip()
        if not value:
            return queryset
        return queryset.filter(
            Q(title__icontains=value)
            | Q(description__icontains=value)
            | Q(content__icontains=value)
            | Q(learning_objective__icontains=value)
            | Q(tags__name__icontains=value)
            | Q(category__name__icontains=value)
            | Q(materials__label__icontains=value)
        ).distinct()

    def filter_duration(self, queryset, name, value):
        return queryset.filter(duration_q(value)) if value else queryset

    def filter_usage(self, queryset, name, value):
        return queryset.filter(usage_q(value)) if value else queryset

    def filter_origin(self, queryset, name, value):
        return queryset.filter(origin_q(value)) if value else queryset
