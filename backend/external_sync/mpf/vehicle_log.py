"""Fahrzeug-Logbuch zwischen MPF und JF Manager (Punkt 3).

MPF führt je Art eine Tabelle am Fahrzeug (``FZG_INDEX`` = ``FZG_STAMM.FZG_ID``):

* ``FZG_FAHRT``   Fahrten (Zeit von/bis, km, Start/Ziel, Fahrer/in, Betriebsstunden)
* ``FZG_TANK``    Tanken (Kraftstoff, Menge, Kosten, Tankstelle, Beleg, km-Stand)
* ``FZG_BETRIEB`` Betriebsstunden (Start/Stopp/Gesamt)
* ``FZG_MANGEL``  Mängel (Art, Zuständig, Termin, Priorität, Bearbeitungsstand, behoben)

Alle vier landen in ``VehicleLogEntry`` (``kind``); externe ID ``<Tabelle>:<ID>``. Eingang: Anfrage
``vehicle_log`` (gebündelt), Ausgang: Objekttyp ``vehicle_log`` (anlegen, ändern, löschen).
"""

from django.contrib.contenttypes.models import ContentType
from django.db import transaction

from equipment.models import Asset, VehicleLogEntry
from external_sync.models import SyncBinding

from .apply import ApplyError
from .equipment import _assign, _bind, _bindings, _external, _result_rows
from .origin import sync_origin
from .serialize import canonical

ObjectType = SyncBinding.ObjectType

TABLE_BY_KIND = {
    VehicleLogEntry.Kind.TRIP: "FZG_FAHRT",
    VehicleLogEntry.Kind.FUEL: "FZG_TANK",
    VehicleLogEntry.Kind.HOURS: "FZG_BETRIEB",
    VehicleLogEntry.Kind.DEFECT: "FZG_MANGEL",
}
# Felder, die zwischen beiden Seiten laufen (je Art füllt der Connector nur die passenden)
FIELDS = (
    "date",
    "time_from",
    "time_to",
    "purpose",
    "category",
    "driver",
    "origin",
    "destination",
    "km_start",
    "km_end",
    "liters",
    "cost",
    "fuel_type",
    "place",
    "receipt",
    "hours_start",
    "hours",
    "responsible",
    "due_date",
    "urgent",
    "state_text",
    "resolved",
    "notes",
)


def apply_vehicle_log(job, items):
    content_type = ContentType.objects.get_for_model(VehicleLogEntry)
    results = []
    with sync_origin(job.pk), transaction.atomic():
        bindings = _bindings(job, ObjectType.VEHICLE_LOG, [i.get("external_id") for i in items])
        vehicles = _bindings(job, ObjectType.ASSET, [i.get("asset_external_id") for i in items])
        existing = VehicleLogEntry.objects.in_bulk([b.object_id for b in bindings.values()])
        new_bindings = []
        for item in items:
            external_id = str(item["external_id"])
            vehicle_binding = vehicles.get(item.get("asset_external_id") or "")
            if vehicle_binding is None:
                results.append(
                    {"external_id": external_id, "status": "error", "error": "Fahrzeug ist nicht verknüpft."}
                )
                continue
            fields = item.get("fields") or {}
            kind = fields.get("kind")
            if kind not in VehicleLogEntry.Kind.values:
                results.append({"external_id": external_id, "status": "error", "error": "Unbekannte Art."})
                continue
            binding = bindings.get(external_id)
            entry = existing.get(binding.object_id) if binding else None
            created = entry is None
            if created:
                entry = VehicleLogEntry()
            entry.vehicle_id = vehicle_binding.object_id
            entry.kind = kind
            try:
                _assign(entry, FIELDS, fields)
            except ApplyError as exc:
                results.append({"external_id": external_id, "status": "error", "error": str(exc)})
                continue
            if entry.date is None:
                results.append({"external_id": external_id, "status": "error", "error": "Datum fehlt."})
                continue
            entry.save()
            if binding is None:
                new_bindings.append(_bind(job, ObjectType.VEHICLE_LOG, external_id, entry, str(entry), content_type))
            results.append(
                {"external_id": external_id, "jfm_id": entry.pk, "status": "created" if created else "updated"}
            )
        SyncBinding.objects.bulk_create(new_bindings)
    return _result_rows(results)


def delete_vehicle_log(job, external_id):
    with sync_origin(job.pk), transaction.atomic():
        binding = job.bindings.filter(object_type=ObjectType.VEHICLE_LOG, external_id=external_id).first()
        if binding is None:
            return {"status": "unknown"}
        VehicleLogEntry.objects.filter(pk=binding.object_id).delete()
        binding.delete()
        return {"status": "deleted"}


def serialize_vehicle_log(entry, job):
    from equipment.inspections import inspector_sign

    account = getattr(entry.created_by, "external_account", None) if entry.created_by_id else None
    sign = inspector_sign(entry.created_by) if account is not None and account.short_sign else ""
    fields = {name: canonical(getattr(entry, name)) for name in FIELDS}
    for name in ("liters", "cost", "hours_start", "hours"):  # Dezimalzahlen als Text: stabil im JSON-Vergleich
        fields[name] = None if fields[name] is None else str(fields[name])
    for name in ("time_from", "time_to"):
        fields[name] = None if fields[name] is None else fields[name].isoformat(timespec="minutes")
    fields.update(
        {
            "kind": entry.kind,
            "table": TABLE_BY_KIND.get(entry.kind, ""),
            "asset_external_id": _external(job, ObjectType.ASSET, Asset, entry.vehicle_id),
            "sign": (sign if len(sign) <= 5 else "JFM") or "JFM",
        }
    )
    return {"jfm_id": entry.pk, "updated_at": canonical(entry.updated_at), "fields": fields}


def vehicle_log_in_scope(job, entry):
    """Nur Einträge an Fahrzeugen, die mit MPF verknüpft sind."""
    return bool(_external(job, ObjectType.ASSET, Asset, entry.vehicle_id))
