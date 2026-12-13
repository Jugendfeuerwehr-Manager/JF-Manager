"""Geräte & PSA zwischen MPF und JF Manager (Phase D).

MPF → JF Manager (gebündelt, je Nachricht bis zu einigen hundert Zeilen):

* ``PAR_PRUEF`` → ``InspectionType`` (``equipment_types``)
* ``KLD/GAS/GSO/GSL/GEL/GFU/FZG_STAMM`` → ``Asset`` (``assets``); Fahrzeuge sind selbst Stücke und dienen als Standort
* ``*_PRUEF`` (und ``KLD_REIN``/``KLD_REPA``) → ``AssetInspection`` (``asset_inspections``); danach werden die
  Fälligkeiten der betroffenen Stücke neu berechnet.

JF Manager → MPF: Änderungen an verknüpften Stücken (Zuteilung an Person, Status, Größe, Bemerkung …) werden als
Ausgangsereignis ``asset`` gemeldet; der Connector entscheidet je Gerätegruppe, ob er schreibt (Standard: nur KLD).
"""

from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.utils import timezone

from equipment.models import Asset, AssetInspection, EquipmentGroup, InspectionType
from equipment.services import recompute
from external_sync.models import SyncBinding

from .apply import ApplyError
from .contacts import contact_external_id, contact_ids
from .origin import sync_origin
from .serialize import canonical

ObjectType = SyncBinding.ObjectType

ASSET_FIELDS = (
    "number",
    "name",
    "model",
    "category",
    "manufacturer",
    "serial_number",
    "size",
    "barcode",
    "barcode2",
    "inventory_number",
    "plate",
    "status",
    "status_note",
    "condition",
    "location",
    "compartment",
    "assigned_since",
    "built_year",
    "purchase_date",
    "in_service_since",
    "retire_by",
    "retired_at",
    "retired_reason",
    "wash_count",
    "max_washes",
    "notes",
)
INSPECTION_FIELDS = (
    "kind",
    "code",
    "title",
    "date",
    "result",
    "valid_until",
    "performed_by",
    "place",
    "notes",
    "measurements",
)
DEFAULT_GROUP_NAMES = {
    "KLD": ("Schutzkleidung", EquipmentGroup.Kind.PSA),
    "FZG": ("Fahrzeuge", EquipmentGroup.Kind.VEHICLE),
    "GMP": ("Medizinprodukte", EquipmentGroup.Kind.DEVICE),
}
OUTBOUND_FIELDS = (
    "number",
    "name",
    "model",
    "category",
    "manufacturer",
    "serial_number",
    "size",
    "barcode",
    "barcode2",
    "inventory_number",
    "plate",
    "status",
    "status_note",
    "location",
    "compartment",
    "built_year",
    "purchase_date",
    "in_service_since",
    "retire_by",
    "retired_at",
    "retired_reason",
    "max_washes",
    "notes",
)


def _bindings(job, object_type, external_ids):
    return {
        b.external_id: b
        for b in job.bindings.filter(object_type=object_type, external_id__in=[e for e in external_ids if e])
    }


def _bind(job, object_type, external_id, obj, name, content_type):
    return SyncBinding(
        job=job,
        object_type=object_type,
        external_id=external_id,
        external_name=str(name)[:255],
        content_type=content_type,
        object_id=obj.pk,
        last_seen_at=timezone.now(),
    )


def _group(code):
    code = str(code or "").strip().upper()[:10]
    if not code:
        raise ApplyError("Gerätegruppe fehlt.")
    name, kind = DEFAULT_GROUP_NAMES.get(code, (code, EquipmentGroup.Kind.DEVICE))
    group, _ = EquipmentGroup.objects.get_or_create(code=code, defaults={"name": name, "kind": kind})
    return group


def _assign(obj, names, fields):
    for name in names:
        if name not in fields:
            continue
        field = obj._meta.get_field(name)
        value = fields[name]
        if value in (None, "") and not field.null:
            value = field.get_default()
        elif value not in (None, ""):
            if isinstance(field, models.CharField):
                value = str(value).strip()[: field.max_length]
            else:
                try:
                    value = field.to_python(value)
                except ValidationError as exc:
                    raise ApplyError(f"{name}: {'; '.join(exc.messages)}") from exc
        else:
            value = None
        setattr(obj, name, value)


