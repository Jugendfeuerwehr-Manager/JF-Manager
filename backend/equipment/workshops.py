"""Werkstätten: Zuständigkeit, Aufträge, Stationen und Arbeitsplanung aus den Fälligkeiten.

- Zuständig ist eine Werkstatt für die Stücke ihrer Artikel; Stücke ohne so zugeordneten Artikel gehören zur Werkstatt
  ihrer Gerätegruppe. Ein Artikel kann so z. B. die Atemluftflaschen in eine eigene Werkstatt „Flaschenfüllung“ holen.
- Stationen mit ``auto_due_days`` holen fällige Prüfungen der nächsten N Tage automatisch als Auftrag herein, je Stück
  und Prüfart einen. ``due_date`` ist die Frist, ``planned_for`` der frei wählbare Termin (anfangs gleich der Frist).
  Erledigt ist ein Prüfauftrag nur durch eine neue bestandene Prüfung, nie durch einen Datumsvergleich.
- Einsatzbereit wird ein Stück nur mit Nachweis: Prüfaufträge, gemeldete Mängel und defekte Stücke lassen sich nicht von
  Hand auf „Fertig“ legen (``release_blocker``).
- Wer einen Auftrag auf eine Station legt, setzt den Status des Stücks, wenn die Station einen vorgibt (z. B. „In der
  Werkstatt“) - der Status geht wie jede Änderung am Stück nach MPF.
"""

from datetime import date, timedelta

from django.db import transaction
from django.db.models import F, Q
from django.utils import timezone

from equipment.inspections import AFTER_USE_CODE, complete_after_use, has_inspection_type, inspector_sign
from equipment.models import (
    Asset,
    AssetInspection,
    CylinderFill,
    InspectionSchedule,
    InspectionType,
    MissingItem,
    WorkOrder,
    Workshop,
)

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


class ReleaseError(ValueError):
    """Das Stück darf nicht ohne Prüfung bzw. Reparatur als erledigt gelten."""


def first_station(workshop):
    return workshop.stations.filter(is_done=False).order_by("sort_order", "pk").first()


def _key(code):
    return (code or "").strip().casefold()


def _failed_check(asset):
    """Jüngste nicht bestandene Prüfung, auf die weder eine bestandene gleicher Prüfart noch eine Reparatur folgte."""
    failed = {}
    for entry in asset.inspections.exclude(result=AssetInspection.Result.PLANNED).order_by("date", "pk"):
        if entry.kind == InspectionType.Kind.INSPECTION:
            failed.pop(_key(entry.code), None)
            if entry.result == AssetInspection.Result.FAILED:
                failed[_key(entry.code)] = entry
        elif entry.kind == InspectionType.Kind.REPAIR and entry.result == AssetInspection.Result.PASSED:
            failed.clear()
    return next(iter(failed.values()), None)


def release_blocker(order):
    """Warum der Auftrag nicht von Hand auf „Fertig“ darf; leer = erlaubt."""
    # Ohne passende Prüfart lässt sich „Nach Einsatz prüfen“ nur von Hand bestätigen
    confirmable = order.inspection_code == AFTER_USE_CODE and not has_inspection_type(order.asset)
    if order.inspection_code and not confirmable:
        return f"Erst die Prüfung „{order.title or order.inspection_code}“ erfassen."
    if order.source == WorkOrder.Source.RECALL:
        return "Das Stück ist vom Rückruf betroffen. Erst eine Reparatur oder eine bestandene Prüfung erfassen."
    if order.source == WorkOrder.Source.DEFECT:
        return "Der Mangel ist noch offen. Erst eine Reparatur oder eine bestandene Prüfung erfassen."
    if order.asset.status == Asset.Status.DEFECT:
        return "Das Stück ist defekt. Erst eine Reparatur oder eine bestandene Prüfung erfassen."
    failed = _failed_check(order.asset)
    if failed is not None:
        return f"Die Prüfung „{failed.title or failed.code}“ wurde zuletzt nicht bestanden."
    return ""


def _apply_status(order, *, released=False):
    status = order.station.asset_status
    asset = order.asset
    if not status or asset.status in (Asset.Status.RETIRED, status):
        return
    # „Defekt“ geht nur durch Reparatur oder Prüfung weg, nicht durch eine Station
    if asset.status == Asset.Status.DEFECT and not released:
        return
    if status == Asset.Status.READY and not _may_be_ready(order, released):
        return
    asset.status = status
    asset.save(update_fields=["status", "updated_at"])


