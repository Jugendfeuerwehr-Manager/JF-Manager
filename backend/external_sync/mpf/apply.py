"""Idempotentes Anwenden von Connector-Nachrichten auf die JF-Manager-Daten.

Alle Änderungen laufen unter ``sync_origin``; die Signal-Handler erzeugen dafür keine
Ausgangsereignisse, damit nichts als Echo zurück nach MPF läuft.
"""

from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify

from departments.models import Department
from external_sync.models import SyncBinding
from members.models import Group, Member, Parent

from .origin import sync_origin
from .serialize import FIELDS_BY_TYPE, MODEL_BY_TYPE, serialize

ObjectType = SyncBinding.ObjectType


class ApplyError(Exception):
    """Nachricht ist fachlich nicht anwendbar (wird dem Connector als Fehler gemeldet)."""


class DeleteMode:
    ARCHIVE = "archive"
    DELETE = "delete"
    IGNORE = "ignore"


def job_department_ids(job):
    return set(job.bindings.filter(object_type=ObjectType.DEPARTMENT).values_list("object_id", flat=True))


def find_binding(job, object_type, external_id):
    return job.bindings.filter(object_type=object_type, external_id=external_id).first()


def binding_for_object(job, object_type, obj_id):
    model = MODEL_BY_TYPE[object_type]
    content_type = ContentType.objects.get_for_model(model)
    return job.bindings.filter(object_type=object_type, content_type=content_type, object_id=obj_id).first()


def _bind(job, object_type, external_id, obj, name=""):
    return SyncBinding.objects.create(
        job=job,
        object_type=object_type,
        external_id=external_id,
        external_name=str(name)[:255],
        content_type=ContentType.objects.get_for_model(type(obj)),
        object_id=obj.pk,
        last_seen_at=timezone.now(),
    )


def _unique_department_code(name):
    base = slugify(name)[:44] or "abteilung"
    code = base
    suffix = 2
    while Department.objects.filter(code=code).exists():
        code = f"{base}-{suffix}"
        suffix += 1
    return code


def _follow_rename(department, name, rename_from):
    """In MPF umbenannt: nur übernehmen, wenn die Abteilung im JF Manager noch den bisherigen Namen trägt."""
    if rename_from and name and department.name == rename_from and department.name != name:
        department.name = name[:200]
        department.save(update_fields=["name", "updated_at"])


def ensure_department(job, *, source_key, name, kind, target_department_id=None, auto_create=True, rename_from=""):
    """Ordnet eine MPF-Quelle (Personenart und Abteilung) einer JF-Manager-Abteilung zu."""
    if kind not in Department.Kind.values:
        raise ApplyError(f"Unbekannte Abteilungsart '{kind}'.")
    with sync_origin(job.pk), transaction.atomic():
        result = _ensure_department(job, source_key, name, kind, target_department_id, auto_create)
        if rename_from and result["department_id"] and result["status"] == "bound":
            department = Department.objects.filter(pk=result["department_id"]).first()
            if department is not None:
                _follow_rename(department, name, rename_from)
        return result


def _ensure_department(job, source_key, name, kind, target_department_id, auto_create):
    binding = find_binding(job, ObjectType.DEPARTMENT, source_key)
    if target_department_id:
        department = Department.objects.filter(pk=target_department_id).first()
        if department is None:
            raise ApplyError(f"Abteilung {target_department_id} existiert nicht.")
        if binding and binding.object_id != department.pk:
            binding.object_id = department.pk
            binding.save(update_fields=["object_id", "updated_at"])
        if binding is None:
            _bind(job, ObjectType.DEPARTMENT, source_key, department, name)
        return {"status": "bound", "department_id": department.pk}
    if binding and Department.objects.filter(pk=binding.object_id).exists():
        binding.last_seen_at = timezone.now()
        binding.save(update_fields=["last_seen_at", "updated_at"])
        return {"status": "bound", "department_id": binding.object_id}
    if not auto_create:
        return {"status": "unmapped", "department_id": None}
    if binding:
        binding.delete()  # Abteilung wurde im JF Manager gelöscht: neu anlegen
    department = Department.objects.create(name=name[:200], kind=kind, code=_unique_department_code(name))
    _bind(job, ObjectType.DEPARTMENT, source_key, department, name)
    return {"status": "created", "department_id": department.pk}


