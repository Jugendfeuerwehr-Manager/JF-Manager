"""Change-Capture: Änderungen an Mitgliedern, Eltern, Gruppen und Abteilungen werden nach dem Commit
als ``SyncOutboxEvent`` für jeden aktiven MPF-Job abgelegt, in dessen Geltungsbereich sie liegen.

Änderungen, die der Connector selbst anwendet (``sync_origin``), werden nicht erfasst.
"""

import logging

from django.contrib.contenttypes.models import ContentType
from django.db import transaction
from django.db.models.signals import m2m_changed, post_delete, post_save, pre_save
from django.dispatch import receiver

from departments.models import Department
from external_sync.models import SyncBinding, SyncJob, SyncOutboxEvent
from members.models import Attachment, Group, Member, Parent

from .origin import current_sync_origin
from .serialize import MODEL_BY_TYPE, serialize

logger = logging.getLogger(__name__)
ObjectType = SyncBinding.ObjectType
TYPE_BY_MODEL = {model: object_type for object_type, model in MODEL_BY_TYPE.items()}


def _active_jobs():
    return list(SyncJob.objects.filter(provider=SyncJob.Provider.MPF, enabled=True))


def _department_ids(job):
    return set(job.bindings.filter(object_type=ObjectType.DEPARTMENT).values_list("object_id", flat=True))


def _external_id(job, object_type, obj_id):
    content_type = ContentType.objects.get_for_model(MODEL_BY_TYPE[object_type])
    return (
        job.bindings.filter(object_type=object_type, content_type=content_type, object_id=obj_id)
        .values_list("external_id", flat=True)
        .first()
        or ""
    )


def _in_scope(job, object_type, obj, external_id):
    if external_id:
        return True
    if object_type == ObjectType.ATTACHMENT:  # nur Anhänge an verknüpften Prüfungen/Mitgliedern
        from .documents import attachment_owner

        return attachment_owner(job, obj) is not None
    if object_type == ObjectType.ASSET:  # neu im JF Manager angelegt (Phase H): in MPF anlegen
        from .equipment import asset_in_scope

        return asset_in_scope(job, obj)
    if object_type == ObjectType.ASSET_INSPECTION:
        from .equipment import inspection_in_scope

        return inspection_in_scope(job, obj)
    if object_type == ObjectType.QUALIFICATION:
        from .records import qualification_in_scope

        return qualification_in_scope(job, obj)
    if object_type == ObjectType.MEMBER_EVENT:
        from .records import event_in_scope

        return event_in_scope(job, obj)
    if object_type == ObjectType.INSPECTION_TYPE:  # Stammdaten (Phase H): neue Prüfarten in MPF anlegen
        from .catalogs import inspection_type_in_scope

        return inspection_type_in_scope(job, obj)
    if object_type in (ObjectType.VALUE_LIST, ObjectType.CONTACT, ObjectType.PLACE):
        return True  # organisationsweite Stammdaten
    if object_type == ObjectType.VEHICLE_LOG:
        from .vehicle_log import vehicle_log_in_scope

        return vehicle_log_in_scope(job, obj)
    if object_type == ObjectType.QUALIFICATION_TYPE:
        from .records import qualification_type_in_scope

        return qualification_type_in_scope(job, obj)
    if object_type == ObjectType.BRIEFING:
        from .briefings import briefing_in_scope

        return briefing_in_scope(job, obj)
    if object_type == ObjectType.DEPARTMENT:  # neu im JF Manager angelegt → MPF-Abteilung anlegen
        from .departments import department_in_scope

        return department_in_scope(job, obj)
    departments = _department_ids(job)
    if not departments:
        return False
    if object_type == ObjectType.MEMBER:
        return obj.departments.filter(id__in=departments).exists()
    if object_type == ObjectType.PARENT:
        return obj.children.filter(departments__in=departments).exists()
    if object_type in (ObjectType.GROUP, ObjectType.SERVICE):
        return obj.department_id in departments
    return obj.pk in departments


def _flush(object_type, obj_id, deleted_external):
    model = MODEL_BY_TYPE[object_type]
    obj = None if deleted_external is not None else model.objects.filter(pk=obj_id).first()
    for job in _active_jobs():
        try:
            _emit(job, object_type, obj_id, obj, deleted_external)
        except Exception:  # Sync darf das Speichern im JF Manager nie scheitern lassen
            logger.exception("Ausgangsereignis für %s %s konnte nicht erzeugt werden", object_type, obj_id)


