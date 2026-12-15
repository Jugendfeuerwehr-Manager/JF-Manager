"""Starting a count and recording what the helpers count."""

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone

from inventory.api.access import usable_locations_q
from inventory.models import Item, ItemVariant, StorageLocation
from stocktaking.models import (
    StockCount,
    StockCountArea,
    StockCountArticle,
    StockCountLine,
    StockCountOperation,
)

from .positions import build_positions


def countable_locations(department_id):
    """Where a department keeps its material: own, central and shared storage locations.

    Personal locations of members are never counted.
    """
    return StorageLocation.objects.filter(usable_locations_q(department_id)).distinct()


def countable_items(count: StockCount):
    return Item.objects.filter(department_id=count.department_id)


def start_count(*, department_id, title, by, blind=True, location_ids=None, note=""):
    if StockCount.objects.filter(department_id=department_id, status=StockCount.Status.OPEN).exists():
        raise ValidationError("Für diese Abteilung läuft bereits eine Inventur.")
    locations = countable_locations(department_id)
    if location_ids:
        chosen = list(locations.filter(pk__in=location_ids))
        if len(chosen) != len(set(location_ids)):
            raise ValidationError(
                "Zählbar sind eigene, zentrale und freigegebene Lagerorte, keine persönlichen Lagerorte von Mitgliedern."
            )
        scope = {location.pk: location for location in chosen}
        usable = set(locations.values_list("pk", flat=True))
        for location in chosen:
            for child in location.get_children_recursive():
                if child.pk in usable:
                    scope[child.pk] = child
        locations = list(scope.values())
    else:
        locations = list(locations)
    if not locations:
        raise ValidationError("Diese Abteilung hat keinen Lagerort, der gezählt werden kann.")

    with transaction.atomic():
        try:
            count = StockCount.objects.create(
                department_id=department_id, title=title.strip(), blind=blind, note=note, created_by=by
            )
        except IntegrityError as exc:
            raise ValidationError("Für diese Abteilung läuft bereits eine Inventur.") from exc
        StockCountArea.objects.bulk_create(StockCountArea(count=count, location=location) for location in locations)
    return count


def _require_open(count: StockCount):
    if not count.is_open:
        raise ValidationError("Diese Inventur ist abgeschlossen.")


def resolve_target(count: StockCount, *, location_id, item_id=None, item_variant_id=None):
    """Validate and load the location and article of a counting step."""
    if not count.areas.filter(location_id=location_id).exists():
        raise ValidationError("Dieser Lagerort gehört nicht zur Inventur.")
    if (item_id is None) == (item_variant_id is None):
        raise ValidationError("Entweder Artikel oder Größe angeben.")
    if item_variant_id is not None:
        variant = (
            ItemVariant.objects.select_related("parent_item")
            .filter(pk=item_variant_id, parent_item__department_id=count.department_id)
            .first()
        )
        if variant is None:
            raise ValidationError("Diese Größe gehört nicht zum Material der Abteilung.")
        return None, variant
    item = countable_items(count).filter(pk=item_id).first()
    if item is None:
        raise ValidationError("Dieser Artikel gehört nicht zum Material der Abteilung.")
    if item.is_variant_parent:
        raise ValidationError("Bei Artikeln mit Größen wird je Größe gezählt.")
    return item, None


def record(
    count: StockCount, *, location_id, by, item_id=None, item_variant_id=None, delta=None, quantity=None, key=""
):
    """Add ``delta`` to a line or set it to ``quantity``. A repeated ``key`` is applied once."""
    _require_open(count)
    if (delta is None) == (quantity is None):
        raise ValidationError("Entweder eine Änderung oder eine Menge angeben.")
    if quantity is not None and quantity < 0:
        raise ValidationError("Die Menge darf nicht negativ sein.")
    if key:
        done = StockCountOperation.objects.filter(count=count, key=key).select_related("line").first()
        if done is not None:
            return done.line
    item, variant = resolve_target(count, location_id=location_id, item_id=item_id, item_variant_id=item_variant_id)

    with transaction.atomic():
        identity = {"count": count, "location_id": location_id, "item": item, "item_variant": variant}
        try:
            with transaction.atomic():
                line, _created = StockCountLine.objects.get_or_create(**identity)
        except IntegrityError:
            line = StockCountLine.objects.get(**identity)
        line = StockCountLine.objects.select_for_update().get(pk=line.pk)
        current = line.counted_quantity or 0
        line.counted_quantity = quantity if quantity is not None else max(0, current + delta)
        line.counted_at = timezone.now()
        line.counted_by = by
        if line.review_status == StockCountLine.ReviewStatus.RECOUNT:
            line.review_status = StockCountLine.ReviewStatus.OPEN
        line.save()
        if key:
            try:
                with transaction.atomic():
                    StockCountOperation.objects.create(count=count, key=key, line=line)
            except IntegrityError:
                # A parallel replay of the same step won; undo ours by returning its result.
                transaction.set_rollback(True)
                return StockCountOperation.objects.get(count=count, key=key).line
    return line


def _write_zero_lines(count: StockCount, positions, by):
    moment = timezone.now()
    for position in positions:
        if position.counted is not None:
            continue
        StockCountLine.objects.update_or_create(
            count=count,
            location=position.location,
            item=position.item,
            item_variant=position.item_variant,
            defaults={"counted_quantity": 0, "counted_at": moment, "counted_by": by},
        )


def complete_area(area: StockCountArea, *, by):
    """Close an area: whatever was not counted is not there."""
    _require_open(area.count)
    with transaction.atomic():
        _write_zero_lines(area.count, build_positions(area.count, location_id=area.location_id), by)
        area.completed_at = timezone.now()
        area.completed_by = by
        area.save(update_fields=["completed_at", "completed_by"])
    return area


def article_progress(count: StockCount, item: Item):
    article, _created = StockCountArticle.objects.get_or_create(count=count, item=item)
    return article


def complete_article(count: StockCount, item: Item, *, by):
    """Close an article in every location of the count."""
    _require_open(count)
    with transaction.atomic():
        _write_zero_lines(count, build_positions(count, item_id=item.pk), by)
        article = article_progress(count, item)
        article.completed_at = timezone.now()
        article.completed_by = by
        article.save(update_fields=["completed_at", "completed_by"])
    return article


def reopen(progress, *, by):
    """Count an area or article again after it was completed (e.g. recount everything)."""
    _require_open(progress.count)
    progress.completed_at = None
    progress.completed_by = None
    progress.save(update_fields=["completed_at", "completed_by"])
    return progress


def assign(progress, *, user):
    """Take over (``user``) or release (``None``) an area or article."""
    _require_open(progress.count)
    progress.assigned_to = user
    progress.save(update_fields=["assigned_to"])
    return progress


def set_review_status(line: StockCountLine, status: str):
    _require_open(line.count)
    if status not in StockCountLine.ReviewStatus.values:
        raise ValidationError("Unbekannter Prüfstatus.")
    line.review_status = status
    line.save(update_fields=["review_status"])
    return line


def lines_for_article(count: StockCount, item_id):
    return count.lines.filter(Q(item_id=item_id) | Q(item_variant__parent_item_id=item_id))