def _result_rows(results):
    return {"results": results, "applied": sum(1 for r in results if r["status"] in {"created", "updated"})}


def apply_inspection_types(job, items):
    content_type = ContentType.objects.get_for_model(InspectionType)
    results = []
    with sync_origin(job.pk), transaction.atomic():
        bindings = _bindings(job, ObjectType.INSPECTION_TYPE, [i.get("external_id") for i in items])
        new_bindings = []
        for item in items:
            external_id = str(item["external_id"])
            group = _group(item.get("group"))
            code = str(item.get("code") or "").strip()[:20]
            binding = bindings.get(external_id)
            obj = binding.content_object if binding else None
            if obj is None:
                obj = InspectionType.objects.filter(group=group, code=code).first() or InspectionType(
                    group=group, code=code
                )
            created = obj.pk is None
            obj.group = group
            obj.code = code
            obj.name = str(item.get("name") or code or "Prüfung").strip()[:100]
            obj.kind = (
                item.get("kind") if item.get("kind") in InspectionType.Kind.values else InspectionType.Kind.INSPECTION
            )
            value = item.get("interval_value")
            unit = item.get("interval_unit") or ""
            obj.interval_value = int(value) if value and unit in InspectionType.Unit.values else None
            obj.interval_unit = unit if obj.interval_value else ""
            if isinstance(item.get("checklist"), list):
                obj.checklist = item["checklist"]
            obj.save()
            if binding is None:
                new_bindings.append(_bind(job, ObjectType.INSPECTION_TYPE, external_id, obj, obj.name, content_type))
            elif binding.object_id != obj.pk:
                binding.object_id = obj.pk
                binding.save(update_fields=["object_id", "updated_at"])
            results.append(
                {"external_id": external_id, "jfm_id": obj.pk, "status": "created" if created else "updated"}
            )
        SyncBinding.objects.bulk_create(new_bindings)
    return _result_rows(results)


def _vehicle_details(raw, group_code="FZG"):
    """Zusatzdaten aus MPF (Fahrzeug bzw. Medizinprodukt): bekannte Felder übernehmen; Ungültiges weglassen statt abbrechen."""
    from rest_framework.exceptions import ValidationError as DrfValidationError

    from equipment.vehicle_fields import clean_details, fields_for

    fields = fields_for(group_code)
    cleaned = {}
    for key, value in raw.items():
        try:
            cleaned.update(clean_details({key: value}, fields))
        except DrfValidationError:
            continue
    return cleaned


