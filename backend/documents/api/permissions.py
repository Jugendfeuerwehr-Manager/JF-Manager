from departments.mixins import DepartmentScopeViewSetMixin
from documents.services.context import EXPORT_RIGHTS
from jf_manager_backend.permissions import DepartmentRoleModelPermissions

VIEW_TEMPLATE = "documents.view_documenttemplate"


class DocumentTemplatePermissions(DepartmentRoleModelPermissions):
    """Model rights; generating reads a template and exports members instead of adding a template."""

    def _required_permissions(self, request, view):
        if getattr(view, "action", None) == "generate":
            return [VIEW_TEMPLATE, *EXPORT_RIGHTS]
        return super()._required_permissions(request, view)

    def has_object_permission(self, request, view, obj):
        if getattr(view, "action", None) != "generate":
            return super().has_object_permission(request, view, obj)
        # The member rights are checked per member in the view. Templates of the organisation are
        # readable with the right in any department (has_permission); generating changes nothing.
        if obj.department_id is None:
            return True
        return DepartmentScopeViewSetMixin()._has_right_in_department(request.user, VIEW_TEMPLATE, obj.department_id)
