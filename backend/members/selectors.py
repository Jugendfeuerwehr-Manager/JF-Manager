from django.db.models import Q
from django.utils import timezone

from .models import Event, Member, Parent, Status

GONE_CATEGORIES = (Status.Category.LEFT, Status.Category.TRANSFERRED)


def left_before(day):
    """Members who were no longer members on ``day``: left earlier, or (without a leave date)
    in a left or transferred stage. Leaving on ``day`` itself still counts as a member that day."""
    return Q(left_at__lt=day) | Q(left_at__isnull=True, status__category__in=GONE_CATEGORIES)


def current_members(queryset, day=None):
    """Narrow ``queryset`` to members who still belong on ``day`` (default: today).

    Statistics and counts use this; the list keeps former members, marked as such.
    Anonymized rows are former members by definition and never count."""
    day = day or timezone.localdate()
    return queryset.filter(anonymized_at__isnull=True).exclude(left_before(day))


def get_members_list():
    return Member.objects.all().order_by("lastname")


def get_parent_list():
    return Parent.objects.all().order_by("lastname")


def get_events_list():
    return Event.objects.all().order_by("datetime")