def _emit(job, object_type, obj_id, obj, deleted_external):
    if deleted_external is not None:
        external_id = deleted_external.get(job.pk, "")
        if not external_id:
            return
        SyncOutboxEvent.objects.create(
            job=job,
            object_type=object_type,
            object_id=obj_id,
            external_id=external_id,
            operation=SyncOutboxEvent.Operation.DELETE,
        )
        return
    if obj is None:
        return
    external_id = _external_id(job, object_type, obj_id)
    if not _in_scope(job, object_type, obj, external_id):
        return
    payload = serialize(object_type, obj, job)
    last_pending = (
        SyncOutboxEvent.objects.filter(job=job, object_type=object_type, object_id=obj_id, acked_at__isnull=True)
        .order_by("-id")
        .first()
    )
    if last_pending and last_pending.payload.get("fields") == payload["fields"]:
        return  # mehrere Speichervorgänge im selben Request: nur ein Ereignis
    SyncOutboxEvent.objects.create(
        job=job,
        object_type=object_type,
        object_id=obj_id,
        external_id=external_id,
        operation=SyncOutboxEvent.Operation.UPSERT,
        payload=payload,
    )


def _queue(object_type, obj_id, deleted_external=None):
    if current_sync_origin() is not None:
        return
    # Ein Callback je Änderung: bei Rollback verwirft Django ihn, nichts bleibt hängen.
    transaction.on_commit(lambda: _flush(object_type, obj_id, deleted_external))


def _model_saved(sender, instance, raw=False, **kwargs):
    if raw:
        return
    _queue(TYPE_BY_MODEL[sender], instance.pk)


def _model_deleted(sender, instance, **kwargs):
    if current_sync_origin() is not None:
        return
    object_type = TYPE_BY_MODEL[sender]
    external = {}
    for job in _active_jobs():
        external_id = _external_id(job, object_type, instance.pk)
        if external_id:
            external[job.pk] = external_id
    if external:
        _queue(object_type, instance.pk, deleted_external=external)


for _model in (Member, Parent, Group, Department):
    post_save.connect(_model_saved, sender=_model, dispatch_uid=f"mpf_save_{_model.__name__}")
    post_delete.connect(_model_deleted, sender=_model, dispatch_uid=f"mpf_delete_{_model.__name__}")


def _connect_departments():
    """Abteilung umbenannt: Schwesterabteilungen derselben MPF-Abteilung (andere Personenart) nachziehen."""
    from .departments import remember_name, rename_siblings

    pre_save.connect(remember_name, sender=Department, dispatch_uid="mpf_department_previous_name")
    post_save.connect(rename_siblings, sender=Department, dispatch_uid="mpf_department_siblings")


_connect_departments()


@receiver(m2m_changed, sender=Member.groups.through, dispatch_uid="mpf_member_groups")
@receiver(m2m_changed, sender=Member.departments.through, dispatch_uid="mpf_member_departments")
def _member_departments_changed(sender, instance, action, reverse, pk_set, **kwargs):
    if action not in {"post_add", "post_remove", "post_clear"}:
        return
    if reverse:  # department.members.add(...) / group.members.add(...)
        for member_id in pk_set or ():
            _queue(ObjectType.MEMBER, member_id)
        return
    _queue(ObjectType.MEMBER, instance.pk)


def _special_task_changed(sender, instance, raw=False, **kwargs):
    """Sonderaufgaben sind in MPF die Funktionen der Person: als Änderung des Mitglieds melden."""
    if raw or not instance.member_id:
        return
    _queue(ObjectType.MEMBER, instance.member_id)


def _connect_special_tasks():
    from qualifications.models import SpecialTask

    post_save.connect(_special_task_changed, sender=SpecialTask, dispatch_uid="mpf_special_task_save")
    post_delete.connect(_special_task_changed, sender=SpecialTask, dispatch_uid="mpf_special_task_delete")


_connect_special_tasks()


def _service_part_changed(sender, instance, raw=False, **kwargs):
    """Anwesenheit (Mitglieder/Betreuer) gehört zur Übung: Dienst als geändert melden."""
    if raw or not instance.service_id or current_sync_origin() is not None:
        return
    from django.utils import timezone

    from servicebook.models import Service

    Service.objects.filter(pk=instance.service_id).update(updated_at=timezone.now())
    _queue(ObjectType.SERVICE, instance.service_id)


