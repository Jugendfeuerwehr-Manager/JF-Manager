from rest_framework import permissions, viewsets
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from departments.permission_catalog import build_catalog
from departments.role_assignments import assignable_departments, is_role_administrator


def may_read_catalog(user):
    """Everyone who edits role templates, manages accounts or assigns roles."""
    if user.has_perm("departments.view_roletemplate") or user.has_perm("users.view_customuser"):
        return True
    return is_role_administrator(user) or assignable_departments(user).exists()


class PermissionCatalogViewSet(viewsets.ViewSet):
    """Read-only, plain-language catalogue of every permission."""

    # Only metadata about permissions, no personal data; still limited to the
    # people who work with roles, see may_read_catalog.
    permission_classes = [permissions.IsAuthenticated]

    def list(self, request):
        if not may_read_catalog(request.user):
            raise PermissionDenied("Keine Berechtigung für den Rechtekatalog.")
        return Response(build_catalog())
