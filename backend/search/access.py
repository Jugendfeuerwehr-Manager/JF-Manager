"""What the signed-in user may see, answered once per request.

Rights come from the same helpers and ViewSets the modules use; the search has
no rules of its own.
"""

from functools import cached_property

from django.http import HttpRequest, QueryDict
from rest_framework.exceptions import APIException, PermissionDenied
from rest_framework.request import Request

from departments.models import Department
from inventory.api.access import get_user_department_ids, is_org_wide_user
from search.providers import get_provider
from settings_manager.modules import is_enabled


class SearchAccess:
    def __init__(self, request, department_id=None):
        self.request = request
        self.user = request.user
        self.department_id = department_id
        self._right_ids = {}
        self._visible = {}
        self._visible_ids = {}
        self._modules = {}
        if department_id is None or self.org_wide:
            return
        if department_id not in self.department_ids:
            raise PermissionDenied("Sie haben keinen Zugriff auf die angeforderte Abteilung.")

    # Rights ---------------------------------------------------------------

    def right_ids(self, permission):
        """Departments where ``permission`` applies; None means the whole organisation."""
        if permission not in self._right_ids:
            self._right_ids[permission] = self._load_right_ids(permission)
        return self._right_ids[permission]

    def _load_right_ids(self, permission):
        """Same answer as ``visible_item_department_ids``, but the roles are read once, not per right."""
        has_everywhere = self.user.has_perm(permission)
        if has_everywhere and self.org_wide:
            return None
        if has_everywhere:
            return self.department_ids
        return {department_id for department_id, name in self._role_permissions if name == permission}

    @cached_property
    def org_wide(self):
        return is_org_wide_user(self.user)

    @cached_property
    def department_ids(self):
        return get_user_department_ids(self.user)

    @cached_property
    def _role_permissions(self):
        rows = self.user.department_roles.values_list(
            "department_id",
            "groups__permissions__content_type__app_label",
            "groups__permissions__codename",
        )
        return {(department_id, f"{app_label}.{codename}") for department_id, app_label, codename in rows}

    @cached_property
    def has_other_departments(self):
        """Whether records outside the current department can be visible at all."""
        if self.department_id is None:
            return False
        return self.org_wide or self.department_ids != {self.department_id}

    def has_right(self, permission, department_ids):
        """``permission`` in at least one of the departments; without any, organisation-wide only."""
        allowed = self.right_ids(permission)
        return allowed is None or bool(allowed & set(department_ids))

    def has_right_somewhere(self, permission):
        return self.right_ids(permission) != set()

    def module_enabled(self, provider):
        """The middleware blocks a switched-off module by its address; the search has to ask itself."""
        key = provider.optional_module
        if key is None:
            return True
        if key not in self._modules:
            self._modules[key] = is_enabled(key)
        return self._modules[key]

    # Records --------------------------------------------------------------

    def visible(self, provider, department_id):
        """The records the module's own list shows in this department context (None: all departments)."""
        key = (provider.kind, department_id)
        if key not in self._visible:
            self._visible[key] = self._list_queryset(provider, department_id)
        return self._visible[key]

    def visible_ids(self, kind, ids):
        """Which of ``ids`` the user finds in any department."""
        ids = frozenset(ids)
        key = (kind, ids)
        if key not in self._visible_ids:
            queryset = self.visible(get_provider(kind), None).filter(pk__in=ids)
            self._visible_ids[key] = set(queryset.values_list("pk", flat=True))
        return self._visible_ids[key]

    def _list_queryset(self, provider, department_id):
        if not self.module_enabled(provider):
            return provider.model._default_manager.none()
        view = provider.viewset()
        view.request = self._list_request(department_id)
        view.action, view.detail = "list", False
        view.args, view.kwargs, view.format_kwarg = (), {}, None
        try:
            view.check_permissions(view.request)
            queryset = view.filter_queryset(view.get_queryset())
        except APIException:
            return provider.model._default_manager.none()
        return queryset.order_by()

    def _list_request(self, department_id):
        http_request = HttpRequest()
        http_request.method = "GET"
        http_request.META = self.request.META
        http_request.session = getattr(self.request, "session", None)
        http_request.GET = QueryDict("" if department_id is None else f"department={int(department_id)}")
        http_request.user = self.user
        request = Request(http_request)
        request.user = self.user
        return request

    # Departments ----------------------------------------------------------

    @cached_property
    def _departments(self):
        return {department.pk: department for department in Department.objects.order_by("name")}

    def shown_departments(self, provider, record):
        """Departments of the record in which the user may read it; others stay unnamed."""
        allowed = self.right_ids(provider.right_for(record))
        ids = set(provider.department_ids(record))
        if allowed is not None:
            ids &= allowed
        return [department for pk, department in self._departments.items() if pk in ids]

    def opening_context(self, provider, record):
        """Department to switch to before a record outside the current one can be opened."""
        shown = self.shown_departments(provider, record)
        if shown:
            return {"id": shown[0].pk, "name": shown[0].name}
        allowed = self.right_ids(provider.right_for(record))
        if allowed is None or self.org_wide:
            return {"id": None, "name": "Alle Abteilungen"}
        first = next((d for pk, d in self._departments.items() if pk in allowed), None)
        return {"id": first.pk, "name": first.name} if first else None
