"""Werkstätten: Zuständigkeit, Aufträge, Stationen und Arbeitsplanung aus den Fälligkeiten.

- Zuständig ist eine Werkstatt für die Stücke ihrer Artikel; Stücke ohne so zugeordneten Artikel gehören zur Werkstatt
  ihrer Gerätegruppe. Ein Artikel kann so z. B. die Atemluftflaschen in eine eigene Werkstatt „Flaschenfüllung“ holen.
- Stationen mit ``auto_due_days`` holen fällige Prüfungen der nächsten N Tage automatisch als Auftrag herein
  (Arbeitsplanung, ``planned_for`` = Fälligkeit - Grundlage für einen späteren Werkstattkalender). Ist die Prüfung
  erfasst, schließt der Auftrag von selbst.
- Wer einen Auftrag auf eine Station legt, setzt den Status des Stücks, wenn die Station einen vorgibt (z. B. „In der
  Werkstatt“) - der Status geht wie jede Änderung am Stück nach MPF.
"""

from datetime import date, timedelta

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from equipment.models import Asset, InspectionSchedule, WorkOrder, Workshop

DONE_VISIBLE_DAYS = 14


def responsible_q(workshop):
    """Q für die Stücke, für die die Werkstatt zuständig ist."""
    article_ids = list(workshop.articles.values_list("pk", flat=True))
    claimed = Workshop.articles.through.objects.values_list("article_id", flat=True)
    by_group = Q(group__in=workshop.groups.all()) & (Q(article__isnull=True) | ~Q(article_id__in=claimed))
    return Q(article_id__in=article_ids) | by_group if article_ids else by_group


def workshop_for(asset):
    if asset.article_id:
        shop = Workshop.objects.filter(articles=asset.article_id).order_by("sort_order", "pk").first()
        if shop:
            return shop
    return Workshop.objects.filter(groups=asset.group_id).order_by("sort_order", "pk").first()


def first_station(workshop):
    return workshop.stations.order_by("sort_order", "pk").first()


def _apply_status(order):
    status = order.station.asset_status
    asset = order.asset
    if status and asset.status != Asset.Status.RETIRED and asset.status != status:
        asset.status = status
        asset.save(update_fields=["status", "updated_at"])


@transaction.atomic
def open_order(asset, workshop=None, *, source=WorkOrder.Source.MANUAL, title="", station=None, user=None, notes=""):
    """Auftrag anlegen (oder den offenen Auftrag des Stücks in dieser Werkstatt zurückgeben)."""
    workshop = workshop or workshop_for(asset)
    if workshop is None:
        return None
    station = station or first_station(workshop)
    if station is None:
        return None
    existing = WorkOrder.objects.filter(workshop=workshop, asset=asset, closed_at__isnull=True).first()
    if existing:
        # Angenommen/gebracht heißt: das Stück liegt jetzt physisch hier - ein geplanter Auftrag (z. B. fällige
        # Prüfung) rückt in die Station, statt dass die Annahme scheinbar nichts tut.
        if source == WorkOrder.Source.RETURN and existing.station_id != station.pk:
            if title and title not in existing.title:
                existing.notes = "\n".join(filter(None, [existing.notes, title]))[:2000]
            move(existing, station)
        return existing
    order = WorkOrder.objects.create(
        workshop=workshop, station=station, asset=asset, source=source, title=title[:120], notes=notes, created_by=user
    )
    _apply_status(order)
    return order


@transaction.atomic
def move(order, station, position=None):
    if station.workshop_id != order.workshop_id:
        raise ValueError("Station gehört zu einer anderen Werkstatt.")
    order.station = station
    order.moved_at = timezone.now()
    order.closed_at = timezone.now() if station.is_done else None
    if position is not None:
        order.position = position
    order.save()
    _apply_status(order)
    return order


def done_station(workshop):
    return workshop.stations.filter(is_done=True).order_by("sort_order", "pk").first()


def finish(order):
    """Auftrag erledigt: in die Fertig-Station der Werkstatt (dort sichtbar), sonst nur schließen."""
    station = done_station(order.workshop)
    if station is not None:
        move(order, station)
    else:
        order.closed_at = timezone.now()
        order.save(update_fields=["closed_at"])


