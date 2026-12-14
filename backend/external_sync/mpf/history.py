"""Werdegang einer Person aus MPF (Phase E).

``PER_HIST`` (Dienstgrad, Dienststellung, Funktion, Ehrung, Sonstiges mit Zeitraum) → ``members.Event`` mit
``title``/``end_date``; der Ereignistyp heißt wie die MPF-Kategorie und gilt organisationsweit.
Spiegel der MPF-Daten: Pflege bis zur Umstellung (Phase H) in MPF.
"""

from django.core.exceptions import ValidationError
from django.db import transaction

from external_sync.models import SyncBinding
from members.models import Event, EventType

from .apply import ApplyError, _bind, find_binding
from .documents import _bound_object, _touch
from .origin import sync_origin

ObjectType = SyncBinding.ObjectType
HISTORY_TYPES = (ObjectType.MEMBER_EVENT,)


def _date(value, label):
    if not value:
        return None
    try:
        return Event._meta.get_field("datetime").to_python(value)
    except ValidationError as exc:
        raise ApplyError(f"{label}: {'; '.join(exc.messages)}") from exc


def _event_type(name, cache):
    name = (str(name or "").strip() or "Werdegang")[:200]
    if name not in cache:
        event_type = EventType.objects.filter(name__iexact=name, department__isnull=True).first()
        cache[name] = event_type or EventType.objects.create(name=name, department=None)
    return cache[name]


def apply_member_events(job, items):
    results = []
    types = {}
    with sync_origin(job.pk):
        for item in items:
            external_id = str(item.get("external_id") or "")
            fields = item.get("fields") or {}
            try:
                with transaction.atomic():
                    results.append({"external_id": external_id, **_apply_one(job, external_id, fields, types)})
            except ApplyError as exc:
                results.append({"external_id": external_id, "status": "error", "error": str(exc)})
    return {"results": results, "applied": sum(1 for r in results if r["status"] in {"created", "updated"})}


def _apply_one(job, external_id, fields, types):
    if not external_id:
        raise ApplyError("external_id fehlt.")
    member_binding = find_binding(job, ObjectType.MEMBER, str(fields.get("member_external_id", "")))
    if member_binding is None or member_binding.content_object is None:
        raise ApplyError("Mitglied ist nicht verknüpft.")
    start = _date(fields.get("date"), "Beginn")
    if start is None:
        raise ApplyError("Datum fehlt.")
    end = _date(fields.get("end_date"), "Ende")
    if end is not None and end < start:
        end = None  # unplausibel in MPF erfasst: nur den Beginn übernehmen
    binding, event = _bound_object(job, ObjectType.MEMBER_EVENT, external_id)
    created = event is None
    if created:
        event = Event()
    event.member_id = member_binding.object_id
    event.type = _event_type(fields.get("kind"), types)
    event.title = str(fields.get("title") or "").strip()[:200]
    event.datetime = start
    event.end_date = end
    event.text = str(fields.get("notes") or "").strip()  # verschlüsselt, wenn eingeschaltet
    event.save()
    if binding is None:
        _bind(job, ObjectType.MEMBER_EVENT, external_id, event, f"{event.type.name}: {event.title}")
    else:
        _touch(binding)
    return {"status": "created" if created else "updated", "jfm_id": event.pk}


def delete_history(job, external_id):
    """In MPF gelöscht: Werdegang-Eintrag im JF Manager entfernen."""
    with sync_origin(job.pk), transaction.atomic():
        binding = find_binding(job, ObjectType.MEMBER_EVENT, external_id)
        if binding is None:
            return {"status": "unknown"}
        if binding.content_object is not None:
            binding.content_object.delete()
        binding.delete()
        return {"status": "deleted"}