def _assign_fields(obj, object_type, fields):
    allowed = FIELDS_BY_TYPE[object_type]
    for key, raw in fields.items():
        if key not in allowed:
            continue
        field = obj._meta.get_field(key)
        value = raw
        if value is None and not field.null:
            value = ""
        try:
            value = field.to_python(value)
        except ValidationError as exc:
            raise ApplyError(f"{key}: {'; '.join(exc.messages)}") from exc
        if field.max_length and value and len(value) > field.max_length:
            raise ApplyError(f"{key}: Wert länger als {field.max_length} Zeichen.")
        if field.choices and value not in ("", None) and value not in {choice for choice, _ in field.choices}:
            raise ApplyError(f"{key}: ungültiger Wert '{value}'.")
        setattr(obj, key, value)


def _set_member_group(member, group_name, department_id):
    if not group_name:
        member.group = None
        return
    department_id = department_id or member.departments.values_list("id", flat=True).first()
    group, _ = Group.objects.get_or_create(name=group_name[:200], department_id=department_id)
    member.group = group


def _set_member_functions(member, names):
    """MPF-Funktionen ↔ aktive Sonderaufgaben: fehlende ab heute beginnen, entfallene heute beenden."""
    from qualifications.models import SpecialTask, SpecialTaskType

    from .serialize import member_functions

    if isinstance(names, str):
        names = names.splitlines()
    wanted = {str(n).strip()[:200]: None for n in names or () if str(n).strip()}
    today = timezone.localdate()
    current = set(member_functions(member, today))
    wanted_folded = {n.casefold() for n in wanted}
    for name in wanted:
        if name.casefold() in {c.casefold() for c in current}:
            continue
        task_type = SpecialTaskType.objects.filter(name__iexact=name).first() or SpecialTaskType.objects.create(
            name=name
        )
        SpecialTask.objects.create(task=task_type, member=member, start_date=today)
    for task in SpecialTask.objects.filter(member=member, start_date__lte=today).select_related("task"):
        if task.end_date is not None and task.end_date <= today:
            continue
        if task.task.name.strip().casefold() not in wanted_folded:
            # Am selben Tag begonnen: ganz entfernen statt eines leeren Zeitraums.
            if task.start_date >= today:
                task.delete()
            else:
                task.end_date = today
                task.save(update_fields=["end_date"])


def apply_upsert(job, object_type, external_id, fields, *, department_id=None, allow_create=True):
    if object_type == ObjectType.SERVICE:
        from .exercises import apply_service

        return apply_service(job, external_id, fields, department_id=department_id, allow_create=allow_create)
    if object_type not in (ObjectType.MEMBER, ObjectType.PARENT):
        raise ApplyError(f"Objekttyp '{object_type}' wird nicht direkt angewendet.")
    if department_id and department_id not in job_department_ids(job):
        raise ApplyError(f"Abteilung {department_id} ist diesem Job nicht zugeordnet.")
    with sync_origin(job.pk), transaction.atomic():
        binding = find_binding(job, object_type, external_id)
        obj = binding.content_object if binding else None
        if binding and obj is None:
            binding.delete()  # Objekt wurde im JF Manager gelöscht
            binding = None
        created = obj is None
        if created and not allow_create:
            return {"status": "skipped", "jfm_id": None}
        if created:
            obj = MODEL_BY_TYPE[object_type]()
        _assign_fields(obj, object_type, fields)
        obj.save()
        if object_type == ObjectType.MEMBER:
            if department_id:
                obj.departments.add(department_id)
            if "group" in fields:
                _set_member_group(obj, fields.get("group") or "", department_id)
                obj.save(update_fields=["group", "updated_at"])
            if "functions" in fields:
                _set_member_functions(obj, fields.get("functions"))
        else:
            _apply_parent_children(job, obj, fields.get("children_external_ids"))
        if created:
            _bind(job, object_type, external_id, obj, str(obj))
        else:
            binding.is_deleted_in_source = False
            binding.last_seen_at = timezone.now()
            binding.save(update_fields=["is_deleted_in_source", "last_seen_at", "updated_at"])
        return {"status": "created" if created else "updated", "jfm_id": obj.pk, "state": serialize(object_type, obj)}


