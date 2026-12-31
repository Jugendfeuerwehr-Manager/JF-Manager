"""The DJF annual report is a module the organisation can switch off, e.g. a sports club."""

from dynamic_preferences.registries import global_preferences_registry
from rest_framework.exceptions import PermissionDenied


def annual_report_enabled() -> bool:
    return bool(global_preferences_registry.manager()["modules__annual_report_enabled"])


class AnnualReportModuleMixin:
    """Closes every endpoint of a viewset while the module is off; the stored data stays."""

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        if not annual_report_enabled():
            raise PermissionDenied("Das Modul Jahresmeldung ist ausgeschaltet.")