def apply_assets(job, items):
    """Stücke anlegen/aktualisieren. Fahrzeuge zuerst senden, damit Zuordnungen auflösbar sind."""
    content_type = ContentType.objects.get_for_model(Asset)
    results = []
    touched = []
    with sync_origin(job.pk), transaction.atomic():
        bindings = _bindings(job, ObjectType.ASSET, [i.get("external_id") for i in items])
        vehicles = _bindings(job, ObjectType.ASSET, [i.get("vehicle_external_id") for i in items])
        members = _bindings(job, ObjectType.MEMBER, [i.get("member_external_id") for i in items])
        contacts = contact_ids(
            job,
            [i.get(k) for i in items for k in ("manufacturer_contact_external_id", "supplier_contact_external_id")],
        )
        existing = Asset.objects.in_bulk([b.object_id for b in bindings.values()])
        new_bindings = []
        for item in items:
            external_id = str(item["external_id"])
            try:
                with transaction.atomic():
                    binding = bindings.get(external_id)
                    obj = existing.get(binding.object_id) if binding else None
                    created = obj is None
                    if created:
                        obj = Asset()
                    obj.group = _group(item.get("group"))
                    fields = item.get("fields") or {}
                    _assign(obj, ASSET_FIELDS, fields)
                    if not obj.name:
                        obj.name = obj.number or obj.group.name
                    if obj.status not in Asset.Status.values:
                        obj.status = Asset.Status.READY
                    if "department_id" in item:
                        obj.department_id = item.get("department_id") or None
                    member_binding = members.get(item.get("member_external_id") or "")
                    obj.member_id = member_binding.object_id if member_binding else None
                    if obj.member_id is None:
                        obj.assigned_since = obj.assigned_since if item.get("vehicle_external_id") else None
                    vehicle_binding = vehicles.get(item.get("vehicle_external_id") or "") or bindings.get(
                        item.get("vehicle_external_id") or ""
                    )
                    obj.vehicle_id = vehicle_binding.object_id if vehicle_binding else None
                    for key, attr in (
                        ("manufacturer_contact", "manufacturer_contact_id"),
                        ("supplier_contact", "supplier_contact_id"),
                    ):
                        if f"{key}_external_id" in item:  # Adressbuch (Hersteller/Lieferant)
                            setattr(obj, attr, contacts.get(item.get(f"{key}_external_id") or ""))
                    if isinstance(item.get("details"), dict):  # Fahrzeugdaten (FZG) bzw. Medizinprodukt (GMP)
                        obj.details = _vehicle_details(item["details"], obj.group.code)
                    if "fuel_pin" in item:  # Tank-PIN: verschlüsselt gespeichert
                        obj.fuel_pin = str(item.get("fuel_pin") or "").strip()[:10]
                    obj.full_clean(exclude=["group", "department", "member", "vehicle"], validate_unique=False)
                    obj.save()
            except (ValidationError, ApplyError, ValueError, TypeError) as exc:
                messages = exc.messages if isinstance(exc, ValidationError) else [str(exc)]
                results.append({"external_id": external_id, "status": "error", "error": "; ".join(messages)})
                continue
            if binding is None:
                binding = _bind(job, ObjectType.ASSET, external_id, obj, str(obj), content_type)
                new_bindings.append(binding)
                bindings[external_id] = binding
            touched.append(obj.pk)
            results.append(
                {"external_id": external_id, "jfm_id": obj.pk, "status": "created" if created else "updated"}
            )
        SyncBinding.objects.bulk_create(new_bindings)
        recompute(touched)  # Status (ausgesondert) beeinflusst die Fälligkeiten
    return _result_rows(results)


def apply_inspections(job, items):
    content_type = ContentType.objects.get_for_model(AssetInspection)
    results = []
    touched = set()
    with sync_origin(job.pk), transaction.atomic():
        bindings = _bindings(job, ObjectType.ASSET_INSPECTION, [i.get("external_id") for i in items])
        assets = _bindings(job, ObjectType.ASSET, [i.get("asset_external_id") for i in items])
        types = _bindings(job, ObjectType.INSPECTION_TYPE, [i.get("type_external_id") for i in items])
        places = contact_ids(job, [i.get("place_contact_external_id") for i in items])
        existing = AssetInspection.objects.in_bulk([b.object_id for b in bindings.values()])
        new_bindings = []
        for item in items:
            external_id = str(item["external_id"])
            asset_binding = assets.get(item.get("asset_external_id") or "")
            if asset_binding is None:
                results.append({"external_id": external_id, "status": "error", "error": "Stück ist nicht verknüpft."})
                continue
            binding = bindings.get(external_id)
            obj = existing.get(binding.object_id) if binding else None
            created = obj is None
            if created:
                obj = AssetInspection()
            previous_asset = obj.asset_id
            obj.asset_id = asset_binding.object_id
            type_binding = types.get(item.get("type_external_id") or "")
            obj.type_id = type_binding.object_id if type_binding else None
            try:
                _assign(obj, INSPECTION_FIELDS, item.get("fields") or {})
            except ApplyError as exc:
                results.append({"external_id": external_id, "status": "error", "error": str(exc)})
                continue
            if "place_contact_external_id" in item:  # Prüfstelle aus dem Adressbuch
                obj.place_contact_id = places.get(item.get("place_contact_external_id") or "")
            if obj.date is None:
                results.append({"external_id": external_id, "status": "error", "error": "Prüfdatum fehlt."})
                continue
            if obj.result not in AssetInspection.Result.values:
                obj.result = AssetInspection.Result.PASSED
            if obj.kind not in InspectionType.Kind.values:
                obj.kind = InspectionType.Kind.INSPECTION
            obj.save()
            if binding is None:
                new_bindings.append(_bind(job, ObjectType.ASSET_INSPECTION, external_id, obj, str(obj), content_type))
            touched.update(filter(None, [obj.asset_id, previous_asset]))
            results.append(
                {"external_id": external_id, "jfm_id": obj.pk, "status": "created" if created else "updated"}
            )
        SyncBinding.objects.bulk_create(new_bindings)
        recompute(touched)
    return _result_rows(results)


