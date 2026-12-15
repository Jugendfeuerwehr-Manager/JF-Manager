"""Where returned material goes when the person taking it back names no storage location."""

from django.db.models import Exists, OuterRef, Q

from inventory.models import Stock, StorageLocation, Transaction


def _storage_places():
    """Real storage locations: not personal, and not a folder that only groups personal locations."""
    groups_personal = StorageLocation.objects.filter(parent=OuterRef("pk"), is_member=True)
    return StorageLocation.objects.filter(is_member=False).exclude(Exists(groups_personal))


def return_target(member_location: StorageLocation, item=None, item_variant=None) -> StorageLocation | None:
    """Where the article was issued from, else where most of it is kept.

    The latest issue to this member names the origin. Issues booked before
    deliveries went through a storage location may have none, so the location
    holding most of the article (or of its other sizes) is the fallback.
    """
    places = _storage_places()
    loan = (
        Transaction.objects.filter(
            transaction_type="LOAN",
            target=member_location,
            item=item,
            item_variant=item_variant,
            source__in=places,
        )
        .select_related("source")
        .order_by("-date", "-id")
        .first()
    )
    if loan is not None:
        return loan.source

    article = item if item is not None else item_variant.parent_item
    same_article = Q(item=article) | Q(item_variant__parent_item=article)
    stock = (
        Stock.objects.filter(same_article, location__in=places, quantity__gt=0)
        .select_related("location")
        .order_by("-quantity", "location__name")
        .first()
    )
    return stock.location if stock is not None else None
