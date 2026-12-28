"""Base class and registry for searchable data types (docs/architecture/global-search.md)."""

from dataclasses import dataclass

from django.core.exceptions import ImproperlyConfigured
from django.db.models import Case, F, When

_registry = {}


@dataclass(frozen=True)
class SearchField:
    """A searchable text field.

    ``right``  needed in one of the record's departments; without it the field does not match.
    ``title``  part of the name: ranks higher, tolerates typing errors, matches from one letter.
    ``code``   number on a label: an exact match goes to the top.
    ``phone``  compared without spaces and separators.
    ``person`` name of a person: also found by names that sound alike (Meier, Maier).
    ``many``   reached through a reverse or many-to-many relation.
    ``prefix`` path of a short code shown in front of the number: "GAS" and "0004" are also found as "GAS-0004".
    """

    path: str
    right: str | None = None
    title: bool = False
    code: bool = False
    phone: bool = False
    person: bool = False
    many: bool = False
    prefix: str | None = None


class SearchProvider:
    kind = ""
    #: Module of the page the user is on; its hits come first.
    module = ""
    label = ""
    icon = "pi pi-file"
    #: Key in ``settings_manager.modules``; while that module is switched off, its records do not exist for the search.
    optional_module = None
    #: Position among equally good groups; the same number keeps the order of the apps.
    rank = 0
    #: The module's own list: decides on access and visible records.
    viewset = None
    #: Path from the record to its departments.
    department_path = "department"
    fields = ()

    @property
    def model(self):
        return self.viewset.queryset.model

    @property
    def view_right(self):
        meta = self.model._meta
        return f"{meta.app_label}.view_{meta.model_name}"

    def available(self, access):
        """Whether this data type is offered to the user at all."""
        return access.has_right_somewhere(self.view_right)

    def right_for(self, record):
        """Right that names the departments of this record, see ``SearchAccess.shown_departments``."""
        return self.view_right

    def narrow(self, queryset, access):
        """Leave out visible records that this user could not open from a hit."""
        return queryset

    def ordering(self):
        """Order of equally good hits."""
        return [field.path for field in self.fields if field.title and "__" not in field.path]

    def with_related(self, queryset):
        """Load what ``result`` needs in few queries."""
        return queryset

    def department_ids(self, record):
        return [] if record.department_id is None else [record.department_id]

    def title(self, record):
        return str(record)

    def subtitle(self, record, access):
        return ""

    def target(self, record):
        """Path of the page that opens the record."""
        raise NotImplementedError

    def facts(self, record, access):
        """``(label, value)`` pairs for the preview, only what the detail page shows this user."""
        return []

    def actions(self, record, access):
        """Further steps as ``action(...)``; each leads to an existing page or dialog."""
        return []


def action(key, label, icon, *, to=None, href=None):
    return {"key": key, "label": label, "icon": icon, "to": to, "href": href}


def nearest_first(path, now):
    """Upcoming dates first, the next one on top, then the past, the latest on top."""
    upcoming = Case(When(**{f"{path}__gte": now}, then=F(path)))
    return [upcoming.asc(nulls_last=True), F(path).desc()]


def register(provider_class):
    provider = provider_class()
    if any(field.title and field.right for field in provider.fields):
        # Titles are shown to everyone who sees the record.
        raise ImproperlyConfigured(f"{provider_class.__name__}: title fields cannot need an extra right.")
    if provider.kind in _registry:
        raise ImproperlyConfigured(f"Search kind {provider.kind!r} is registered twice.")
    _registry[provider.kind] = provider
    return provider_class


def providers():
    return sorted(_registry.values(), key=lambda provider: provider.rank)


def get_provider(kind):
    return _registry.get(kind)
