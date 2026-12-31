"""Management of the calendar addresses of a department (see ``department_calendar``).

GET    participation/departments/<id>/calendars/       addresses of the department, never the secret part
POST   participation/departments/<id>/calendars/       {name}: new address, returned once; fresh confirmation
DELETE participation/departments/<id>/calendars/<id>/  revoke
"""

from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.exceptions import NotFound
from rest_framework.permissions import BasePermission, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from departments.models import Department
from departments.role_assignments import scoped_permission
from portal.permissions import StaffAccountRequired
from users.step_up import RecentReauthentication

from . import calendar_feed, department_calendar
from .calendar_views import SubscriptionInput, address_payload, created_response
from .service import ParticipationError
from .staff_views import error_response
from .throttles import PortalWriteThrottle


class ManagesDepartmentCalendar(BasePermission):
    """The right counts in the department of the path, whatever ``?department=`` says."""

    message = "Keine Berechtigung für die Kalender-Links dieser Abteilung."

    def has_permission(self, request, view):
        return scoped_permission(request.user, department_calendar.RIGHT, view.kwargs["department_id"])


def _payload(address):
    creator = address.created_by
    return {**address_payload(address), "created_by_name": str(creator.get_full_name() or creator) if creator else None}


class DepartmentCalendarView(APIView):
    permission_classes = [StaffAccountRequired, IsAuthenticated, ManagesDepartmentCalendar]
    throttle_classes = [PortalWriteThrottle]

    def department(self):
        return get_object_or_404(Department, pk=self.kwargs["department_id"], is_active=True)


class DepartmentCalendarListView(DepartmentCalendarView):
    def get_permissions(self):
        permissions = super().get_permissions()
        # The address works without login, so an unattended session must not be able to create one.
        return [*permissions, RecentReauthentication()] if self.request.method == "POST" else permissions

    def get(self, request, department_id):
        rows = department_calendar.addresses(self.department()).select_related("created_by")
        return Response(
            {
                "enabled": calendar_feed.feed_enabled(),
                "max": department_calendar.MAX_PER_DEPARTMENT,
                "unused_days": calendar_feed.UNUSED_DAYS,
                "subscriptions": [_payload(address) for address in rows],
            }
        )

    def post(self, request, department_id):
        data = SubscriptionInput(data=request.data)
        data.is_valid(raise_exception=True)
        try:
            address, token = department_calendar.create_address(
                self.department(), request.user, data.validated_data["name"]
            )
        except ParticipationError as error:
            return error_response(error)
        return created_response(_payload(address), token)


class DepartmentCalendarDetailView(DepartmentCalendarView):
    def delete(self, request, department_id, pk):
        if not department_calendar.revoke_address(self.department(), request.user, pk):
            raise NotFound("Kalender-Link nicht gefunden.")
        return Response(status=status.HTTP_204_NO_CONTENT)