def _apply_parent_children(job, parent, child_external_ids):
    if child_external_ids is None:
        return
    member_ct = ContentType.objects.get_for_model(Member)
    ids = job.bindings.filter(
        object_type=ObjectType.MEMBER, content_type=member_ct, external_id__in=child_external_ids
    ).values_list("object_id", flat=True)
    parent.children.add(*ids)


def apply_delete(job, object_type, external_id, mode=DeleteMode.ARCHIVE):
    with sync_origin(job.pk), transaction.atomic():
        binding = find_binding(job, object_type, external_id)
        if binding is None:
            return {"status": "unknown"}
        obj = binding.content_object
        if mode == DeleteMode.IGNORE or obj is None:
            binding.is_deleted_in_source = True
            binding.save(update_fields=["is_deleted_in_source", "updated_at"])
            return {"status": "ignored"}
        if mode == DeleteMode.DELETE:
            obj.delete()
            binding.delete()
            return {"status": "deleted"}
        # Archivieren: Mitglied erhält ein Austrittsdatum; Dienste bleiben mit ihrer Anwesenheit erhalten.
        if isinstance(obj, Member) and obj.left_at is None:
            obj.left_at = timezone.localdate()
            obj.save(update_fields=["left_at", "updated_at"])
        binding.is_deleted_in_source = True
        binding.save(update_fields=["is_deleted_in_source", "updated_at"])
        return {"status": "archived", "jfm_id": obj.pk}


def bind_existing(job, object_type, jfm_id, external_id):
    """Verknüpft ein im JF Manager angelegtes Objekt mit dem neu angelegten MPF-Datensatz."""
    model = MODEL_BY_TYPE.get(object_type)
    if model is None:
        raise ApplyError(f"Unbekannter Objekttyp '{object_type}'.")
    obj = model.objects.filter(pk=jfm_id).first()
    if obj is None:
        raise ApplyError(f"{object_type} {jfm_id} existiert nicht.")
    with transaction.atomic():
        existing = find_binding(job, object_type, external_id)
        if existing and existing.object_id == obj.pk:
            return {"status": "bound", "jfm_id": obj.pk}
        if existing:
            raise ApplyError(f"Externe ID {external_id} ist bereits anders verknüpft.")
        if binding_for_object(job, object_type, obj.pk):
            raise ApplyError(f"{object_type} {jfm_id} ist bereits verknüpft.")
        _bind(job, object_type, external_id, obj, str(obj))
        return {"status": "bound", "jfm_id": obj.pk}


def snapshot(job, object_type, since=None):
    """Aktueller JF-Manager-Stand aller Objekte im Geltungsbereich des Jobs (Cache-Aufbau im Connector)."""
    if object_type == ObjectType.SERVICE:
        from datetime import date

        from .exercises import services_snapshot

        return services_snapshot(job, date.fromisoformat(since) if since else None)
    if object_type == ObjectType.MEMBER:
        department_ids = job_department_ids(job)
        queryset = Member.objects.filter(departments__in=department_ids).distinct()
    elif object_type == ObjectType.PARENT:
        department_ids = job_department_ids(job)
        queryset = Parent.objects.filter(children__departments__in=department_ids).distinct()
    else:
        raise ApplyError(f"Snapshot für '{object_type}' nicht unterstützt.")
    model = MODEL_BY_TYPE[object_type]
    content_type = ContentType.objects.get_for_model(model)
    bindings = {
        object_id: (external_id, deleted)
        for object_id, external_id, deleted in job.bindings.filter(
            object_type=object_type, content_type=content_type
        ).values_list("object_id", "external_id", "is_deleted_in_source")
    }
    items = []
    for obj in queryset.select_related("group") if object_type == ObjectType.MEMBER else queryset:
        data = serialize(object_type, obj)
        external_id, deleted = bindings.get(obj.pk, ("", False))
        data["external_id"] = external_id
        # In MPF gelöscht (archiviert): weder neu verknüpfen noch erneut in MPF anlegen.
        data["source_deleted"] = deleted
        items.append(data)
    return items
