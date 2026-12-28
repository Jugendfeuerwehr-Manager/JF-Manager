"""Mounted at ``api/v1/my/``: own area of linked staff accounts (PORTAL-04.3)."""

from django.urls import path

from participation.calendar_views import CalendarSubscriptionListView, CalendarSubscriptionView
from participation.duty_views import DutyDetailView, DutyListView, DutyResponseView
from qualifications.api.viewsets.readiness import OwnEvidenceView

from .self_views import (
    OwnAbsencePreviewView,
    OwnAbsenceView,
    OwnOverviewView,
    OwnPersonView,
    OwnSessionListView,
    OwnSessionRegistrationView,
)

urlpatterns = [
    path("", OwnOverviewView.as_view(), name="own-overview"),
    path("people/<int:member_id>/", OwnPersonView.as_view(), name="own-person"),
    path("evidence/", OwnEvidenceView.as_view(), name="own-evidence"),
    path("sessions/", OwnSessionListView.as_view(), name="own-sessions"),
    path(
        "sessions/<int:session_id>/registrations/<int:member_id>/",
        OwnSessionRegistrationView.as_view(),
        name="own-session-registration",
    ),
    path("duties/", DutyListView.as_view(), name="own-duties"),
    path("duties/<int:session_id>/", DutyDetailView.as_view(), name="own-duty"),
    path("duties/<int:session_id>/response/", DutyResponseView.as_view(), name="own-duty-response"),
    path("calendar/", CalendarSubscriptionListView.as_view(), name="own-calendar"),
    path("calendar/<int:pk>/", CalendarSubscriptionView.as_view(), name="own-calendar-subscription"),
    path("absences/preview/", OwnAbsencePreviewView.as_view(), name="own-absence-preview"),
    path("absences/", OwnAbsenceView.as_view(), name="own-absences"),
]
