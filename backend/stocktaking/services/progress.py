"""Read models for the counting screens: progress per area and per article."""

from collections import defaultdict
from datetime import timedelta

from django.db.models import Q
from django.utils import timezone

from inventory.api.access import department_material_q
from inventory.models import Item, Stock
from stocktaking.models import StockCount

from .booking import blockers
from .positions import Reveal, build_positions

ACTIVE_FOR = timedelta(minutes=5)


def _activity(lines):
    """Who counted last and whether that was just now."""
    latest = max((line for line in lines if line.counted_at), key=lambda line: line.counted_at, default=None)
    if latest is None:
        return None
    return {
        "by": str(latest.counted_by) if latest.counted_by else None,
        "at": latest.counted_at,
        "active": timezone.now() - latest.counted_at < ACTIVE_FOR,
    }


def overview(count: StockCount, *, can_book: bool) -> dict:
    positions = build_positions(count)
    reveal = Reveal(count)
    by_location = defaultdict(list)
    for position in positions:
        by_location[position.location.pk].append(position)
    lines_by_location = defaultdict(list)
    for line in count.lines.select_related("counted_by"):
        lines_by_location[line.location_id].append(line)

    def deviations(items):
        return sum(1 for p in items if reveal(p) and p.difference)

    areas = []
    for area in count.areas.select_related("location", "location__parent", "assigned_to").order_by(
        "location__parent__name", "location__name"
    ):
        items = by_location.get(area.location_id, [])
        areas.append(
            {
                "id": area.pk,
                "location": area.location_id,
                "location_name": area.location.name,
                "parent_name": area.location.parent.name if area.location.parent_id else None,
                "assigned_to": area.assigned_to_id,
                "assigned_to_name": str(area.assigned_to) if area.assigned_to else None,
                "completed_at": area.completed_at,
                "positions": len(items),
                "counted": sum(1 for p in items if p.counted is not None),
                "deviations": deviations(items),
                "activity": _activity(lines_by_location.get(area.location_id, [])),
            }
        )

    summary = {
        "positions": len(positions),
        "counted": sum(1 for p in positions if p.counted is not None),
        "deviations": deviations(positions),
        "recount": sum(1 for p in positions if p.line and p.line.review_status == p.line.ReviewStatus.RECOUNT),
        "locations": len(areas),
    }
    if can_book:
        deviating = [p for p in positions if p.difference]
        summary.update(
            {
                "matching": sum(1 for p in positions if p.difference == 0),
                "all_deviations": len(deviating),
                "unresolved": sum(1 for p in deviating if not p.line.resolution),
                "shortage": sum(p.difference for p in deviating if p.difference < 0),
                "surplus": sum(p.difference for p in deviating if p.difference > 0),
                "blockers": blockers(count, positions),
            }
        )
    return {"summary": summary, "areas": areas}


def articles(count: StockCount, *, search: str = "") -> list[dict]:
    """Articles of the department with their counting progress across all locations."""
    location_ids = list(count.areas.values_list("location_id", flat=True))
    items = Item.objects.filter(department_id=count.department_id).select_related("category")
    if search:
        items = items.filter(Q(name__icontains=search) | Q(category__name__icontains=search))
    items = list(items.prefetch_related("variants").order_by("category__name", "name"))
    progress = {article.item_id: article for article in count.articles.select_related("assigned_to")}
    stock_locations = defaultdict(set)
    stock_rows = Stock.objects.filter(
        department_material_q(count.department_id), location_id__in=location_ids, quantity__gt=0
    )
    for row in stock_rows.values("location_id", "item_id", "item_variant__parent_item_id"):
        stock_locations[row["item_id"] or row["item_variant__parent_item_id"]].add(row["location_id"])
    counted_sizes = defaultdict(set)
    lines_by_article = defaultdict(list)
    for line in count.lines.select_related("counted_by", "item_variant"):
        article_id = line.item_id or line.item_variant.parent_item_id
        lines_by_article[article_id].append(line)
        if line.counted_quantity is not None:
            counted_sizes[article_id].add(line.item_variant_id or 0)

    result = []
    for item in items:
        sizes = len(item.variants.all()) if item.is_variant_parent else 1
        article = progress.get(item.pk)
        result.append(
            {
                "item": item.pk,
                "name": item.name or str(item),
                "category_name": item.category.name if item.category_id else "",
                "is_variant_parent": item.is_variant_parent,
                "sizes": sizes,
                "sizes_counted": len(counted_sizes.get(item.pk, ())),
                "locations": len(stock_locations.get(item.pk, ())),
                "assigned_to": article.assigned_to_id if article else None,
                "assigned_to_name": str(article.assigned_to) if article and article.assigned_to else None,
                "completed_at": article.completed_at if article else None,
                "activity": _activity(lines_by_article.get(item.pk, [])),
            }
        )
    return result
