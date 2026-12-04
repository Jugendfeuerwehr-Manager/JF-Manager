"""Übungen: MP-FEUER ``UPE/UJU/UKI_STAMM`` (+ Teilnehmer, Ausbilder) ↔ ``servicebook.Service``.

Kanonische Darstellung (gleich in beide Richtungen):
- ``start``/``end``: lokale Zeit ``YYYY-MM-DDTHH:MM``; ``place``, ``topic``, ``description``
- ``leaders``: Namen der Übungsleitung (nur JF Manager → MP-FEUER, ``*_LEITUNG`` ist Freitext)
- ``attendance``: ``{Mitglieds-External-ID: "A" | "E"}``; „F“ (unentschuldigt) kennt MP-FEUER nicht und bleibt lokal
- ``staff``: Mitglieds-External-IDs der anwesenden Betreuer; Brücke Benutzer ↔ Mitglied ist die bestätigte
  Konto-Verknüpfung (``portal.AccountLink``)
"""

from datetime import datetime

from django.contrib.contenttypes.models import ContentType
from django.db import transaction
from django.utils import timezone

from external_sync.models import SyncBinding
from members.models import Member
from servicebook.models import Attendance, Service, StaffAttendance

from .apply import ApplyError, _assign_fields, _bind, find_binding, job_department_ids
from .origin import sync_origin

ObjectType = SyncBinding.ObjectType
SERVICE_FIELDS = ("place", "topic", "description")
TIME_FORMAT = "%Y-%m-%dT%H:%M"


def _local(value):
    return timezone.localtime(value).strftime(TIME_FORMAT) if value else None


def _parse(value, label):
    try:
        return timezone.make_aware(datetime.strptime(str(value), TIME_FORMAT))
    except (TypeError, ValueError) as exc:
        raise ApplyError(f"{label}: ungültige Zeit '{value}'.") from exc


def _member_external_ids(job):
    member_ct = ContentType.objects.get_for_model(Member)
    return dict(
        job.bindings.filter(object_type=ObjectType.MEMBER, content_type=member_ct).values_list(
            "object_id", "external_id"
        )
    )


def _linked_users(member_ids):
    """Benutzer ↔ Mitglied über bestätigte Konto-Verknüpfungen."""
    from portal.models import AccountLink

    return dict(
        AccountLink.objects.filter(member_id__in=member_ids, status=AccountLink.Status.CONFIRMED).values_list(
            "user_id", "member_id"
        )
    )


def serialize_service(service, job=None):
    external = _member_external_ids(job) if job else {}

    def key(member_id):
        return external.get(member_id) or (f"jfm:{member_id}" if not job else None)

    attendance = {}
    for member_id, state in Attendance.objects.filter(service=service, state__in=["A", "E"]).values_list(
        "person_id", "state"
    ):
        if key(member_id):
            attendance[key(member_id)] = state
    staff_users = list(service.staff_attendances.filter(state="A").values_list("person_id", flat=True))
    from portal.models import AccountLink

    staff_members = AccountLink.objects.filter(
        user_id__in=staff_users, status=AccountLink.Status.CONFIRMED, member__isnull=False
    ).values_list("member_id", flat=True)
    staff = sorted(k for k in (key(m) for m in staff_members) if k)
    leaders = sorted((user.get_full_name() or user.username) for user in service.operations_manager.all())
    return {
        "jfm_id": service.pk,
        "updated_at": service.updated_at.isoformat() if service.updated_at else None,
        "fields": {
            "start": _local(service.start),
            "end": _local(service.end),
            "place": service.place or "",
            "topic": service.topic or "",
            "description": service.description or "",
            "department": service.department_id,
            "leaders": ", ".join(leaders),
            "attendance": dict(sorted(attendance.items())),
            "staff": staff,
        },
    }


def _member_for(job, external_id):
    binding = find_binding(job, ObjectType.MEMBER, external_id)
    return binding.content_object if binding else None


def _apply_attendance(job, service, changes, unmatched):
    for external_id, state in (changes or {}).items():
        member = _member_for(job, external_id)
        if member is None:
            unmatched.append(external_id)
            continue
        if state in ("A", "E"):
            Attendance.objects.update_or_create(person=member, service=service, defaults={"state": state})
        else:  # in MP-FEUER keine Zeile: anwesend/entschuldigt entfällt, unentschuldigt („F“) bleibt
            Attendance.objects.filter(person=member, service=service, state__in=["A", "E"]).delete()


def _apply_staff(job, service, changes, unmatched):
    for external_id, state in (changes or {}).items():
        member = _member_for(job, external_id)
        user_id = next(iter(_linked_users([member.pk])), None) if member else None
        if user_id is None:
            unmatched.append(external_id)  # Person ohne verknüpftes Benutzerkonto
            continue
        if state == "A":
            StaffAttendance.objects.update_or_create(person_id=user_id, service=service, defaults={"state": "A"})
        else:
            StaffAttendance.objects.filter(person_id=user_id, service=service, state="A").delete()


def apply_service(job, external_id, fields, *, department_id=None, allow_create=True):
    if department_id and department_id not in job_department_ids(job):
        raise ApplyError(f"Abteilung {department_id} ist diesem Job nicht zugeordnet.")
    with sync_origin(job.pk), transaction.atomic():
        binding = find_binding(job, ObjectType.SERVICE, external_id)
        service = binding.content_object if binding else None
        if binding and service is None:
            binding.delete()
            binding = None
        created = service is None
        if created and not allow_create:
            return {"status": "skipped", "jfm_id": None}
        if created:
            if not department_id:
                raise ApplyError("Neue Übung ohne Abteilung.")
            service = Service(department_id=department_id)
        _assign_fields(service, ObjectType.SERVICE, {k: v for k, v in fields.items() if k in SERVICE_FIELDS})
        if "start" in fields:
            service.start = _parse(fields["start"], "Beginn")
        if "end" in fields:
            service.end = _parse(fields["end"], "Ende")
        if created and not service.end and service.start:
            service.end = service.start
        if service.start and service.end and service.end < service.start:
            raise ApplyError("Ende liegt vor dem Beginn.")
        service.save()
        unmatched = []
        _apply_attendance(job, service, fields.get("attendance"), unmatched)
        _apply_staff(job, service, fields.get("staff"), unmatched)
        if created:
            _bind(job, ObjectType.SERVICE, external_id, service, str(service))
        else:
            binding.is_deleted_in_source = False
            binding.last_seen_at = timezone.now()
            binding.save(update_fields=["is_deleted_in_source", "last_seen_at", "updated_at"])
        Service.objects.filter(pk=service.pk).update(updated_at=timezone.now())
        service.refresh_from_db()
        return {
            "status": "created" if created else "updated",
            "jfm_id": service.pk,
            "state": serialize_service(service, job),
            "unmatched": unmatched,
        }


def services_snapshot(job, since=None):
    queryset = Service.objects.filter(department_id__in=job_department_ids(job))
    if since:
        queryset = queryset.filter(start__date__gte=since)
    service_ct = ContentType.objects.get_for_model(Service)
    bindings = {
        object_id: (external_id, deleted)
        for object_id, external_id, deleted in job.bindings.filter(
            object_type=ObjectType.SERVICE, content_type=service_ct
        ).values_list("object_id", "external_id", "is_deleted_in_source")
    }
    items = []
    for service in queryset.prefetch_related("operations_manager"):
        data = serialize_service(service, job)
        data["external_id"], data["source_deleted"] = bindings.get(service.pk, ("", False))
        items.append(data)
    return items
