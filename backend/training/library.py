"""Library rules: shared material needs and search facets.

The library is shared by all departments. Material may therefore only link
central inventory items; department items are kept as free text so that no
department-owned record is referenced from shared content.
"""

from datetime import timedelta

from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone

from training.models import LibraryBlock, LibraryBlockMaterial

MATERIAL_LIMIT = 50
STALE_AFTER_DAYS = 180

# Duration buckets of the library filter: key -> (min, max) in minutes, inclusive.
DURATION_BUCKETS = {
    "short": (None, 15),
    "medium": (16, 30),
    "long": (31, 60),
    "xlong": (61, None),
}


def stale_before():
    return timezone.localdate() - timedelta(days=STALE_AFTER_DAYS)


def duration_q(buckets):
    query = Q()
    for key in buckets:
        if key not in DURATION_BUCKETS:
            continue
        low, high = DURATION_BUCKETS[key]
        part = Q()
        if low is not None:
            part &= Q(default_duration_minutes__gte=low)
        if high is not None:
            part &= Q(default_duration_minutes__lte=high)
        query |= part
    return query


def usage_q(values):
    """``unused``: never planned; ``stale``: planned, but not within STALE_AFTER_DAYS."""
    query = Q()
    if "unused" in values:
        query |= Q(usage_count=0)
    if "stale" in values:
        query |= Q(usage_count__gt=0, last_used_date__lt=stale_before())
    return query


def origin_q(values):
    query = Q()
    if "own" in values:
        query |= Q(source_instance_url="")
    if "imported" in values:
        query |= ~Q(source_instance_url="")
    return query


def shared_material(row):
    """Drop links to department items; the name stays as free text."""
    item = row.get("item")
    if item is None or item.department_id is None:
        return row
    return {**row, "item": None, "variant": None}


def replace_materials(block, rows):
    with transaction.atomic():
        block.materials.all().delete()
        LibraryBlockMaterial.objects.bulk_create(
            LibraryBlockMaterial(block=block, **shared_material(row)) for row in rows
        )


def imported_materials(rows):
    """Free-text rows from an export package; inventory ids of another installation are ignored."""
    result = []
    for row in (rows if isinstance(rows, list) else [])[:MATERIAL_LIMIT]:
        if not isinstance(row, dict):
            continue
        label = str(row.get("label") or "").strip()[:200]
        if not label:
            continue
        try:
            quantity = max(1, min(int(row.get("quantity") or 1), 100000))
        except (TypeError, ValueError):
            quantity = 1
        result.append({"item": None, "variant": None, "quantity": quantity, "label": label})
    return result


def material_rows(block):
    """Material of a library block in the shape a planned block stores."""
    return [
        {"item": row.item, "variant": row.variant, "quantity": row.quantity, "label": row.label}
        for row in block.materials.select_related("item", "variant")
    ]


def facets(filtered):
    """Counts per filter group; ``filtered(exclude)`` returns the queryset without that group's filter."""

    def plain(queryset):
        # Group on plain rows; the usage annotations cannot be grouped again.
        return LibraryBlock.objects.filter(pk__in=queryset.values("pk"))

    categories = (
        plain(filtered("category"))
        .exclude(category=None)
        .values("category")
        .annotate(count=Count("pk", distinct=True))
        .order_by()
    )
    tags = (
        plain(filtered("tag")).exclude(tags=None).values("tags").annotate(count=Count("pk", distinct=True)).order_by()
    )
    by_duration = filtered("duration")
    by_usage = filtered("usage")
    by_origin = filtered("origin")
    return {
        "total": filtered(None).count(),
        "categories": {row["category"]: row["count"] for row in categories},
        "tags": {row["tags"]: row["count"] for row in tags},
        "duration": {key: by_duration.filter(duration_q([key])).count() for key in DURATION_BUCKETS},
        "usage": {key: by_usage.filter(usage_q([key])).count() for key in ("unused", "stale")},
        "origin": {key: by_origin.filter(origin_q([key])).count() for key in ("own", "imported")},
    }