def _may_be_ready(order, released):
    if not released:
        return not release_blocker(order)
    # Liegt das Stück noch wegen Rücklauf oder Mangel in einer Werkstatt, ist es nicht einsatzbereit
    unfinished = WorkOrder.objects.filter(asset_id=order.asset_id, inspection_code="", closed_at__isnull=True)
    return not unfinished.exclude(pk=order.pk).exists() and _failed_check(order.asset) is None


def _open_match(asset, workshop, source, title):
    """Offener Auftrag, zu dem die Meldung gehört. Prüfaufträge bleiben eigenständig."""
    orders = WorkOrder.objects.filter(
        workshop=workshop, asset=asset, closed_at__isnull=True, inspection_code=""
    ).order_by("created_at", "pk")
    if source != WorkOrder.Source.RETURN:  # ein anderer Mangel ist ein eigener Auftrag
        orders = orders.filter(source=source, title=title[:120])
    return orders.first()


@transaction.atomic
def open_order(asset, workshop=None, *, source=WorkOrder.Source.MANUAL, title="", station=None, user=None, notes=""):
    """Auftrag anlegen (oder den passenden offenen Auftrag des Stücks in dieser Werkstatt zurückgeben)."""
    workshop = workshop or workshop_for(asset)
    if workshop is None:
        return None
    station = station or first_station(workshop)
    if station is None:
        return None
    if station.is_done:
        raise ReleaseError("Ein neuer Auftrag kann nicht in einer Fertig-Station beginnen.")
    existing = _open_match(asset, workshop, source, title)
    if existing:
        # Angenommen/gebracht heißt: das Stück liegt jetzt physisch hier - der offene Auftrag rückt in die Station
        if source == WorkOrder.Source.RETURN and existing.station_id != station.pk:
            if title and title not in existing.title:
                existing.notes = "\n".join(filter(None, [existing.notes, title]))[:2000]
            _place(existing, station)
        return existing
    order = WorkOrder.objects.create(
        workshop=workshop, station=station, asset=asset, source=source, title=title[:120], notes=notes, created_by=user
    )
    _apply_status(order)
    return order


@transaction.atomic
def move(order, station, position=None, user=None):
    """Von Hand verschieben. „Fertig“ und „einsatzbereit“ nur, wenn kein Nachweis fehlt."""
    if station.workshop_id != order.workshop_id:
        raise ValueError("Station gehört zu einer anderen Werkstatt.")
    releases = station.is_done or station.asset_status == Asset.Status.READY
    if releases and order.closed_at is None and (blocker := release_blocker(order)):
        raise ReleaseError(blocker)
    if station.is_done and order.inspection_code == AFTER_USE_CODE:
        complete_after_use(order.asset, timezone.localdate(), inspector_sign(user))
    return _place(order, station, position)


@transaction.atomic
def _place(order, station, position=None, *, released=False):
    order.station = station
    order.moved_at = timezone.now()
    order.closed_at = timezone.now() if station.is_done else None
    if position is not None:
        order.position = position
    order.save()
    if order.closed_at and order.source == WorkOrder.Source.MISSING:
        _found(MissingItem.objects.filter(order=order))
    _apply_status(order, released=released)
    return order


# --- Mängel, Fehlendes, Rückruf, Ersatz --------------------------------------------------------------


@transaction.atomic
def report_defect(asset, title, user=None, *, source=WorkOrder.Source.DEFECT):
    """Stück sperren und einen Auftrag in der zuständigen Werkstatt anlegen (``None`` ohne Werkstatt)."""
    if asset.status == Asset.Status.RETIRED:
        return None
    if asset.status != Asset.Status.DEFECT:
        asset.status = Asset.Status.DEFECT
        asset.status_note = title[:60]
        asset.save(update_fields=["status", "status_note", "updated_at"])
    return open_order(asset, source=source, title=title, user=user)


def report_failed_check(asset, inspection, user=None):
    """Nicht bestandene Prüfung: sperren; liegt das Stück noch nicht in der Werkstatt, entsteht ein Reparaturauftrag."""
    title = f"Nicht bestanden: {inspection.title or inspection.code}"
    if not WorkOrder.objects.filter(asset=asset, inspection_code="", closed_at__isnull=True).exists():
        report_defect(asset, title, user)
        return
    asset.status = Asset.Status.DEFECT
    asset.save(update_fields=["status", "updated_at"])


@transaction.atomic
def report_missing(vehicle, asset, user=None, note=""):
    """Stück fehlt in der Beladung: Fahrzeug gilt als unvollständig, die Werkstatt bekommt einen Auftrag."""
    item = MissingItem.objects.filter(asset=asset, resolved_at__isnull=True).first()
    if item is not None:
        return item
    order = open_order(asset, source=WorkOrder.Source.MISSING, title=f"Fehlt auf {vehicle.name}", user=user, notes=note)
    return MissingItem.objects.create(vehicle=vehicle, asset=asset, order=order, reported_by=user, note=note[:120])


