from rest_framework.permissions import BasePermission

from portal.access import is_portal_account


class SearchPermission(BasePermission):
    """Signed-in staff accounts.

    There is no model right for the search itself: each data type is checked
    against the permissions of its own list (``SearchAccess.visible``). The
    usual ``DepartmentRoleModelPermissions`` would read POST as "add".
    """

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated) and not is_portal_account(user)
