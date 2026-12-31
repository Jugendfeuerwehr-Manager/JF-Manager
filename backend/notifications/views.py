from django.db import IntegrityError, transaction
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

from settings_manager.push_configuration import effective_push

from .models import PushDelivery, PushSubscription
from .services import make_room_for_device
from .validation import SubscriptionSerializer


class PushThrottle(UserRateThrottle):
    rate = "30/hour"
    scope = "push"


class PushConfigView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        config = effective_push()
        return Response({"enabled": config["enabled"], "public_key": config["public_key"] if config["enabled"] else ""})


class PushSubscriptionView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [PushThrottle]

    def get_throttles(self):
        # The app reads its own state at every start; only writes count against the limit.
        return [] if self.request.method == "GET" else super().get_throttles()

    def get(self, request):
        subscription = PushSubscription.objects.filter(
            user=request.user, endpoint=request.query_params.get("endpoint")
        ).first()
        return Response(
            {
                "subscribed": bool(subscription),
                "services": subscription.services if subscription else True,
                "orders": subscription.orders if subscription else True,
                "requests": subscription.requests if subscription else True,
                "participation": subscription.participation if subscription else True,
            }
        )

    def post(self, request):
        if not effective_push()["enabled"]:
            return Response({"detail": "Push ist auf diesem Server noch nicht eingerichtet."}, status=503)
        serializer = SubscriptionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        portal = request.user.is_portal_account
        try:
            with transaction.atomic():
                subscription = PushSubscription.objects.select_for_update().filter(endpoint=data["endpoint"]).first()
                if subscription and subscription.user_id != request.user.pk:
                    return Response({"detail": "Bitte Push auf diesem Gerät neu aktivieren."}, status=409)
                if not subscription:
                    make_room_for_device(request.user)
                PushSubscription.objects.update_or_create(
                    endpoint=data["endpoint"],
                    defaults={
                        "user": request.user,
                        "p256dh": data["keys"]["p256dh"],
                        "auth": data["keys"]["auth"],
                        # Portal accounts only receive participation news (NOTIF-01.5).
                        "services": data["services"] and not portal,
                        "orders": data["orders"] and not portal,
                        "requests": data["requests"] and not portal,
                        "participation": data["participation"],
                    },
                )
        except IntegrityError:
            return Response({"detail": "Bitte Push auf diesem Gerät erneut aktivieren."}, status=409)
        return Response({"subscribed": True}, status=201)

    def delete(self, request):
        PushSubscription.objects.filter(user=request.user, endpoint=request.data.get("endpoint")).delete()
        return Response(status=204)


class PushTestView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [PushThrottle]

    def post(self, request):
        subscription = PushSubscription.objects.filter(user=request.user, endpoint=request.data.get("endpoint")).first()
        if not subscription:
            return Response({"detail": "Dieses Gerät ist nicht registriert."}, status=400)
        PushDelivery.objects.create(subscription=subscription, kind="test", object_id=request.user.pk)
        return Response({"detail": "Test-Mitteilung zum Versand vorgemerkt."}, status=202)
