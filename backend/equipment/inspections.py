"""Prüfung erfassen (Phase F) - Ablauf wie in MPF.

* Gibt es für Stück und Prüfart einen geplanten Termin (offener Eintrag), wird **dieser** zum Ergebnis; sonst entsteht
  ein neuer Eintrag. Den nächsten Termin legt MPF bzw. der Connector als neuen offenen Eintrag an; ohne
  Synchronisation ergibt er sich aus dem Intervall (``services.next_due``).
* Messwerte folgen der Prüfvorlage der Prüfart (Prüfpunkte mit Soll-Bereich); Abweichungen werden markiert.
* „Bestanden“ gilt nur, wenn alle Zahlen- und Ja/Nein-Punkte ausgefüllt und in Ordnung sind; ein angehängter Prüfbericht
  ersetzt fehlende Messwerte, nicht aber abweichende.
* Handzeichen: das MPF-Kürzel der prüfenden Person, wenn ihr Konto verknüpft ist (Phase G), sonst ihr Name.
"""

from decimal import Decimal, InvalidOperation

from django.db import transaction

from .models import Asset, AssetInspection, InspectionType
from .services import recompute

# Vermerk „Nach Einsatz prüfen“: ein Termin ohne eigene Prüfart, der im JF Manager bleibt. Jede bestandene Prüfung
# danach erledigt ihn mit.
AFTER_USE_CODE = "EINSATZ"


class InspectionError(ValueError):
    pass


def _number(value):
    if value in (None, ""):
        return None
    try:
        number = Decimal(str(value).strip().replace(",", "."))
    except InvalidOperation as exc:
        raise InspectionError(f"„{value}“ ist keine Zahl.") from exc
    if not number.is_finite():
        raise InspectionError(f"„{value}“ ist keine Zahl.")
    return number


def evaluate(checklist, values):
    """Messwerte gegen die Prüfpunkte prüfen. ``values``: ``{position: wert}`` → Liste mit ``ok`` je Punkt."""
    by_position = {str(k): v for k, v in (values or {}).items()}
    result = []
    for point in checklist or []:
        position = str(point.get("position"))
        raw = by_position.get(position)
        entry = {key: point.get(key) for key in ("position", "label", "kind", "unit", "min", "max")}
        kind = point.get("kind") or "text"
        if raw in (None, ""):
            entry.update(value=None, ok=None)
        elif kind == "numeric":
            number = _number(raw)
            low, high = _number(point.get("min")), _number(point.get("max"))
            entry["value"] = str(number)
            entry["ok"] = (low is None or number >= low) and (high is None or number <= high)
        elif kind == "boolean":
            truthy = raw is True or str(raw).strip().lower() in {"1", "true", "ja", "yes", "ok"}
            entry.update(value=truthy, ok=truthy)
        else:
            entry.update(value=str(raw), ok=None)
        result.append(entry)
    return result


def _names(labels, limit=3):
    text = ", ".join(str(label) for label in labels[:limit])
    return f"{text} und {len(labels) - limit} weitere" if len(labels) > limit else text


def _check_passed(measurements, *, has_report):
    """„Bestanden“ nur mit vollständigen Werten im Soll (Freitext-Punkte zählen nicht)."""
    judged = [m for m in measurements if (m.get("kind") or "text") != "text"]
    wrong = [m["label"] for m in judged if m["ok"] is False]
    if wrong:
        raise InspectionError(f"Nicht in Ordnung: {_names(wrong)}. Bitte als nicht bestanden erfassen.")
    missing = [m["label"] for m in judged if m["ok"] is None]
    if missing and not has_report:
        raise InspectionError(f"Für „bestanden“ fehlen Prüfpunkte: {_names(missing)}.")


def inspector_sign(user):
    """Handzeichen für MPF (max. 5 Zeichen) bzw. Anzeigename im JF Manager."""
    account = getattr(user, "external_account", None) if user else None
    if account is not None and account.short_sign:
        return account.short_sign[:5]
    return (user.get_full_name() or user.username)[:60] if user else ""


def has_inspection_type(asset):
    return types_for(asset).filter(kind=InspectionType.Kind.INSPECTION).exists()


def complete_after_use(asset, day, performed_by=""):
    """Offene Vermerke „Nach Einsatz prüfen“ bis ``day`` als erledigt eintragen; liefert die Einträge."""
    entries = list(
        asset.inspections.select_for_update().filter(
            code=AFTER_USE_CODE, result=AssetInspection.Result.PLANNED, date__lte=day
        )
    )
    for entry in entries:
        entry.date = day
        entry.result = AssetInspection.Result.PASSED
        entry.performed_by = performed_by
        entry.save()
    if entries:
        recompute([asset.pk])
    return entries


@transaction.atomic
def record(
    asset, user, *, inspection_type, date, result, place="", notes="", values=None, mark_defect=False, report=None
):
    if result not in (AssetInspection.Result.PASSED, AssetInspection.Result.FAILED):
        raise InspectionError("Ergebnis muss „bestanden“ oder „nicht bestanden“ sein.")
    if inspection_type.group_id != asset.group_id:
        raise InspectionError("Die Prüfart gehört nicht zur Gerätegruppe des Stücks.")
    if asset.status == Asset.Status.RETIRED:
        raise InspectionError("Ausgesonderte Stücke werden nicht mehr geprüft.")
    measurements = evaluate(inspection_type.checklist, values)
    if result == AssetInspection.Result.PASSED:
        _check_passed(measurements, has_report=report is not None)
    code = inspection_type.code
    inspection = (
        asset.inspections.select_for_update()
        .filter(result=AssetInspection.Result.PLANNED, code__iexact=code)
        .order_by("date", "pk")
        .first()
    )
    if inspection is None:
        inspection = AssetInspection(asset=asset, created_by=user)
    inspection.type = inspection_type
    inspection.kind = inspection_type.kind
    inspection.code = code
    inspection.title = inspection_type.name
    inspection.date = date
    inspection.result = result
    inspection.valid_until = None
    inspection.performed_by = inspector_sign(user)
    inspection.place = (place or "")[:100]
    inspection.notes = notes or ""
    inspection.measurements = measurements
    if report is not None:
        inspection.report = report
    inspection.save()
    if mark_defect and result == AssetInspection.Result.FAILED and asset.status != Asset.Status.DEFECT:
        from .workshops import report_failed_check

        report_failed_check(asset, inspection, user)
    recompute([asset.pk])
    finished = [inspection]
    if result == AssetInspection.Result.PASSED and inspection.kind == InspectionType.Kind.INSPECTION:
        finished += complete_after_use(asset, date, inspection.performed_by)
    # Werkstatt: passende offene Aufträge rutschen sofort in „Fertig“ (nicht erst beim nächsten Abgleich)
    from .workshops import after_inspection

    for entry in finished:
        after_inspection(entry)
    return inspection


def types_for(asset):
    """Prüfarten der Gerätegruppe; auf Artikel beschränkte nur für Stücke dieser Artikel."""
    from django.db.models import Q

    qs = InspectionType.objects.filter(group_id=asset.group_id)
    suitable = Q(articles__isnull=True)
    if asset.article_id:
        suitable |= Q(articles=asset.article_id)
    # Schon geplante Prüfarten (z. B. aus MPF) bleiben immer wählbar
    scheduled = [code for code in asset.schedules.values_list("code", flat=True) if code]
    for code in scheduled:
        suitable |= Q(code__iexact=code)
    return qs.filter(suitable).distinct().order_by("name")
