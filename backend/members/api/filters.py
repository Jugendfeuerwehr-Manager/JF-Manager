from rest_framework import filters

from members.field_access import BIRTHDAY_RIGHT, members_with_right


class MemberOrderingFilter(filters.OrderingFilter):
    """Ignores ``ordering=birthday`` unless the caller may see the birthday of every listed member:
    the order alone would narrow down hidden dates."""

    def get_ordering(self, request, queryset, view):
        ordering = super().get_ordering(request, queryset, view)
        if not any(term.lstrip("-") == "birthday" for term in ordering or ()):
            return ordering
        allowed = members_with_right(request.user, queryset, BIRTHDAY_RIGHT)
        if not queryset.exclude(pk__in=allowed.values("pk")).exists():
            return ordering
        remaining = [term for term in ordering if term.lstrip("-") != "birthday"]
        return remaining or self.get_default_ordering(view)
