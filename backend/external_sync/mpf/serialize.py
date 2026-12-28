"""Kanonische Darstellung der synchronisierten JF-Manager-Objekte (gleiches Format in beide Richtungen)."""

from datetime import date, datetime

from catalogs.models import ValueListEntry
from contacts.models import Contact, Place
from departments.models import Department
from equipment.models import Asset, AssetInspection, InspectionType, VehicleLogEntry
from external_sync.models import SyncBinding
from members.models import Attachment, Event, Group, Member, Parent
from operations.models import Briefing
from qualifications.models import Qualification, QualificationType
from servicebook.models import Service

MEMBER_FIELDS = (
    "name",
    "lastname",
    "gender",
    "birthday",
    "email",
    "street",
    "zip_code",
    "city",
    "phone",
    "mobile",
    "joined",
    "left_at",
    "identityCardNumber",
    "member_number",
    "rank",
    "fit_for_duty",
    "fit_for_respiratory",
    "fit_for_exercise",
    "notes",
)
PARENT_FIELDS = ("name", "lastname", "email", "street", "zip_code", "city", "phone", "mobile")
GROUP_FIELDS = ("name",)
DEPARTMENT_FIELDS = ("name", "kind")

MODEL_BY_TYPE = {
    SyncBinding.ObjectType.MEMBER: Member,
    SyncBinding.ObjectType.PARENT: Parent,
    SyncBinding.ObjectType.GROUP: Group,
    SyncBinding.ObjectType.DEPARTMENT: Department,
    SyncBinding.ObjectType.SERVICE: Service,
    SyncBinding.ObjectType.ATTACHMENT: Attachment,
    SyncBinding.ObjectType.ASSET: Asset,
    SyncBinding.ObjectType.ASSET_INSPECTION: AssetInspection,
    SyncBinding.ObjectType.QUALIFICATION: Qualification,
    SyncBinding.ObjectType.QUALIFICATION_TYPE: QualificationType,
    SyncBinding.ObjectType.MEMBER_EVENT: Event,
    SyncBinding.ObjectType.INSPECTION_TYPE: InspectionType,
    SyncBinding.ObjectType.VALUE_LIST: ValueListEntry,
    SyncBinding.ObjectType.VEHICLE_LOG: VehicleLogEntry,
    SyncBinding.ObjectType.CONTACT: Contact,
    SyncBinding.ObjectType.PLACE: Place,
    SyncBinding.ObjectType.BRIEFING: Briefing,
}
FIELDS_BY_TYPE = {
    SyncBinding.ObjectType.MEMBER: MEMBER_FIELDS,
    SyncBinding.ObjectType.PARENT: PARENT_FIELDS,
    SyncBinding.ObjectType.GROUP: GROUP_FIELDS,
    SyncBinding.ObjectType.DEPARTMENT: DEPARTMENT_FIELDS,
    SyncBinding.ObjectType.SERVICE: ("place", "topic", "description"),
}


def canonical(value):
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return value


def member_functions(member, today=None):
    """Aktive Sonderaufgaben (MPF: Funktionen) als sortierte, eindeutige Namensliste."""
    from django.db.models import Q
    from django.utils import timezone

    from qualifications.models import SpecialTask

    today = today or timezone.localdate()
    names = (
        SpecialTask.objects.filter(member=member, start_date__lte=today)
        .filter(Q(end_date__isnull=True) | Q(end_date__gt=today))
        .values_list("task__name", flat=True)
    )
    return sorted({name.strip() for name in names if name and name.strip()}, key=str.casefold)


def serialize(object_type, obj, job=None):
    if object_type == SyncBinding.ObjectType.SERVICE:
        from .exercises import serialize_service

        return serialize_service(obj, job)
    if object_type == SyncBinding.ObjectType.ATTACHMENT:
        from .documents import serialize_attachment

        return serialize_attachment(obj, job)
    if object_type == SyncBinding.ObjectType.ASSET:
        from .equipment import serialize_asset

        return serialize_asset(obj, job)
    if object_type == SyncBinding.ObjectType.ASSET_INSPECTION:
        from .equipment import serialize_inspection

        return serialize_inspection(obj, job)
    if object_type == SyncBinding.ObjectType.QUALIFICATION:
        from .records import serialize_qualification

        return serialize_qualification(obj, job)
    if object_type == SyncBinding.ObjectType.MEMBER_EVENT:
        from .records import serialize_event

        return serialize_event(obj, job)
    if object_type == SyncBinding.ObjectType.QUALIFICATION_TYPE:
        from .records import serialize_qualification_type

        return serialize_qualification_type(obj, job)
    if object_type == SyncBinding.ObjectType.INSPECTION_TYPE:
        from .catalogs import serialize_inspection_type

        return serialize_inspection_type(obj, job)
    if object_type == SyncBinding.ObjectType.VALUE_LIST:
        from .catalogs import serialize_value

        return serialize_value(obj, job)
    if object_type == SyncBinding.ObjectType.VEHICLE_LOG:
        from .vehicle_log import serialize_vehicle_log

        return serialize_vehicle_log(obj, job)
    if object_type == SyncBinding.ObjectType.CONTACT:
        from .contacts import serialize_contact

        return serialize_contact(obj, job)
    if object_type == SyncBinding.ObjectType.PLACE:
        from .contacts import serialize_place

        return serialize_place(obj, job)
    if object_type == SyncBinding.ObjectType.BRIEFING:
        from .briefings import serialize_briefing

        return serialize_briefing(obj, job)
    fields = {name: canonical(getattr(obj, name)) for name in FIELDS_BY_TYPE[object_type]}
    if object_type == SyncBinding.ObjectType.MEMBER:
        from members.services.groups import latest_group

        group = latest_group(obj)  # MPF kennt nur eine Gruppe je Person
        fields["group"] = group.name if group else ""
        fields["departments"] = sorted(obj.departments.values_list("id", flat=True))
        fields["functions"] = member_functions(obj)
    elif object_type == SyncBinding.ObjectType.PARENT:
        fields["children"] = sorted(obj.children.values_list("id", flat=True))
    elif object_type == SyncBinding.ObjectType.GROUP:
        fields["department"] = obj.department_id
    updated_at = getattr(obj, "updated_at", None)
    return {"jfm_id": obj.pk, "updated_at": canonical(updated_at), "fields": fields}
