"""Search providers for operations and briefings.

Reports, diary, notes and the names of people on an operation are left out on purpose: they can
contain details about those affected.
"""

from operations.api.briefings import BriefingViewSet
from operations.api.operations import OperationViewSet
from operations.models import Briefing, Operation
from search.formats import appointment, day, excerpt, joined
from search.providers import SearchField, SearchProvider, action, register


@register
class OperationSearch(SearchProvider):
    kind = "operation"
    module = "operations"
    optional_module = "operations"
    label = "Einsätze"
    icon = "pi pi-bolt"
    viewset = OperationViewSet
    model = Operation
    fields = (
        SearchField("keyword", title=True),
        SearchField("kind", title=True),
        SearchField("number", code=True),
        SearchField("place_object"),
        SearchField("street"),
        SearchField("city"),
        SearchField("district"),
    )

    def ordering(self):
        return ["-alarm_at"]

    def title(self, operation):
        return operation.keyword or operation.kind or "Einsatz"

    @staticmethod
    def _place(operation):
        return ", ".join(part for part in (operation.street, operation.city) if part)

    def subtitle(self, operation, access):
        state = "" if operation.is_locked else "in Bearbeitung"
        return joined(day(operation.alarm_at), self._place(operation), operation.number, state)

    def target(self, operation):
        return f"/einsaetze/{operation.pk}"

    def facts(self, operation, access):
        return [
            ("Alarm", appointment(operation.alarm_at, operation.ended_at)),
            ("Art", operation.kind),
            ("Objekt", operation.place_object),
            ("Ort", joined(self._place(operation), operation.district)),
            ("Status", operation.get_status_display()),
        ]

    def actions(self, operation, access):
        return [action("print", "Druckansicht", "pi pi-print", to=f"/einsaetze/{operation.pk}/drucken")]


@register
class BriefingSearch(SearchProvider):
    kind = "briefing"
    module = "operations"
    optional_module = "briefings"
    label = "Einweisungen"
    icon = "pi pi-check-square"
    viewset = BriefingViewSet
    model = Briefing
    fields = (
        SearchField("title", title=True),
        SearchField("number", code=True),
        SearchField("kind"),
        SearchField("place"),
        SearchField("topic"),
    )

    def ordering(self):
        return ["-starts_at"]

    def with_related(self, queryset):
        return queryset.prefetch_related("participants")

    def title(self, briefing):
        return briefing.title

    def subtitle(self, briefing, access):
        return joined(day(briefing.starts_at), briefing.kind, briefing.place)

    def target(self, briefing):
        return f"/einweisungen?briefing={briefing.pk}"

    def facts(self, briefing, access):
        return [
            ("Beginn", appointment(briefing.starts_at, briefing.ends_at)),
            ("Ort", briefing.place),
            ("Thema", excerpt(briefing.topic)),
            ("Teilnehmende", len(briefing.participants.all())),
            ("Wiederholung fällig", day(briefing.repeat_on)),
        ]