def delete_equipment(job, object_type, external_id):
    """In MPF gelöscht: Prüfeintrag entfernen; ein gelöschtes Stück wird ausgesondert (Historie bleibt)."""
    with sync_origin(job.pk), transaction.atomic():
        binding = job.bindings.filter(object_type=object_type, external_id=external_id).first()
        if binding is None:
            return {"status": "unknown"}
        obj = binding.content_object
        if obj is None or object_type == ObjectType.INSPECTION_TYPE:
            binding.is_deleted_in_source = True
            binding.save(update_fields=["is_deleted_in_source", "updated_at"])
            return {"status": "ignored"}
        if isinstance(obj, AssetInspection):
            asset_id = obj.asset_id
            obj.delete()
            binding.delete()
            recompute([asset_id])
            return {"status": "deleted"}
        obj.status = Asset.Status.RETIRED
        obj.retired_at = obj.retired_at or timezone.localdate()
        obj.save(update_fields=["status", "retired_at", "updated_at"])
        binding.is_deleted_in_source = True
        binding.save(update_fields=["is_deleted_in_source", "updated_at"])
        recompute([obj.pk])
        return {"status": "archived"}


def _external(job, object_type, model, obj_id):
    if not obj_id or job is None:
        return ""
    return (
        job.bindings.filter(
            object_type=object_type, content_type=ContentType.objects.get_for_model(model), object_id=obj_id
        )
        .values_list("external_id", flat=True)
        .first()
        or ""
    )


def serialize_asset(asset, job):
    from departments.models import Department
    from members.models import Member

    fields = {name: canonical(getattr(asset, name)) for name in OUTBOUND_FIELDS}
    # MPF-Abteilung: verknüpfte Abteilung "PER:<ABT_ID>" (bzw. JUG/KIN) → ABT_ID
    department = _external(job, ObjectType.DEPARTMENT, Department, asset.department_id)
    member = _external(job, ObjectType.MEMBER, Member, asset.member_id)
    vehicle = _external(job, ObjectType.ASSET, Asset, asset.vehicle_id)
    fields.update(
        {
            "group": asset.group.code,
            "department_external_id": department.split(":", 1)[1] if ":" in department else "",
            "member_external_id": member,
            "member_name": asset.member.get_full_name() if asset.member_id else "",
            "assigned_since": canonical(asset.assigned_since),
            "vehicle_external_id": vehicle,
            # Person/Fahrzeug ohne MPF-Gegenstück: Zuteilung dort nicht anfassen (statt sie zu löschen)
            "placement_unknown": bool((asset.member_id and not member) or (asset.vehicle_id and not vehicle)),
            "copy_from_external_id": _external(job, ObjectType.ASSET, Asset, asset.copied_from_id),
            "manufacturer_contact_external_id": contact_external_id(job, asset.manufacturer_contact_id),
            "supplier_contact_external_id": contact_external_id(job, asset.supplier_contact_id),
        }
    )
    if asset.is_vehicle:
        # Fahrzeugdaten mitsenden; die Tank-PIN nie (Ausgangsereignisse liegen im Klartext in der Datenbank) -
        # der Connector holt sie bei Bedarf über die Anfrage ``asset_secret``.
        fields["details"] = dict(sorted((asset.details or {}).items()))
    elif asset.group.code == "GMP":  # Medizinprodukt-Angaben
        fields["details"] = dict(sorted((asset.details or {}).items()))
    return {"jfm_id": asset.pk, "updated_at": canonical(asset.updated_at), "fields": fields}