def _found(items):
    return items.filter(resolved_at__isnull=True).update(resolved_at=timezone.now())


@transaction.atomic
def mark_found(vehicle, keep_missing=()):
    """Beladung kontrolliert: Was nicht mehr als fehlend gemeldet ist, ist wieder da; sein Auftrag ist erledigt."""
    items = MissingItem.objects.filter(vehicle=vehicle, resolved_at__isnull=True).exclude(asset_id__in=keep_missing)
    for item in items.select_related("order__workshop", "order__asset", "order__station"):
        if item.order_id and item.order.closed_at is None:
            finish(item.order)
        _found(MissingItem.objects.filter(pk=item.pk))


@transaction.atomic
def recall(assets, title, user=None):
    """Rückruf eines Herstellers: Stücke sperren und als Arbeitspaket einplanen; gibt die Stücke ohne Werkstatt zurück."""
    without_workshop = []
    for asset in assets:
        if report_defect(asset, title, user, source=WorkOrder.Source.RECALL) is None:
            without_workshop.append(asset)
    return without_workshop


@transaction.atomic
def set_replacement(order, replacement):
    """Ersatzstück auf den Platz des Originals legen. Original und Ersatz merken sich den Tausch am Auftrag."""
    asset = order.asset
    if order.closed_at or order.replacement_id:
        raise ReleaseError("Für diesen Auftrag gibt es schon einen Ersatz, oder er ist erledigt.")
    if asset.vehicle_id is None:
        raise ReleaseError("Das Stück liegt auf keinem Fahrzeug, ein Ersatz ist nicht nötig.")
    if replacement.pk == asset.pk or replacement.is_vehicle or replacement.status != Asset.Status.READY:
        raise ReleaseError("Als Ersatz geht nur ein anderes, einsatzbereites Stück.")
    if replacement.vehicle_id or replacement.member_id:
        raise ReleaseError("Das Ersatzstück ist schon vergeben.")
    order.replacement = replacement
    order.origin_vehicle_id, order.origin_compartment = asset.vehicle_id, asset.compartment
    order.save(update_fields=["replacement", "origin_vehicle", "origin_compartment"])
    replacement.vehicle_id, replacement.compartment = asset.vehicle_id, asset.compartment
    replacement.assigned_since = timezone.localdate()
    replacement.save(update_fields=["vehicle", "compartment", "assigned_since", "updated_at"])
    asset.vehicle, asset.compartment, asset.assigned_since = None, "", None
    asset.save(update_fields=["vehicle", "compartment", "assigned_since", "updated_at"])
    return order


@transaction.atomic
def swap_back(order):
    """Original zurück aufs Fahrzeug, Ersatz wird frei. Erst wenn das Original wieder einsatzbereit ist."""
    if order.replacement_id is None or order.swapped_back_at:
        raise ReleaseError("Hier gibt es nichts zurückzutauschen.")
    asset, replacement = order.asset, order.replacement
    if asset.status != Asset.Status.READY:
        raise ReleaseError("Das Original ist noch nicht einsatzbereit.")
    asset.vehicle_id, asset.compartment = order.origin_vehicle_id, order.origin_compartment
    asset.assigned_since = timezone.localdate()
    asset.save(update_fields=["vehicle", "compartment", "assigned_since", "updated_at"])
    if replacement.vehicle_id == order.origin_vehicle_id:
        replacement.vehicle, replacement.compartment, replacement.assigned_since = None, "", None
        replacement.save(update_fields=["vehicle", "compartment", "assigned_since", "updated_at"])
    order.swapped_back_at = timezone.now()
    order.save(update_fields=["swapped_back_at"])
    return order


def replacement_candidates(order, assets):
    """Freie, einsatzbereite Stücke der gleichen Art: gleicher Artikel, sonst gleiche Gruppe und Bezeichnung."""
    asset = order.asset
    free = assets.filter(status=Asset.Status.READY, vehicle__isnull=True, member__isnull=True).exclude(pk=asset.pk)
    if asset.article_id:
        return free.filter(article_id=asset.article_id).order_by("number", "pk")
    return free.filter(group_id=asset.group_id, name__iexact=asset.name).order_by("number", "pk")


