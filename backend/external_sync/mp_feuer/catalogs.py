"""Auswahllisten (``PAR_VORGABE``) und Prüfarten (``PAR_PRUEF``) zwischen MP-FEUER und JF Manager.

MP-FEUER → JF Manager: ``value_lists`` (gebündelt), Löschungen über ``delete`` (Objekttyp ``value_list``).
JF Manager → MP-FEUER: jede Änderung an einem Listenwert oder einer Prüfart als Ausgangsereignis; der Connector legt
neue Zeilen an und verknüpft sie (``bind``).
"""

from django.contrib.contenttypes.models import ContentType
from django.db import transaction
from django.utils import timezone

from catalogs.models import ValueListEntry
from external_sync.models import SyncBinding

from .origin import sync_origin

ObjectType = SyncBinding.ObjectType
VALUE_FIELDS = ("list_key", "value", "sort_order")


def apply_value_lists(job, items):
    content_type = ContentType.objects.get_for_model(ValueListEntry)
    results = []
    with sync_origin(job.pk), transaction.atomic():
        external_ids = [str(i.get("external_id")) for i in items]
        bindings = {
            b.external_id: b
            for b in job.bindings.filter(object_type=ObjectType.VALUE_LIST, external_id__in=external_ids)
        }
        bound_ids = set(job.bindings.filter(object_type=ObjectType.VALUE_LIST).values_list("object_id", flat=True))
        for item in items:
            external_id = str(item["external_id"])
            key = str(item.get("key") or "").strip().upper()[:100]
            value = str(item.get("value") or "").strip()[:200]
            if not key or not value:
                results.append({"external_id": external_id, "status": "error", "error": "Liste oder Wert fehlt."})
                continue
            binding = bindings.get(external_id)
            entry = ValueListEntry.objects.filter(pk=binding.object_id).first() if binding else None
            created = False
            if entry is None:
                # gleicher Wert, im JF Manager schon vorhanden und noch nicht verknüpft → übernehmen statt doppelt
                entry = (
                    ValueListEntry.objects.filter(list_key=key, value__iexact=value).exclude(pk__in=bound_ids).first()
                )
                created = entry is None
                entry = entry or ValueListEntry(list_key=key)
            entry.list_key = key
            entry.value = value
            entry.sort_order = int(item.get("sort") or 0)
            entry.save()
            bound_ids.add(entry.pk)
            if binding is None:
                SyncBinding.objects.update_or_create(
                    job=job,
                    object_type=ObjectType.VALUE_LIST,
                    external_id=external_id,
                    defaults={
                        "content_type": content_type,
                        "object_id": entry.pk,
                        "external_name": f"{key}: {value}"[:255],
                        "last_seen_at": timezone.now(),
                    },
                )
            elif binding.object_id != entry.pk:
                binding.object_id = entry.pk
                binding.save(update_fields=["object_id", "updated_at"])
            results.append(
                {"external_id": external_id, "jfm_id": entry.pk, "status": "created" if created else "updated"}
            )
    return {"results": results, "applied": len(results)}


def delete_value(job, external_id):
    with sync_origin(job.pk), transaction.atomic():
        binding = job.bindings.filter(object_type=ObjectType.VALUE_LIST, external_id=external_id).first()
        if binding is None:
            return {"status": "unknown"}
        ValueListEntry.objects.filter(pk=binding.object_id).delete()
        binding.delete()
        return {"status": "deleted"}


def serialize_value(entry, job):
    return {
        "jfm_id": entry.pk,
        "updated_at": entry.updated_at.isoformat() if entry.updated_at else None,
        "fields": {"key": entry.list_key, "value": entry.value, "sort": entry.sort_order},
    }


def serialize_inspection_type(inspection_type, job):
    return {
        "jfm_id": inspection_type.pk,
        "updated_at": None,
        "fields": {
            "group": inspection_type.group.code,
            "code": inspection_type.code,
            "name": inspection_type.name,
            "kind": inspection_type.kind,
            "interval_value": inspection_type.interval_value,
            "interval_unit": inspection_type.interval_unit,
            "checklist": inspection_type.checklist or [],
        },
    }


def inspection_type_in_scope(job, inspection_type):
    from .equipment import MPF_GROUPS

    return inspection_type.group.code in MPF_GROUPS
