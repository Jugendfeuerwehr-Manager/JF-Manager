"""Review and book a count.

Booking posts real movements where the reason is known (discard, missing
issue to a member, misplaced stock) and one ``ADJUST`` correction for
whatever difference remains, so every location ends at its counted quantity.
"""

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from inventory.api.access import department_material_q
from inventory.models import Stock, StorageLocation, Transaction
from members.models import Member
from stocktaking.models import StockCount, StockCountBooking, StockCountLine

from .counting import _require_open, countable_locations
from .positions import build_positions, scope_location_ids

Resolution = StockCountLine.Resolution
DISCARD_REASONS = {code for code, _label in Transaction.DISCARD_REASONS}


def resolve(line: StockCountLine, *, by, resolution, discard_reason="", member_id=None, location_id=None, note=""):
    """Record why a position deviates and how booking should treat it."""
    count = line.count
    _require_open(count)
    if resolution not in Resolution.values:
        raise ValidationError("Unbekannte Klärung.")
    line.resolution = resolution
    line.discard_reason = ""
    line.resolution_member = None
    line.resolution_location = None
    line.resolution_note = (note or "").strip()[:500]
    line.resolved_by = by if resolution else None

    if resolution == Resolution.DISCARD:
        if discard_reason not in DISCARD_REASONS:
            raise ValidationError("Bitte einen Aussortierungsgrund wählen.")
        line.discard_reason = discard_reason
    if resolution == Resolution.LOAN:
        member = Member.objects.filter(pk=member_id).first() if member_id else None
        if member is None:
            raise ValidationError("Bitte das Mitglied wählen, das die Teile bekommen hat.")
        if count.department_id is not None and not member.departments.filter(pk=count.department_id).exists():
            raise ValidationError("Das Mitglied gehört nicht zu dieser Abteilung.")
        line.resolution_member = member
    if resolution == Resolution.MOVE:
        location = countable_locations(count.department_id).filter(pk=location_id).first() if location_id else None
        if location is None or location.pk == line.location_id:
            raise ValidationError("Bitte den anderen Lagerort wählen.")
        line.resolution_location = location
    line.save()
    return line


def blockers(count: StockCount, positions) -> list[str]:
    problems = []
    uncounted = [p for p in positions if p.counted is None]
    if uncounted:
        problems.append(f"{len(uncounted)} Position(en) sind noch nicht gezählt.")
    recount = [p for p in positions if p.line and p.line.review_status == StockCountLine.ReviewStatus.RECOUNT]
    if recount:
        problems.append(f"{len(recount)} Position(en) sollen nachgezählt werden.")
    unresolved = [p for p in positions if p.difference and not (p.line and p.line.resolution)]
    if unresolved:
        problems.append(f"{len(unresolved)} Abweichung(en) haben noch keinen Grund.")
    for position in positions:
        if not position.difference or position.line is None:
            continue
        resolution = position.line.resolution
        if resolution in (Resolution.DISCARD, Resolution.LOAN) and position.difference > 0:
            problems.append(f"{_label(position)}: Mehrbestand kann nicht ausgesondert oder ausgegeben werden.")
    return problems


def _label(position) -> str:
    article = str(position.item_variant or position.item)
    return f"{article} in {position.location.name}"


def _member_location(member: Member) -> StorageLocation:
    location = StorageLocation.objects.filter(member=member, is_member=True).first()
    if location is not None:
        return location
    return StorageLocation.objects.create(
        name=f"{member.name} {member.lastname}",
        is_member=True,
        member=member,
        department=member.departments.first(),
    )


def book(count: StockCount, *, by):
    """Post the movements of a reviewed count and close it."""
    with transaction.atomic():
        count = StockCount.objects.select_for_update().get(pk=count.pk)
        _require_open(count)
        positions = build_positions(count)
        problems = blockers(count, positions)
        if problems:
            raise ValidationError(problems)

        # Targets are fixed before posting anything: counted plus what moved since counting.
        targets = {p.key: p.current + p.difference for p in positions}
        prefix = f"Inventur „{count.title}“ (#{count.pk})"

        def post(line, **fields):
            movement = Transaction(user=by, **fields)
            movement.save()
            StockCountBooking.objects.create(count=count, line=line, transaction=movement)

        moved = {}
        identity = lambda p: {"item": p.item, "item_variant": p.item_variant}  # noqa: E731
        for position in positions:
            line, difference = position.line, position.difference
            if not difference:
                continue
            quantity = abs(difference)
            note = f"{prefix}: {line.resolution_note}".rstrip(": ") if line.resolution_note else prefix
            if line.resolution == Resolution.DISCARD:
                post(
                    line,
                    transaction_type="DISCARD",
                    discard_reason=line.discard_reason,
                    source=position.location,
                    quantity=quantity,
                    note=note,
                    **identity(position),
                )
            elif line.resolution == Resolution.LOAN:
                post(
                    line,
                    transaction_type="LOAN",
                    source=position.location,
                    target=_member_location(line.resolution_member),
                    quantity=quantity,
                    note=note,
                    **identity(position),
                )
            elif line.resolution == Resolution.MOVE:
                source, target = position.location, line.resolution_location
                if difference > 0:
                    source, target = target, source
                # Both sides of a misplacement may name each other; the move is posted once.
                route = (position.key[1], position.key[2], source.pk, target.pk)
                quantity -= min(quantity, moved.get(route, 0))
                moved[route] = moved.get(route, 0) + abs(difference)
                if quantity:
                    post(
                        line,
                        transaction_type="MOVE",
                        source=source,
                        target=target,
                        quantity=quantity,
                        note=note,
                        **identity(position),
                    )

        # Whatever is still off becomes one correction per position.
        stock_now = {
            (row.location_id, row.item_id, row.item_variant_id): row.quantity
            for row in Stock.objects.filter(
                department_material_q(count.department_id), location_id__in=scope_location_ids(count)
            )
        }
        for position in positions:
            correction = targets[position.key] - stock_now.get(position.key, 0)
            if correction:
                line = position.line
                post(
                    line,
                    transaction_type="ADJUST",
                    source=position.location if correction < 0 else None,
                    target=position.location if correction > 0 else None,
                    quantity=abs(correction),
                    note=f"{prefix}: {line.get_resolution_display() if line.resolution else 'Inventurdifferenz'}",
                    **identity(position),
                )
            position.line.booked_expected = position.expected
            position.line.booked_difference = position.difference
            position.line.save(update_fields=["booked_expected", "booked_difference"])

        count.status = StockCount.Status.BOOKED
        count.closed_at = timezone.now()
        count.closed_by = by
        count.save(update_fields=["status", "closed_at", "closed_by"])
    return count


def cancel(count: StockCount, *, by):
    _require_open(count)
    count.status = StockCount.Status.CANCELLED
    count.closed_at = timezone.now()
    count.closed_by = by
    count.save(update_fields=["status", "closed_at", "closed_by"])
    return count


@transaction.atomic
def delete(count: StockCount) -> None:
    """Remove a count that never changed stock, e.g. one started by mistake or abandoned.

    A booked count stays: it is the record behind its corrections.
    """
    count = StockCount.objects.select_for_update().get(pk=count.pk)
    if count.status == StockCount.Status.BOOKED or count.bookings.exists():
        raise ValidationError("Eine gebuchte Inventur bleibt als Nachweis erhalten und kann nicht gelöscht werden.")
    count.delete()