def _service_leaders_changed(sender, instance, action, reverse, pk_set, **kwargs):
    if action in {"post_add", "post_remove", "post_clear"} and not reverse:
        _queue(ObjectType.SERVICE, instance.pk)


def _connect_services():
    from servicebook.models import Attendance, Service, StaffAttendance

    post_save.connect(_model_saved, sender=Service, dispatch_uid="mpf_save_Service")
    post_delete.connect(_model_deleted, sender=Service, dispatch_uid="mpf_delete_Service")
    for model in (Attendance, StaffAttendance):
        post_save.connect(_service_part_changed, sender=model, dispatch_uid=f"mpf_save_{model.__name__}")
        post_delete.connect(_service_part_changed, sender=model, dispatch_uid=f"mpf_delete_{model.__name__}")
    m2m_changed.connect(
        _service_leaders_changed, sender=Service.operations_manager.through, dispatch_uid="mpf_service_leaders"
    )


_connect_services()


def _attachment_deleted(sender, instance, **kwargs):
    """Nur gezielt gelöschte Anhänge melden: verschwindet der Besitzer mit (z. B. Prüfung gelöscht), bleibt das
    Dokument in MPF an seiner Prüfung/Person hängen."""
    if current_sync_origin() is not None:
        return
    external = {}
    for job in _active_jobs():
        external_id = _external_id(job, ObjectType.ATTACHMENT, instance.pk)
        if external_id:
            external[job.pk] = external_id
    if not external:
        return
    owner_model = instance.content_type.model_class()
    owner_id, attachment_id = instance.object_id, instance.pk  # pk ist nach dem Löschen None

    def flush():
        if owner_model is not None and owner_model.objects.filter(pk=owner_id).exists():
            _flush(ObjectType.ATTACHMENT, attachment_id, external)

    transaction.on_commit(flush)


# Dokumente: Upload/Änderung/Löschen im JF Manager → MPF-DMS (Phase C)
post_save.connect(_model_saved, sender=Attachment, dispatch_uid="mpf_save_Attachment")
post_delete.connect(_attachment_deleted, sender=Attachment, dispatch_uid="mpf_delete_Attachment")


def _connect_equipment():
    """Geräte & PSA: Ausgabe/Rücknahme und Pflege im JF Manager → MPF (Phase D)."""
    from equipment.models import Asset, AssetInspection, VehicleLogEntry

    post_save.connect(_model_saved, sender=Asset, dispatch_uid="mpf_save_Asset")
    # Prüfung erfassen (Phase F): Ergebnis und Messwerte → <G>_PRUEF
    post_save.connect(_model_saved, sender=AssetInspection, dispatch_uid="mpf_save_AssetInspection")
    # Fahrten, Tanken, Betriebsstunden, Mängel (Punkt 3) → FZG_FAHRT/TANK/BETRIEB/MANGEL; Löschen auch
    post_save.connect(_model_saved, sender=VehicleLogEntry, dispatch_uid="mpf_save_VehicleLogEntry")
    post_delete.connect(_model_deleted, sender=VehicleLogEntry, dispatch_uid="mpf_delete_VehicleLogEntry")
    post_delete.connect(_drop_log_bindings, sender=VehicleLogEntry, dispatch_uid="mpf_unbind_VehicleLogEntry")


def _drop_log_bindings(sender, instance, **kwargs):
    """Gelöschter Fahrzeugbuch-Eintrag: Verknüpfung nach dem Löschereignis entfernen (keine verwaisten Bindungen)."""
    entry_id = instance.pk
    transaction.on_commit(
        lambda: SyncBinding.objects.filter(object_type=ObjectType.VEHICLE_LOG, object_id=entry_id).delete()
    )


_connect_equipment()


def _record_deleted(sender, instance, **kwargs):
    """Nachweis/Werdegang gezielt gelöscht → Zeile in MPF löschen. Wird das Mitglied selbst gelöscht
    (Kaskade), bleibt MPF unverändert; dort wird die Person archiviert, nicht ihre Historie gelöscht."""
    if current_sync_origin() is not None:
        return
    object_type = TYPE_BY_MODEL[sender]
    external = {}
    for job in _active_jobs():
        external_id = _external_id(job, object_type, instance.pk)
        if external_id:
            external[job.pk] = external_id
    if not external:
        return
    member_id, record_id = instance.member_id, instance.pk

    def flush():
        if member_id and Member.objects.filter(pk=member_id).exists():
            _flush(object_type, record_id, external)

    transaction.on_commit(flush)