def after_inspection(inspection):
    """Prüfung erfasst → passende offene Aufträge des Stücks erledigen.

    Fälligkeitsaufträge, wenn die Prüfart passt; Annahme-, Mangel- und Hand-Aufträge bei jeder bestandenen Prüfung
    (das Stück ist durchgesehen). Nicht bestanden: Auftrag bleibt offen.
    """
    from .models import AssetInspection

    if inspection.result != AssetInspection.Result.PASSED:
        return 0
    done = 0
    for order in WorkOrder.objects.filter(asset_id=inspection.asset_id, closed_at__isnull=True).select_related(
        "workshop", "station"
    ):
        if order.station.is_done:
            continue
        if (
            order.source == WorkOrder.Source.DUE
            and (order.inspection_code or "").casefold() != (inspection.code or "").casefold()
        ):
            continue
        finish(order)
        done += 1
    return done


def sync_due(workshop, today=None):
    """Fällige Prüfungen als Aufträge einplanen und erledigte schließen; gibt (neu, geschlossen) zurück."""
    today = today or date.today()
    stations = [s for s in workshop.stations.all() if s.auto_due_days is not None]
    created = closed = 0
    # Erledigt: die Fälligkeit liegt jetzt später (Prüfung erfasst) oder gibt es nicht mehr
    for order in WorkOrder.objects.filter(workshop=workshop, source=WorkOrder.Source.DUE, closed_at__isnull=True):
        schedule = InspectionSchedule.objects.filter(
            asset_id=order.asset_id, code__iexact=order.inspection_code
        ).first()
        if schedule is None or (order.planned_for and schedule.due_date > order.planned_for):
            finish(order)  # in „Fertig“ sichtbar statt einfach zu verschwinden
            closed += 1
    if not stations:
        return created, closed
    station = min(stations, key=lambda s: (s.sort_order, s.pk))
    horizon = today + timedelta(days=station.auto_due_days)
    assets = Asset.objects.filter(responsible_q(workshop)).exclude(status=Asset.Status.RETIRED)
    open_assets = set(
        WorkOrder.objects.filter(workshop=workshop, closed_at__isnull=True).values_list("asset_id", flat=True)
    )
    schedules = InspectionSchedule.objects.filter(asset__in=assets, due_date__lte=horizon).select_related("asset")
    for schedule in schedules.order_by("due_date"):
        if schedule.asset_id in open_assets:
            continue
        WorkOrder.objects.create(
            workshop=workshop,
            station=station,
            asset=schedule.asset,
            source=WorkOrder.Source.DUE,
            title=(schedule.title or schedule.code)[:120],
            inspection_code=schedule.code,
            planned_for=schedule.due_date,
        )
        open_assets.add(schedule.asset_id)
        created += 1
    return created, closed


def board(workshop, visible_assets, today=None):
    """Stationen mit ihren Aufträgen (offen; in Erledigt-Stationen die der letzten Tage)."""
    today = today or date.today()
    since = timezone.now() - timedelta(days=DONE_VISIBLE_DAYS)
    orders = (
        WorkOrder.objects.filter(workshop=workshop, asset__in=visible_assets)
        .filter(Q(closed_at__isnull=True) | Q(closed_at__gte=since, station__is_done=True))
        .select_related("asset", "asset__group", "asset__member", "asset__vehicle", "station")
    )
    by_station = {}
    for order in orders:
        by_station.setdefault(order.station_id, []).append(order)
    return [
        {"station": station, "orders": sorted(by_station.get(station.pk, []), key=_order_key)}
        for station in workshop.stations.order_by("sort_order", "pk")
    ]


def _order_key(order):
    return (order.planned_for or date.max, order.position, order.created_at)


def station_counts(workshop, visible_assets, today=None):
    today = today or date.today()
    rows = WorkOrder.objects.filter(workshop=workshop, asset__in=visible_assets, closed_at__isnull=True)
    result = {}
    for station_id, planned in rows.values_list("station_id", "planned_for"):
        entry = result.setdefault(station_id, {"open": 0, "overdue": 0})
        entry["open"] += 1
        if planned and planned < today:
            entry["overdue"] += 1
    return result
