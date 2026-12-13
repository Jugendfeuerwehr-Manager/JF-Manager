"""Zuteilungsprotokoll ``<G>_PROTO`` (MPF → JF Manager, nur lesen).

Der Connector sendet gebündelt ``{"items": [...], "deleted": [...]}``; jedes Item hat ``external_id``
(``<G>_PROTO:<ID>``), ``asset_external_id`` (``<G>_STAMM:<INDEX>``) und ``fields``.
"""

from django.db import transaction
from django.utils.dateparse import parse_date, parse_datetime

from equipment.models import Asset, AssetLogEntry
from external_sync.models import SyncBinding

KINDS = {"assign", "return", "other"}


def _asset(job, external_id, cache):
    if external_id not in cache:
        binding = job.bindings.filter(object_type=SyncBinding.ObjectType.ASSET, external_id=external_id).first()
        cache[external_id] = binding.object_id if binding else None
    return cache[external_id]


def apply_asset_log(job, items, deleted=()):
    results, cache = [], {}
    with transaction.atomic():
        for item in items:
            external_id = str(item.get("external_id") or "")[:60]
            asset_id = _asset(job, str(item.get("asset_external_id") or ""), cache)
            if not external_id or asset_id is None or not Asset.objects.filter(pk=asset_id).exists():
                results.append({"external_id": external_id, "status": "error", "error": "Stück nicht verknüpft."})
                continue
            fields = item.get("fields") or {}
            kind = fields.get("kind") if fields.get("kind") in KINDS else "other"
            recorded = parse_datetime(str(fields.get("recorded_at") or ""))
            entry, created = AssetLogEntry.objects.update_or_create(
                external_id=external_id,
                defaults={
                    "asset_id": asset_id,
                    "date": parse_date(str(fields.get("date") or "")),
                    "kind": kind,
                    "category": str(fields.get("category") or "")[:60],
                    "text": str(fields.get("text") or "")[:200],
                    "info": str(fields.get("info") or ""),
                    "hdz": str(fields.get("hdz") or "")[:5],
                    "recorded_at": recorded,
                },
            )
            results.append({"external_id": external_id, "status": "created" if created else "updated", "jfm_id": entry.pk})
        removed = AssetLogEntry.objects.filter(external_id__in=[str(x) for x in deleted]).delete()[0] if deleted else 0
    return {"results": results, "deleted": removed}
