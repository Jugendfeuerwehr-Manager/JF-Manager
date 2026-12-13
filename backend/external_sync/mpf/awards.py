"""Regeln für Ehrungen und Beförderungen aus MPF (``PAR_EHR``, ``PAR_BEFOERD`` mit ihren Regeltabellen).

Der Connector sendet bei jeder Änderung den vollständigen Satz (Aktion ``award_rules``); Regeln aus MPF, die nicht mehr
dabei sind, werden entfernt. Im JF Manager angelegte Regeln (ohne MPF-Kennung) bleiben unberührt.
"""

from django.db import transaction

from awards.models import AwardRule

from .origin import sync_origin

INT_FIELDS = (
    "years_of_service",
    "service_from_age",
    "years_in_rank",
    "min_age",
    "course_count",
    "other_course_count",
)
TEXT_FIELDS = ("name", "level", "previous_rank", "required_course", "other_course", "position")


def _int(value):
    try:
        number = int(value)
    except (TypeError, ValueError):
        return None
    return number if number > 0 else None


OBJECT_TYPE = "award_rule"


def serialize_rule(rule):
    fields = {field: getattr(rule, field) for field in (*TEXT_FIELDS, *INT_FIELDS)}
    fields.update(
        {
            "kind": rule.kind,
            "person_kind": rule.person_kind,
            "gender": rule.gender,
            "counts_active": rule.counts_active,
            "counts_other": rule.counts_other,
            "conditions": list(rule.conditions or []),
            "is_active": rule.is_active,
        }
    )
    return {"jfm_id": rule.pk, "updated_at": rule.updated_at.isoformat() if rule.updated_at else None, "fields": fields}


def _emit(rule_id, external_id, payload=None):
    """Ausgangsereignis direkt (Regeln haben keine SyncBinding, die MPF-Kennung steht an der Regel)."""
    from external_sync.models import SyncJob, SyncOutboxEvent

    for job in SyncJob.objects.filter(provider=SyncJob.Provider.MPF, enabled=True):
        SyncOutboxEvent.objects.create(
            job=job,
            object_type=OBJECT_TYPE,
            object_id=rule_id,
            external_id=external_id,
            operation=SyncOutboxEvent.Operation.DELETE if payload is None else SyncOutboxEvent.Operation.UPSERT,
            payload=payload or {},
        )


def rule_saved(sender, instance, raw=False, **kwargs):
    from .origin import current_sync_origin

    if raw or current_sync_origin() is not None:
        return
    rule_id = instance.pk

    def flush():
        rule = AwardRule.objects.filter(pk=rule_id).first()
        if rule is not None:
            _emit(rule_id, rule.external_id, serialize_rule(rule))

    transaction.on_commit(flush)


def rule_deleted(sender, instance, **kwargs):
    from .origin import current_sync_origin

    if current_sync_origin() is not None or not instance.external_id:
        return
    rule_id, external_id = instance.pk, instance.external_id
    transaction.on_commit(lambda: _emit(rule_id, external_id))


def rule_bound(job, payload):
    """Der Connector hat eine im JF Manager angelegte Regel in MPF angelegt: Kennung merken (keine Dublette)."""
    with sync_origin(job.pk):
        updated = AwardRule.objects.filter(pk=int(payload["jfm_id"]), external_id="").update(
            external_id=str(payload["external_id"])[:80]
        )
    return {"status": "bound" if updated else "unchanged"}


def apply_award_rules(job, items, complete=True):
    seen, created = set(), 0
    with sync_origin(job.pk), transaction.atomic():
        for item in items:
            external_id = str(item.get("external_id") or "")[:80]
            kind = item.get("kind")
            if not external_id or kind not in AwardRule.Kind.values or not str(item.get("name") or "").strip():
                continue
            rule = AwardRule.objects.filter(external_id=external_id).first()
            if rule is None:
                rule = AwardRule(external_id=external_id)
                created += 1
            rule.kind = kind
            for field in TEXT_FIELDS:
                max_length = AwardRule._meta.get_field(field).max_length
                setattr(rule, field, str(item.get(field) or "").strip()[:max_length])
            for field in INT_FIELDS:
                setattr(rule, field, _int(item.get(field)))
            rule.person_kind = str(item.get("person_kind") or "PER").upper()[:3]
            rule.gender = item.get("gender") if item.get("gender") in ("male", "female") else ""
            rule.counts_active = bool(item.get("counts_active", True))
            rule.counts_other = bool(item.get("counts_other", False))
            rule.conditions = [
                {
                    "type": c.get("type"),
                    "category": str(c.get("category") or "")[:60],
                    "value": str(c.get("value") or "")[:60],
                }
                for c in item.get("conditions") or []
                if isinstance(c, dict) and c.get("type") in ("require", "exclude")
            ]
            rule.save()
            seen.add(external_id)
        removed = 0
        if complete:
            removed, _ = AwardRule.objects.exclude(external_id="").exclude(external_id__in=seen).delete()
    return {"created": created, "updated": len(seen) - created, "removed": removed}
