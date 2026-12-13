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
