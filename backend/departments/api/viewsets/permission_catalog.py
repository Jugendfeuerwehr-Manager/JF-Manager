from rest_framework import permissions, viewsets
from rest_framework.response import Response

from departments.permission_catalog import build_catalog


class PermissionCatalogViewSet(viewsets.ViewSet):
    """Read-only, plain-language catalogue of every permission."""

    # The catalogue only describes what each permission allows; it holds no
    # personal or department data. Every signed-in person may read it so that
    # "Was darf ich?" can explain their own rights. Who holds which right is
    # still decided by the role-assignment endpoints.
    permission_classes = [permissions.IsAuthenticated]

    def list(self, request):
        return Response(build_catalog())