def asset_secret(job, jfm_id):
    """Tank-PIN eines verknüpften Fahrzeugs für den Connector (nur über die mTLS-Verbindung, nie im Ausgang)."""
    asset = Asset.objects.filter(pk=jfm_id).select_related("group").first()
    if asset is None or not asset.is_vehicle or not _external(job, ObjectType.ASSET, Asset, asset.pk):
        raise ApplyError("Kein verknüpftes Fahrzeug.")
    return {"fuel_pin": asset.fuel_pin or ""}


MPF_GROUPS = ("FZG", "KLD", "GAS", "GSO", "GSL", "GEL", "GFU", "GMP")


def asset_in_scope(job, asset):
    """Im JF Manager angelegte Stücke (noch ohne Verknüpfung) in MPF anlegen, wenn Gruppe und Abteilung passen."""
    from departments.models import Department

    return asset.group.code in MPF_GROUPS and bool(
        _external(job, ObjectType.DEPARTMENT, Department, asset.department_id)
    )


def serialize_inspection(inspection, job):
    """Prüfeintrag aus dem JF Manager → MPF (``<G>_PRUEF`` + Messwerte); Handzeichen der prüfenden Person."""
    from equipment.inspections import inspector_sign

    def external(model, object_type, obj_id):
        if not obj_id or job is None:
            return ""
        return (
            job.bindings.filter(
                object_type=object_type, content_type=ContentType.objects.get_for_model(model), object_id=obj_id
            )
            .values_list("external_id", flat=True)
            .first()
            or ""
        )

    # Handzeichen nur aus einem verknüpften MPF-Konto (Phase G), sonst das des Sync-Benutzers.
    account = getattr(inspection.created_by, "external_account", None) if inspection.created_by_id else None
    sign = inspector_sign(inspection.created_by) if account is not None and account.short_sign else ""
    return {
        "jfm_id": inspection.pk,
        "updated_at": canonical(inspection.updated_at),
        "fields": {
            "asset_external_id": external(Asset, ObjectType.ASSET, inspection.asset_id),
            "type_external_id": external(InspectionType, ObjectType.INSPECTION_TYPE, inspection.type_id),
            "group": inspection.asset.group.code,
            "kind": inspection.kind,
            "code": inspection.code,
            "title": inspection.title,
            "date": canonical(inspection.date),
            "result": inspection.result,
            "valid_until": canonical(inspection.valid_until),
            "sign": (sign if len(sign) <= 5 else "JFM") or "JFM",
            "place": inspection.place,
            "place_contact_external_id": contact_external_id(job, inspection.place_contact_id),
            "notes": inspection.notes,
            "measurements": inspection.measurements or [],
        },
    }


def inspection_in_scope(job, inspection):
    """Nur Einträge an Stücken aus MPF mit einer Prüfart aus dem MPF-Katalog; geplante Termine legt
    MPF selbst an. Eigene Einträge des JF Managers (z. B. Beladungskontrolle) bleiben hier.
    Reparaturen (→ ``<G>_REPA``) brauchen keine Prüfart."""
    if inspection.result == AssetInspection.Result.PLANNED:
        return False
    repair = inspection.kind == InspectionType.Kind.REPAIR
    if not repair and (
        not inspection.type_id or not _external(job, ObjectType.INSPECTION_TYPE, InspectionType, inspection.type_id)
    ):
        return False
    return job.bindings.filter(
        object_type=ObjectType.ASSET,
        content_type=ContentType.objects.get_for_model(Asset),
        object_id=inspection.asset_id,
    ).exists()


EQUIPMENT_TYPES = (ObjectType.ASSET, ObjectType.ASSET_INSPECTION, ObjectType.INSPECTION_TYPE)
