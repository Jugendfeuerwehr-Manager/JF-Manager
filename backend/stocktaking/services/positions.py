"""Positions of a count: what was counted next to what the ledger expects.

The expected quantity of a counted line is the stock *at the moment it was
counted*. Bookings may continue during a count, so every movement after that
moment is taken out again: ``expected = current stock - net movement since``.
The same rule decides the correction when the count is booked.
"""

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime

from django.db.models import Q

from inventory.api.access import department_material_q
from inventory.models import Item, ItemVariant, Stock, StorageLocation, Transaction
from stocktaking.models import StockCount, StockCountLine

Key = tuple[int, int | None, int | None]  # (location_id, item_id, item_variant_id)


@dataclass
class Position:
    location: StorageLocation
    item: Item | None
    item_variant: ItemVariant | None
    line: StockCountLine | None
    current: int
    expected: int
    counted: int | None
    reference_time: datetime | None = None
    suggestions: list[dict] = field(default_factory=list)

    @property
    def key(self) -> Key:
        return (self.location.pk, getattr(self.item, "pk", None), getattr(self.item_variant, "pk", None))

    @property
    def article(self) -> Item:
        return self.item if self.item is not None else self.item_variant.parent_item

    @property
    def difference(self) -> int | None:
        return None if self.counted is None else self.counted - self.expected


class MovementLog:
    """Signed ledger movements per position since the start of the count."""

    def __init__(self, count: StockCount, location_ids):
        self.events: dict[Key, list[tuple[datetime, int]]] = defaultdict(list)
        movements = Transaction.objects.filter(date__gte=count.created_at).filter(
            Q(source_id__in=location_ids) | Q(target_id__in=location_ids)
        )
        location_ids = set(location_ids)
        for movement in movements.values("date", "item_id", "item_variant_id", "source_id", "target_id", "quantity"):
            identity = (movement["item_id"], movement["item_variant_id"])
            if movement["target_id"] in location_ids:
                self.events[(movement["target_id"], *identity)].append((movement["date"], movement["quantity"]))
            if movement["source_id"] in location_ids:
                self.events[(movement["source_id"], *identity)].append((movement["date"], -movement["quantity"]))

    def net_since(self, key: Key, moment: datetime | None) -> int:
        if moment is None:
            return 0
        return sum(delta for date, delta in self.events.get(key, ()) if date > moment)


def scope_location_ids(count: StockCount) -> list[int]:
    return list(count.areas.values_list("location_id", flat=True))


def _article_filter(item_id, prefix=""):
    return Q(**{f"{prefix}item_id": item_id}) | Q(**{f"{prefix}item_variant__parent_item_id": item_id})


def build_positions(count: StockCount, *, location_id=None, item_id=None) -> list[Position]:
    """All positions of the count, optionally limited to one location or one article.

    A position is a line that was counted or a stock row the ledger expects. A
    position without a count inside a completed area or article was zero when
    it was completed (completion writes zero lines), so later arrivals there
    are not positions of this count.
    """
    areas = {area.location_id: area for area in count.areas.select_related("location")}
    location_ids = [location_id] if location_id is not None else list(areas)
    location_ids = [pk for pk in location_ids if pk in areas]
    if not location_ids:
        return []
    completed_articles = dict(count.articles.filter(completed_at__isnull=False).values_list("item_id", "completed_at"))

    # Shared and central locations also hold material of other departments; only our own is counted.
    stocks = Stock.objects.filter(
        department_material_q(count.department_id),
        location_id__in=location_ids,
        quantity__gt=0,
        location__is_member=False,
    )
    lines = count.lines.filter(location_id__in=location_ids)
    if item_id is not None:
        stocks = stocks.filter(_article_filter(item_id))
        lines = lines.filter(_article_filter(item_id))
    related = ("item", "item__category", "item_variant", "item_variant__parent_item__category", "location")
    stock_by_key = {(s.location_id, s.item_id, s.item_variant_id): s for s in stocks.select_related(*related)}
    line_by_key = {
        (line.location_id, line.item_id, line.item_variant_id): line
        for line in lines.select_related(*related, "counted_by", "resolution_member", "resolution_location")
    }
    log = MovementLog(count, location_ids)

    positions = []
    for key in sorted(set(stock_by_key) | set(line_by_key), key=lambda k: (k[0], k[1] or 0, k[2] or 0)):
        stock, line = stock_by_key.get(key), line_by_key.get(key)
        source = line or stock
        current = stock.quantity if stock else 0
        if line is not None and line.counted_quantity is not None:
            moment = line.counted_at
            counted = line.counted_quantity
        else:
            article_id = source.item_id or source.item_variant.parent_item_id
            completions = [
                moment
                for moment in (areas[key[0]].completed_at, completed_articles.get(article_id))
                if moment is not None
            ]
            moment = min(completions) if completions else None
            counted = None
        expected = current - log.net_since(key, moment)
        if counted is None and expected <= 0:
            continue
        positions.append(
            Position(
                location=source.location,
                item=source.item,
                item_variant=source.item_variant,
                line=line,
                current=current,
                expected=expected,
                counted=counted,
                reference_time=moment,
            )
        )
    return positions


class Reveal:
    """Blind counts show the expected quantity only once the area or article is completed."""

    def __init__(self, count: StockCount, *, always: bool = False):
        self.always = always or not count.blind
        self.locations = set(count.areas.filter(completed_at__isnull=False).values_list("location_id", flat=True))
        self.articles = set(count.articles.filter(completed_at__isnull=False).values_list("item_id", flat=True))

    def __call__(self, position: Position) -> bool:
        if self.always:
            return True
        return position.location.pk in self.locations or position.article.pk in self.articles


def add_suggestions(count: StockCount, positions: list[Position]) -> None:
    """Hints for the review: misplaced stock and positions that deviated before."""
    by_identity = defaultdict(list)
    for position in positions:
        if position.difference:
            by_identity[(position.key[1], position.key[2])].append(position)
    for group in by_identity.values():
        for position in group:
            counterparts = [p for p in group if p is not position and (p.difference > 0) != (position.difference > 0)]
            if not counterparts:
                continue
            other = max(counterparts, key=lambda p: abs(p.difference))
            if position.difference < 0:
                text = f"Liegt vermutlich in „{other.location.name}“ (dort {other.difference:+d})."
            else:
                text = f"Fehlt in „{other.location.name}“ ({other.difference:+d}): vermutlich falsch einsortiert."
            position.suggestions.append(
                {"kind": "move", "resolution": "move", "location": other.location.pk, "text": text}
            )

    deviating = [p for p in positions if p.difference]
    if not deviating:
        return
    history = defaultdict(int)
    earlier = (
        StockCountLine.objects.filter(
            count__department_id=count.department_id,
            count__status=StockCount.Status.BOOKED,
            booked_difference__isnull=False,
        )
        .exclude(booked_difference=0)
        .exclude(count=count)
        .values_list("location_id", "item_id", "item_variant_id")
    )
    for key in earlier:
        history[key] += 1
    for position in deviating:
        times = history.get(position.key, 0)
        if times:
            position.suggestions.append(
                {
                    "kind": "history",
                    "text": f"Wich schon bei {times} früheren Inventur{'en' if times > 1 else ''} ab.",
                }
            )
