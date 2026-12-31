from django.urls import path, re_path

from .defaults_views import CircleDetailView, CirclesView, DefaultsDetailView, DefaultsView
from .department_calendar_views import DepartmentCalendarDetailView, DepartmentCalendarListView
from .staff_response_views import StaffResponseDetailView, StaffResponsesView
from .staff_views import (
    AssignmentPublishView,
    AssignmentView,
    AttendanceCountsView,
    MemberRegistrationView,
    NewResponsesView,
    RegistrationsSeenView,
    ResponseRequestView,
    SessionConfigView,
    SessionRegistrationsView,
)
from .template_views import (
    ApplyTemplateView,
    TemplateArchiveView,
    TemplateDetailView,
    TemplateListView,
    TemplateUnarchiveView,
    TrainingTemplateParticipationView,
)
from .views import EligibilityPreviewView, EligibilityValidateView

urlpatterns = [
    path("defaults/", DefaultsView.as_view(), name="participation-defaults"),
    re_path(r"^defaults/(?P<scope>org|[0-9]+)/$", DefaultsDetailView.as_view(), name="participation-defaults-detail"),
    path("circles/", CirclesView.as_view(), name="participation-circles"),
    path("circles/<int:pk>/", CircleDetailView.as_view(), name="participation-circle"),
    path(
        "departments/<int:department_id>/calendars/",
        DepartmentCalendarListView.as_view(),
        name="participation-department-calendars",
    ),
    path(
        "departments/<int:department_id>/calendars/<int:pk>/",
        DepartmentCalendarDetailView.as_view(),
        name="participation-department-calendar",
    ),
    path(
        "sessions/<int:session_id>/staff-responses/",
        StaffResponsesView.as_view(),
        name="participation-staff-responses",
    ),
    path(
        "sessions/<int:session_id>/staff-responses/<int:user_id>/",
        StaffResponseDetailView.as_view(),
        name="participation-staff-response",
    ),
    path("eligibility/validate/", EligibilityValidateView.as_view(), name="participation-eligibility-validate"),
    path("eligibility/preview/", EligibilityPreviewView.as_view(), name="participation-eligibility-preview"),
    path("sessions/counts/", AttendanceCountsView.as_view(), name="participation-attendance-counts"),
    path("sessions/news/", NewResponsesView.as_view(), name="participation-new-responses"),
    path(
        "sessions/<int:session_id>/registrations/seen/",
        RegistrationsSeenView.as_view(),
        name="participation-registrations-seen",
    ),
    path("sessions/<int:session_id>/config/", SessionConfigView.as_view(), name="participation-session-config"),
    path(
        "sessions/<int:session_id>/registrations/",
        SessionRegistrationsView.as_view(),
        name="participation-session-registrations",
    ),
    path(
        "sessions/<int:session_id>/registrations/<int:member_id>/",
        MemberRegistrationView.as_view(),
        name="participation-member-registration",
    ),
    path(
        "sessions/<int:session_id>/request-response/",
        ResponseRequestView.as_view(),
        name="participation-request-response",
    ),
    path("sessions/<int:session_id>/assignment/", AssignmentView.as_view(), name="participation-assignment"),
    path(
        "sessions/<int:session_id>/assignment/publish/",
        AssignmentPublishView.as_view(),
        name="participation-assignment-publish",
    ),
    path("sessions/<int:session_id>/apply-template/", ApplyTemplateView.as_view(), name="participation-apply-template"),
    path("templates/", TemplateListView.as_view(), name="participation-templates"),
    path("templates/<int:pk>/", TemplateDetailView.as_view(), name="participation-template"),
    path("templates/<int:pk>/archive/", TemplateArchiveView.as_view(), name="participation-template-archive"),
    path("templates/<int:pk>/unarchive/", TemplateUnarchiveView.as_view(), name="participation-template-unarchive"),
    path(
        "training-templates/<int:pk>/",
        TrainingTemplateParticipationView.as_view(),
        name="participation-training-template",
    ),
]
