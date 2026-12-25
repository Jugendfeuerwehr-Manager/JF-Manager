"""Search providers for exercises and the shared library."""

from datetime import datetime

from django.utils import timezone

from search.formats import appointment, excerpt, joined
from search.providers import SearchField, SearchProvider, action, nearest_first, register
from training.api.permissions import LIBRARY_PERMISSION
from training.api.viewsets.library import LibraryBlockViewSet
from training.api.viewsets.session import TrainingSessionViewSet
from training.models import LibraryBlock


def _at(session, time):
    return timezone.make_aware(datetime.combine(session.date, time))


@register
class TrainingSessionSearch(SearchProvider):
    kind = "training_session"
    module = "training"
    label = "Ausbildung"
    icon = "pi pi-calendar"
    viewset = TrainingSessionViewSet
    fields = (
        SearchField("title", title=True),
        SearchField("location"),
        SearchField("description"),
    )

    def ordering(self):
        return [*nearest_first("date", timezone.localdate()), "start_time"]

    def with_related(self, queryset):
        return queryset.select_related("servicebook_entry").prefetch_related("groups")

    def title(self, session):
        return session.title

    def _status(self, session):
        return "" if session.status == session.Status.PUBLISHED else session.get_status_display()

    def subtitle(self, session, access):
        return joined(appointment(_at(session, session.start_time)), session.location, self._status(session))

    def target(self, session):
        return f"/training/sessions/{session.pk}/plan"

    def facts(self, session, access):
        return [
            ("Termin", appointment(_at(session, session.start_time), _at(session, session.end_time))),
            ("Status", session.get_status_display()),
            ("Ort", session.location),
            ("Gruppen", ", ".join(group.name for group in session.groups.all()) or "Alle Gruppen"),
            ("Beschreibung", excerpt(session.description)),
        ]

    def actions(self, session, access):
        target = f"/training/sessions/{session.pk}/handout"
        actions = [action("handout", "Handout öffnen", "pi pi-file", to=target)]
        service = getattr(session, "servicebook_entry", None)
        if service and access.visible_ids("service", [service.pk]):
            actions.append(action("service", "Dienstbucheintrag öffnen", "pi pi-book", to=f"/servicebook/{service.pk}"))
        return actions


@register
class LibraryBlockSearch(SearchProvider):
    kind = "library_block"
    module = "training"
    label = "Bibliothek"
    icon = "pi pi-bookmark"
    viewset = LibraryBlockViewSet
    model = LibraryBlock
    # The library belongs to nobody and every staff account may read it; the page is part of the training module.
    view_right = "training.view_trainingsession"
    fields = (
        SearchField("title", title=True),
        SearchField("description"),
        SearchField("learning_objective"),
        SearchField("category__name"),
        SearchField("tags__name", many=True),
    )

    def with_related(self, queryset):
        return queryset.select_related("category").prefetch_related("tags")

    def department_ids(self, block):
        return []

    def title(self, block):
        return block.title

    def _category(self, block):
        return block.category.name if block.category else ""

    def subtitle(self, block, access):
        return joined(self._category(block), f"{block.default_duration_minutes} Minuten")

    def target(self, block):
        return f"/training/library?block={block.pk}"

    def facts(self, block, access):
        return [
            ("Kurzbeschreibung", excerpt(block.description)),
            ("Lernziel", excerpt(block.learning_objective)),
            ("Kategorie", self._category(block)),
            ("Dauer", f"{block.default_duration_minutes} Minuten"),
            ("Tags", ", ".join(tag.name for tag in block.tags.all())),
        ]

    def actions(self, block, access):
        # Same rule as CanManageLibrary: editors change everything, contributors their own blocks.
        own = block.created_by_id == access.user.pk and access.has_right_somewhere(LIBRARY_PERMISSION)
        if not own and not access.user.has_perm(LIBRARY_PERMISSION):
            return []
        return [action("edit", "Bearbeiten", "pi pi-pencil", to=f"/training/library/{block.pk}/edit")]