def _connect_records():
    """Lehrgänge, Leistungsabzeichen, Prüfungen und Werdegang im JF Manager pflegen → MPF."""
    from members.models import Event
    from qualifications.models import Qualification

    for model in (Qualification, Event):
        post_save.connect(_model_saved, sender=model, dispatch_uid=f"mpf_save_{model.__name__}")
        post_delete.connect(_record_deleted, sender=model, dispatch_uid=f"mpf_delete_{model.__name__}")


_connect_records()


def _connect_catalogs():
    """Stammdaten (Phase H): Prüfarten und Auswahllisten im JF Manager pflegen → MPF."""
    from catalogs.models import ValueListEntry
    from equipment.models import InspectionType
    from qualifications.models import QualificationType

    # Nachweisarten (Teil 4): Lehrgänge → PAR_LEHRG, Abzeichen/Wettkämpfe → PAR_WETTK, Prüfungen → PAR_PRUEF (PER)
    for model in (InspectionType, ValueListEntry, QualificationType):
        post_save.connect(_model_saved, sender=model, dispatch_uid=f"mpf_save_{model.__name__}")
        post_delete.connect(_model_deleted, sender=model, dispatch_uid=f"mpf_delete_{model.__name__}")


_connect_catalogs()


def _contact_person_changed(sender, instance, raw=False, **kwargs):
    """Ansprechpersonen gehören zur Adresse: Adresse als geändert melden."""
    if raw or not instance.contact_id:
        return
    _queue(ObjectType.CONTACT, instance.contact_id)


def _connect_contacts():
    """Adressbuch (Phase I): Adressen/Lieferanten → ADR_STAMM/LIF_STAMM, Orte → PAR_ORT."""
    from contacts.models import Contact, ContactPerson, Place

    for model in (Contact, Place):
        post_save.connect(_model_saved, sender=model, dispatch_uid=f"mpf_save_{model.__name__}")
        post_delete.connect(_model_deleted, sender=model, dispatch_uid=f"mpf_delete_{model.__name__}")
    post_save.connect(_contact_person_changed, sender=ContactPerson, dispatch_uid="mpf_save_ContactPerson")
    post_delete.connect(_contact_person_changed, sender=ContactPerson, dispatch_uid="mpf_delete_ContactPerson")


_connect_contacts()


def _briefing_part_changed(sender, instance, raw=False, **kwargs):
    """Teilnahme/Rückmeldung bzw. behandeltes Gerät gehört zur Einweisung: Einweisung als geändert melden."""
    if raw or not instance.briefing_id:
        return
    _queue(ObjectType.BRIEFING, instance.briefing_id)


def _connect_briefings():
    """Einweisungen (Phase K) → EIW_STAMM/EIW_PERS/EIW_MAT."""
    from operations.models import Briefing, BriefingMaterial, BriefingParticipant

    post_save.connect(_model_saved, sender=Briefing, dispatch_uid="mpf_save_Briefing")
    post_delete.connect(_model_deleted, sender=Briefing, dispatch_uid="mpf_delete_Briefing")
    for model in (BriefingParticipant, BriefingMaterial):
        post_save.connect(_briefing_part_changed, sender=model, dispatch_uid=f"mpf_save_{model.__name__}")
        post_delete.connect(_briefing_part_changed, sender=model, dispatch_uid=f"mpf_delete_{model.__name__}")


_connect_briefings()


def _connect_award_rules():
    """Regeln für Ehrungen/Beförderungen im JF Manager gepflegt → PAR_EHR/PAR_BEFOERD (eigene Ereignisse, s. awards)."""
    from awards.models import AwardRule

    from .awards import rule_deleted, rule_saved

    post_save.connect(rule_saved, sender=AwardRule, dispatch_uid="mpf_save_AwardRule")
    post_delete.connect(rule_deleted, sender=AwardRule, dispatch_uid="mpf_delete_AwardRule")


_connect_award_rules()


@receiver(m2m_changed, sender=Parent.children.through, dispatch_uid="mpf_parent_children")
def _parent_children_changed(sender, instance, action, reverse, pk_set, **kwargs):
    if action not in {"post_add", "post_remove", "post_clear"}:
        return
    if reverse:
        return
    _queue(ObjectType.PARENT, instance.pk)
