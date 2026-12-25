"""Search provider for the service book."""

from django.utils import timezone

from search.formats import appointment, excerpt, joined
from search.providers import SearchField, SearchProvider, action, nearest_first, register
from servicebook.api.viewsets.service_viewsets import ServiceViewSet


@register
class ServiceSearch(SearchProvider):
    kind = "service"
    module = "servicebook"
    label = "Dienstbuch"
    icon = "pi pi-book"
    viewset = ServiceViewSet
    # Special incidents ("events") often name persons and injuries and are left out on purpose.
    fields = (
        SearchField("topic", title=True),
        SearchField("place"),
        SearchField("description"),
    )

    def ordering(self):
        return nearest_first("start", timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0))

    def with_related(self, queryset):
        return queryset.select_related("training_session").prefetch_related("operations_manager")

    def title(self, service):
        return service.topic or "Dienst ohne Thema"

    def subtitle(self, service, access):
        return joined(appointment(service.start), service.place)

    def target(self, service):
        return f"/servicebook/{service.pk}"

    def facts(self, service, access):
        return [
            ("Termin", appointment(service.start, service.end)),
            ("Ort", service.place),
            ("Leitung", ", ".join(person.get_full_name() for person in service.operations_manager.all())),
            ("Beschreibung", excerpt(service.description)),
        ]

    def actions(self, service, access):
        actions = []
        session_id = service.training_session_id
        if session_id and access.visible_ids("training_session", [session_id]):
            target = f"/training/sessions/{session_id}/plan"
            actions.append(action("plan", "Ausbildungsplan öffnen", "pi pi-calendar", to=target))
        if access.has_right("servicebook.change_service", self.department_ids(service)):
            target = f"/servicebook/{service.pk}/edit"
            actions.append(action("edit", "Dienstdaten bearbeiten", "pi pi-pencil", to=target))
        return actions
