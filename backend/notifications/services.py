"""Durable outbox: requests only enqueue; the worker performs network I/O."""

import json
import logging
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from settings_manager.push_configuration import effective_push

from .models import PushDelivery, PushSubscription
from .push_text import service_push_text
from .validation import validate_endpoint

logger = logging.getLogger(__name__)
MAX_REMINDER_TTL = 12 * 3600
MAX_DEVICES = 10
INBOX_PUSH = frozenset({"requests", "participation"})


def make_room_for_device(user):
    """Drop the user's oldest devices: reinstalled apps leave rows behind that nobody can remove (#101)."""
    devices = PushSubscription.objects.filter(user=user).order_by("-created_at", "-pk")
    outdated = list(devices.values_list("pk", flat=True)[MAX_DEVICES - 1 :])
    PushSubscription.objects.filter(pk__in=outdated).delete()


def forget_device(user, endpoint):
    """End the push subscription of a device whose user signs out."""
    if not user.is_authenticated or not isinstance(endpoint, str) or not endpoint:
        return
    PushSubscription.objects.filter(user=user, endpoint=endpoint).delete()


def can_read(user, obj, permission):
    if not user.is_active:
        return False
    if getattr(obj, "restricted", False):
        from training.visibility import can_see_service

        if not can_see_service(user, obj):  # hidden service (issue #57), also from superior readers
            return False
    if user.is_superuser or user.is_staff or user.has_perm("departments.can_access_all_departments"):
        return True
    if obj.department_id is None:
        return False
    roles = user.department_roles.filter(department_id=obj.department_id)
    if not roles.exists():
        return False
    app_label, codename = permission.split(".")
    return (
        user.has_perm(permission)
        or roles.filter(
            groups__permissions__codename=codename, groups__permissions__content_type__app_label=app_label
        ).exists()
    )


def event_object(kind, object_id):
    if kind == "services":
        from servicebook.models import Service

        return Service.objects.filter(pk=object_id).first(), "servicebook.view_service"
    from orders.models import Order

    return Order.objects.filter(pk=object_id).first(), "orders.view_order"


def _told_otherwise(service):
    """Accounts that get their own push about this service, so "Dienst angelegt" would be a second one."""
    from participation.audience import asked_ids

    session = service.training_session
    if session is None or session.status != session.Status.PUBLISHED or service.start <= timezone.now():
        return set()
    return asked_ids(session)


def enqueue_event(kind, object_id, *, asked_are_told=False):
    if not effective_push()["enabled"]:
        return
    obj, permission = event_object(kind, object_id)
    if not obj:
        return
    told = _told_otherwise(obj) if kind == "services" and asked_are_told else set()

    def wants(user):
        from .dispatch import wants as wants_kind

        return wants_kind(user, "staff_invited", "push")

    for subscription in PushSubscription.objects.filter(**{kind: True}, user__is_active=True).select_related("user"):
        if subscription.user_id in told and subscription.participation and wants(subscription.user):
            continue
        if can_read(subscription.user, obj, permission):
            # Coalesce rapid edits of the same object for this device.
            PushDelivery.objects.get_or_create(subscription=subscription, kind=kind, object_id=object_id)


def _ttl(item):
    """Seconds the push provider keeps the message for a device that is offline."""
    if item is None or item.push_expires_at is None:
        return 3600
    left = int((item.push_expires_at - timezone.now()).total_seconds())
    return min(max(left, 60), MAX_REMINDER_TTL)


def deliver_pending(limit=100):
    config = effective_push(include_secret=True)
    if not config["enabled"]:
        return 0
    from pywebpush import WebPushException, webpush

    from .inbox import badge_count

    processed = 0
    ids = list(
        PushDelivery.objects.filter(available_at__lte=timezone.now())
        .order_by("pk")
        .values_list("pk", flat=True)[:limit]
    )
    for delivery_id in ids:
        with transaction.atomic():
            delivery = (
                PushDelivery.objects.select_for_update()
                .filter(pk=delivery_id, available_at__lte=timezone.now())
                .first()
            )
            if not delivery:
                continue
            # Lease prevents two workers sending the same item concurrently.
            delivery.available_at = timezone.now() + timedelta(minutes=5)
            delivery.attempts += 1
            delivery.save(update_fields=["available_at", "attempts"])
        subscription = PushSubscription.objects.select_related("user").filter(pk=delivery.subscription_id).first()
        if not subscription:
            continue
        allowed = subscription.user.is_active
        item = obj = None
        if delivery.kind in INBOX_PUSH:
            # NOTIF-01.5: the device owner must still be a recipient who may see the entry.
            from .inbox import may_see
            from .models import InboxItem

            item = InboxItem.objects.filter(pk=delivery.object_id, recipients__user=subscription.user).first()
            allowed = (
                allowed
                and getattr(subscription, delivery.kind)
                and item is not None
                and may_see(subscription.user, item)
            )
        elif delivery.kind != "test":
            obj, permission = event_object(delivery.kind, delivery.object_id)
            allowed = (
                allowed
                and getattr(subscription, delivery.kind)
                and obj is not None
                and can_read(subscription.user, obj, permission)
            )
        if not allowed or delivery.created_at < timezone.now() - timedelta(days=1):
            delivery.delete()
            continue
        payload = {
            "title": "JF-Manager",
            # Lock screens show no names (4.9.1, NOTIF-03).
            "body": (item.push_text if item is not None else "")
            or {
                "services": service_push_text(obj) if delivery.kind == "services" else "",
                "orders": "Es gibt Neuigkeiten zu einer Bestellung.",
                "requests": "Es gibt einen neuen Antrag zur Prüfung.",
                "participation": "Es gibt Neuigkeiten zu einem Termin.",
                "test": "Push-Mitteilungen sind auf diesem Gerät eingerichtet.",
            }[delivery.kind],
            "url": (item.link if item is not None and item.link else None)
            or {
                "services": f"/servicebook/{delivery.object_id}",
                "orders": "/orders",
                "requests": "/eingang",
                "participation": "/portal" if subscription.user.is_portal_account else "/eingang",
                "test": "/profile",
            }[delivery.kind],
            "tag": f"jf-{delivery.kind}-{delivery.object_id}",
            # Number on the app icon (service worker); a bare count, no content.
            "badge": badge_count(subscription.user),
        }
        try:
            validate_endpoint(subscription.endpoint)
            webpush(
                subscription_info={
                    "endpoint": subscription.endpoint,
                    "keys": {"p256dh": subscription.p256dh, "auth": subscription.auth},
                },
                data=json.dumps(payload),
                vapid_private_key=config["private_key"],
                vapid_claims={"sub": config["subject"]},
                ttl=_ttl(item),
                timeout=10,
            )
        except WebPushException as exc:
            status = exc.response.status_code if exc.response is not None else None
            if status in (404, 410):
                subscription.delete()
            elif delivery.attempts >= 5:
                delivery.delete()
                logger.warning("Push delivery %s abandoned after five attempts (status %s)", delivery_id, status)
            else:
                delivery.available_at = timezone.now() + timedelta(minutes=2**delivery.attempts)
                delivery.save(update_fields=["available_at"])
        except Exception:
            # Do not log endpoint/key material from provider exceptions.
            logger.warning("Push delivery %s failed", delivery_id)
            if delivery.attempts >= 5:
                delivery.delete()
        else:
            delivery.delete()
            processed += 1
    return processed