@transaction.atomic
def record_fills(assets, user, *, pressure, visual_ok=True, notes="", filled_at=None):
    """Füllungen eintragen. Fällt eine Flasche bei der Sichtprüfung durch, wird sie gesperrt und zum Auftrag."""
    blocked = [str(asset) for asset in assets if asset.status == Asset.Status.DEFECT or asset.is_vehicle]
    if blocked:
        raise ReleaseError(f"Gesperrt und nicht zu füllen: {', '.join(blocked[:3])}.")
    fills = [
        CylinderFill.objects.create(
            asset=asset,
            pressure=pressure,
            visual_ok=visual_ok,
            notes=notes,
            filled_at=filled_at or timezone.now(),
            filled_by=inspector_sign(user),
            created_by=user,
        )
        for asset in assets
    ]
    if not visual_ok:
        for asset in assets:
            report_defect(asset, f"Sichtprüfung beim Füllen: {notes or 'nicht in Ordnung'}", user)
    return fills


def open_missing(vehicle_ids):
    """Offene Fehlmeldungen, solange das Stück noch zu diesem Fahrzeug gehört (ein Ersatz füllt die Lücke)."""
    return MissingItem.objects.filter(
        vehicle_id__in=vehicle_ids, resolved_at__isnull=True, asset__vehicle_id=F("vehicle_id")
    ).exclude(asset__status=Asset.Status.RETIRED)


def packages(orders):
    """Offene Aufträge zu Arbeitspaketen zusammenfassen, ohne eigene Tabelle.

    Rückläufe, Rückrufe und Fehlendes gehören nach Anlass zusammen (z. B. ein Einsatz), Prüfungen nach Prüfart, Artikel
    und Termin; noch nicht eingeplante bilden je Prüfart und Artikel ein Paket mit der frühesten Frist. Ein Paket kann aus einem einzigen Auftrag bestehen.
    """
    by_reason = {WorkOrder.Source.RETURN, WorkOrder.Source.RECALL, WorkOrder.Source.MISSING}
    grouped = {}
    for order in orders:
        if order.source in by_reason:
            key = (order.source, order.title, "", None)
        else:
            article = order.asset.article.name if order.asset.article_id else order.asset.name
            # Termin gleich Frist heißt: Die Werkstatt hat noch nichts eingeplant (siehe ``sync_due``)
            planned = order.planned_for if order.planned_for != order.due_date else None
            key = (order.source, order.inspection_code or order.title, article, planned)
        grouped.setdefault(key, []).append(order)
    result = []
    for (source, _reason, article, planned_for), rows in grouped.items():
        due = min((row.due_date for row in rows if row.due_date), default=None)
        result.append(
            {
                "key": "|".join(str(part or "") for part in (source, _reason, article, planned_for)),
                "source": source,
                "title": rows[0].title or rows[0].get_source_display(),
                "article": article,
                "planned_for": planned_for,
                "due_date": due,
                "inspection_code": rows[0].inspection_code,
                "orders": rows,
            }
        )
    return sorted(result, key=lambda p: (p["planned_for"] or p["due_date"] or date.max, p["title"], p["article"]))


def done_station(workshop):
    return workshop.stations.filter(is_done=True).order_by("sort_order", "pk").first()


def _close(order):
    order.closed_at = timezone.now()
    order.save(update_fields=["closed_at"])


def finish(order):
    """Auftrag mit Nachweis erledigt: in die Fertig-Station der Werkstatt (dort sichtbar), sonst nur schließen."""
    station = done_station(order.workshop)
    if station is None:
        _close(order)
        return
    _place(order, station, released=True)


def after_inspection(inspection):
    """Prüfung, Reparatur oder Reinigung erfasst → passende offene Aufträge des Stücks erledigen.

    Prüfaufträge, wenn die Prüfart passt; Annahme-, Mangel- und Hand-Aufträge bei jeder bestandenen Prüfung oder
    Reparatur (das Stück ist durchgesehen). Eine Reinigung behebt keinen Mangel. Nicht bestanden: Auftrag bleibt offen.
    """
    if inspection.result != AssetInspection.Result.PASSED:
        return 0
    cleaned_only = inspection.kind == InspectionType.Kind.CLEANING
    finished = []
    orders = WorkOrder.objects.filter(asset_id=inspection.asset_id, closed_at__isnull=True)
    for order in orders.select_related("workshop", "station", "asset").order_by("pk"):
        if order.inspection_code and _key(order.inspection_code) != _key(inspection.code):
            continue
        if cleaned_only and release_blocker(order):
            continue
        finish(order)
        finished.append(order)
    # Erst wenn alle geschlossen sind, steht fest, ob das Stück wieder einsatzbereit ist
    for order in finished:
        if order.station.is_done:
            order.asset.refresh_from_db(fields=["status"])
            _apply_status(order, released=True)
    return len(finished)


