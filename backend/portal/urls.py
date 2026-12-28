from django.urls import include, path, re_path
from rest_framework.routers import SimpleRouter

from notifications.inbox_views import PortalNotificationReadView, PortalNotificationsView
from qualifications.api.viewsets.readiness import PortalEvidenceView

from .account_link_views import AccountLinkViewSet
from .consent_views import PortalConsentsView
from .parent_note_views import PortalParentNotesView
from .views import (
    BulkInviteView,
    ChangeRequestDecideView,
    ChangeRequestReviewListView,
    InvitationAcceptView,
    InvitationViewSet,
    PortalAccessActionView,
    PortalAccessEndingView,
    PortalAccessExtensionView,
    PortalAccessRecordsView,
    PortalAccessView,
    PortalChangeRequestsView,
    PortalChangeRequestWithdrawView,
    PortalMeView,
    PortalPersonView,
    PortalPolicyUpdateView,
    PortalPolicyView,
)

router = SimpleRouter()
router.register("invitations", InvitationViewSet, basename="portal-invitations")
router.register("account-links", AccountLinkViewSet, basename="portal-account-links")

urlpatterns = [
    path("me/", PortalMeView.as_view(), name="portal-me"),
    path("notifications/", PortalNotificationsView.as_view(), name="portal-notifications"),
    path("notifications/<int:item_id>/read/", PortalNotificationReadView.as_view(), name="portal-notification-read"),
    path("change-requests/", PortalChangeRequestsView.as_view(), name="portal-change-requests"),
    path(
        "change-requests/<int:pk>/withdraw/",
        PortalChangeRequestWithdrawView.as_view(),
        name="portal-change-request-withdraw",
    ),
    path("reviews/", ChangeRequestReviewListView.as_view(), name="portal-reviews"),
    path("reviews/<int:pk>/decide/", ChangeRequestDecideView.as_view(), name="portal-review-decide"),
    path("people/<int:member_id>/", PortalPersonView.as_view(), name="portal-person"),
    path("consents/", PortalConsentsView.as_view(), name="portal-consents"),
    path("evidence/", PortalEvidenceView.as_view(), name="portal-evidence"),
    path("feedback/", PortalParentNotesView.as_view(), name="portal-feedback"),
    path("policies/", PortalPolicyView.as_view(), name="portal-policies"),
    path("policies/org/", PortalPolicyUpdateView.as_view(), name="portal-policy-org"),
    path("policies/<int:department_id>/", PortalPolicyUpdateView.as_view(), name="portal-policy-department"),
    # Before the router: "accept" is not an invitation id.
    path("invitations/accept/", InvitationAcceptView.as_view(), name="portal-invitation-accept"),
    path("invitations/bulk/", BulkInviteView.as_view(), name="portal-invitation-bulk"),
    path("access/", PortalAccessView.as_view(), name="portal-access"),
    path("access/records/", PortalAccessRecordsView.as_view(), name="portal-access-records"),
    path("access/ending/", PortalAccessEndingView.as_view(), name="portal-access-ending"),
    path("access/extensions/", PortalAccessExtensionView.as_view(), name="portal-access-extension"),
    re_path(
        r"^access/(?P<action_name>suspend|resume|end)/$", PortalAccessActionView.as_view(), name="portal-access-action"
    ),
    path("", include(router.urls)),
]
