from django.db.models import Q

from .models import Event, Member, Parent, Status

GONE_CATEGORIES = (Status.Category.LEFT, Status.Category.TRANSFERRED)


def left_before(day):
    """Members who were no longer members on ``day``: left earlier, or (without a leave date)
    in a left or transferred stage. Leaving on ``day`` itself still counts as a member that day."""
    return Q(left_at__lt=day) | Q(left_at__isnull=True, status__category__in=GONE_CATEGORIES)


def get_members_list():
    return Member.objects.all().order_by("lastname")


def get_parent_list():
    return Parent.objects.all().order_by("lastname")


def get_events_list():
    return Event.objects.all().order_by("datetime")