def _is_fulfilled(order):
    """Gibt es seit dem Anlegen eine neue bestandene Prüfung (z. B. in MPF erfasst)?"""
    latest = (
        AssetInspection.objects.filter(
            asset_id=order.asset_id, kind=InspectionType.Kind.INSPECTION, code__iexact=order.inspection_code
        )
        .exclude(result=AssetInspection.Result.PLANNED)
        .order_by("-date", "-pk")
        .first()
    )
    if latest is None or latest.result != AssetInspection.Result.PASSED:
        return False
    return order.last_passed_on is None or latest.date > order.last_passed_on


def _checked_after_use(order):
    """Seit dem Vermerk „Nach Einsatz prüfen“ kam eine bestandene Prüfung aus MPF: Vermerk erledigen."""
    if order.inspection_code != AFTER_USE_CODE or order.due_date is None:
        return
    passed = (
        order.asset.inspections.filter(
            kind=InspectionType.Kind.INSPECTION, result=AssetInspection.Result.PASSED, date__gt=order.due_date
        )
        .exclude(code=AFTER_USE_CODE)
        .order_by("-date", "-pk")
        .first()
    )
    if passed is not None:
        complete_after_use(order.asset, passed.date, passed.performed_by)


def _refresh_due(order):
    """Prüfauftrag mit der Fälligkeit abgleichen; True = geschlossen."""
    _checked_after_use(order)
    if _is_fulfilled(order):
        finish(order)  # in „Fertig“ sichtbar statt einfach zu verschwinden
        return True
    schedule = InspectionSchedule.objects.filter(asset_id=order.asset_id, code__iexact=order.inspection_code).first()
    if schedule is None:  # Frist entfallen (Termin gelöscht, Stück ausgesondert): kein Nachweis, also keine Freigabe
        _close(order)
        return True
    if schedule.due_date == order.due_date:
        return False
    if order.planned_for == order.due_date:  # Termin nie von Hand verlegt: folgt der Frist
        order.planned_for = schedule.due_date
    order.due_date = schedule.due_date
    order.save(update_fields=["due_date", "planned_for"])
    return False


@transaction.atomic
def sync_due(workshop, today=None):
    """Fällige Prüfungen als Aufträge einplanen und erledigte schließen; gibt (neu, geschlossen) zurück."""
    today = today or date.today()
    Workshop.objects.select_for_update().get(pk=workshop.pk)  # zwei gleichzeitige Aufrufe planen nicht doppelt ein
    due_orders = WorkOrder.objects.filter(workshop=workshop, source=WorkOrder.Source.DUE, closed_at__isnull=True)
    closed = sum(_refresh_due(order) for order in due_orders.select_related("workshop", "asset").order_by("pk"))
    created = 0
    stations = [s for s in workshop.stations.all() if s.auto_due_days is not None and not s.is_done]
    if not stations:
        return created, closed
    station = min(stations, key=lambda s: (s.sort_order, s.pk))
    horizon = today + timedelta(days=station.auto_due_days)
    assets = Asset.objects.filter(responsible_q(workshop)).exclude(status=Asset.Status.RETIRED)
    planned = {
        (asset_id, _key(code))
        for asset_id, code in WorkOrder.objects.filter(workshop=workshop, closed_at__isnull=True)
        .exclude(inspection_code="")
        .values_list("asset_id", "inspection_code")
    }
    schedules = InspectionSchedule.objects.filter(asset__in=assets, due_date__lte=horizon).select_related("asset")
    for schedule in schedules.order_by("due_date"):
        key = (schedule.asset_id, _key(schedule.code))
        if key in planned:
            continue
        WorkOrder.objects.create(
            workshop=workshop,
            station=station,
            asset=schedule.asset,
            source=WorkOrder.Source.DUE,
            title=(schedule.title or schedule.code)[:120],
            inspection_code=schedule.code,
            planned_for=schedule.due_date,
            due_date=schedule.due_date,
            last_passed_on=schedule.last_date,
        )
        planned.add(key)
        created += 1
    return created, closed


def board(workshop, visible_assets, today=None):
    """Stationen mit ihren Aufträgen (offen; in Erledigt-Stationen die der letzten Tage)."""
    today = today or date.today()
    since = timezone.now() - timedelta(days=DONE_VISIBLE_DAYS)
    orders = (
        WorkOrder.objects.filter(workshop=workshop, asset__in=visible_assets)
        .filter(Q(closed_at__isnull=True) | Q(closed_at__gte=since, station__is_done=True))
        .select_related(
            "asset__group",
            "asset__article",
            "asset__member",
            "asset__vehicle",
            "station",
            "replacement",
            "origin_vehicle",
        )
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
