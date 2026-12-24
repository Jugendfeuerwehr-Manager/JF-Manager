"""Calendar subscriptions (CAL-01, issue #57).

GET    my/calendar/          own subscriptions, never their addresses
POST   my/calendar/          {name}: new address, returned once; needs a fresh confirmation
DELETE my/calendar/<id>/     revoke
GET    calendar/<token>.ics  the file for calendar apps, without login (see ``calendar_feed``)
"""

import logging

from django.conf import settings
from django.http import HttpResponse
from django.urls import reverse
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.csrf import csrf_exempt
from rest_framework import serializers, status
from rest_framework.exceptions import NotFound
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import SimpleRateThrottle
from rest_framework.views import APIView

from portal.permissions import StaffAccountRequired
from users.step_up import RecentReauthentication

from . import calendar_feed
from .service import ParticipationError
from .staff_views import error_response
from .throttles import PortalWriteThrottle

logger = logging.getLogger("security.calendar")


# ----------------------------------------------------------------------------- own subscriptions
class SubscriptionInput(serializers.Serializer):
    name = serializers.CharField(max_length=60)


def _payload(subscription):
    return {
        "id": subscription.pk,
        "name": subscription.name,
        "created_at": subscription.created_at,
        "last_used_at": subscription.last_used_at,
    }


class CalendarSubscriptionListView(APIView):
    # No model right: every staff account manages its own subscriptions and nobody else's.
    permission_classes = [StaffAccountRequired, IsAuthenticated]
    throttle_classes = [PortalWriteThrottle]

    def get_permissions(self):
        permissions = super().get_permissions()
        # The address works without login, so an unattended session must not be able to create one.
        return [*permissions, RecentReauthentication()] if self.request.method == "POST" else permissions

    def get(self, request):
        own = calendar_feed.usable().filter(user=request.user)
        return Response(
            {
                "enabled": calendar_feed.feed_enabled(),
                "max": calendar_feed.MAX_PER_ACCOUNT,
                "unused_days": calendar_feed.UNUSED_DAYS,
                "subscriptions": [_payload(subscription) for subscription in own],
            }
        )

    def post(self, request):
        data = SubscriptionInput(data=request.data)
        data.is_valid(raise_exception=True)
        try:
            subscription, token = calendar_feed.create_subscription(request.user, data.validated_data["name"])
        except ParticipationError as error:
            return error_response(error)
        path = reverse("calendar-feed", kwargs={"token": token})
        response = Response(
            {**_payload(subscription), "url": f"{settings.FRONTEND_URL.rstrip('/')}{path}"},
            status=status.HTTP_201_CREATED,
        )
        response["Cache-Control"] = "no-store"
        return response


class CalendarSubscriptionView(APIView):
    permission_classes = [StaffAccountRequired, IsAuthenticated]
    throttle_classes = [PortalWriteThrottle]

    def delete(self, request, pk):
        if not calendar_feed.revoke_subscription(request.user, pk):
            raise NotFound("Kalender-Abo nicht gefunden.")
        return Response(status=status.HTTP_204_NO_CONTENT)


# ----------------------------------------------------------------------------- feed
class FeedAddressThrottle(SimpleRateThrottle):
    """Load protection per IP address; guessing 256 random bits is hopeless anyway."""

    scope, rate = "calendar_ip", "120/min"

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}


class FeedSubscriptionThrottle(SimpleRateThrottle):
    """Calendar apps ask at most every few minutes."""

    scope, rate = "calendar_feed", "60/hour"

    def __init__(self, subscription):
        super().__init__()
        self.subscription = subscription

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": self.subscription.pk}


def _answer(body, content_type="text/plain; charset=utf-8", status=200):
    response = HttpResponse(body, content_type=content_type, status=status)
    response["Cache-Control"] = "private, no-store"
    response["Referrer-Policy"] = "no-referrer"
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response


def _too_many(throttle):
    response = _answer("Zu viele Abrufe.", status=429)
    response["Retry-After"] = str(int(throttle.wait() or 60))
    return response


@method_decorator(csrf_exempt, name="dispatch")  # other methods get 405, not a CSRF page
class CalendarFeedView(View):
    """Plain Django view on purpose: no DRF authentication, no session, one file for one account."""

    http_method_names = ["get", "head"]

    def get(self, request, token):
        by_address = FeedAddressThrottle()
        if not by_address.allow_request(request, self):
            return _too_many(by_address)
        # One answer for unknown, malformed, revoked, expired, deactivated and switched off.
        subscription = calendar_feed.subscription_for(token)
        if subscription is None:
            return _answer("Nicht gefunden.", status=404)
        by_subscription = FeedSubscriptionThrottle(subscription)
        if not by_subscription.allow_request(request, self):
            return _too_many(by_subscription)
        try:
            body = calendar_feed.render_calendar(subscription.user)
        except Exception:
            # Handled here: the generic error log would contain the path and with it the address.
            logger.exception("calendar feed failed subscription=%s", subscription.pk)
            return _answer("Der Kalender ist vorübergehend nicht verfügbar.", status=503)
        if request.method == "GET":
            calendar_feed.mark_used(subscription)
        response = _answer(body, "text/calendar; charset=utf-8")
        response["Content-Disposition"] = 'inline; filename="meine-dienste.ics"'
        return response
