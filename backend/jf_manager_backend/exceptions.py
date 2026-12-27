"""API-wide handling of exceptions DRF does not know."""

from django.db.models import ProtectedError
from rest_framework import status
from rest_framework.exceptions import APIException
from rest_framework.views import exception_handler as drf_exception_handler


class StillInUse(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_code = "still_in_use"


def exception_handler(exc, context):
    """Answer the deletion of a record that is still referenced with the reason instead of a server error."""
    if isinstance(exc, ProtectedError):
        # Only the kinds of records: single entries may belong to a department the user cannot see.
        kinds = sorted({str(record._meta.verbose_name_plural) for record in exc.protected_objects})
        exc = StillInUse(f"Löschen nicht möglich, weil der Eintrag noch verwendet wird ({', '.join(kinds)}).")
    return drf_exception_handler(exc, context)
