"""Kanonische Darstellung der synchronisierten JF-Manager-Objekte (gleiches Format in beide Richtungen)."""

from datetime import date, datetime

from departments.models import Department
from external_sync.models import SyncBinding
from members.models import Group, Member, Parent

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
}
FIELDS_BY_TYPE = {
    SyncBinding.ObjectType.MEMBER: MEMBER_FIELDS,
    SyncBinding.ObjectType.PARENT: PARENT_FIELDS,
    SyncBinding.ObjectType.GROUP: GROUP_FIELDS,
    SyncBinding.ObjectType.DEPARTMENT: DEPARTMENT_FIELDS,
}


def canonical(value):
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return value


def serialize(object_type, obj):
    fields = {name: canonical(getattr(obj, name)) for name in FIELDS_BY_TYPE[object_type]}
    if object_type == SyncBinding.ObjectType.MEMBER:
        fields["group"] = obj.group.name if obj.group_id else ""
        fields["departments"] = sorted(obj.departments.values_list("id", flat=True))
    elif object_type == SyncBinding.ObjectType.PARENT:
        fields["children"] = sorted(obj.children.values_list("id", flat=True))
    elif object_type == SyncBinding.ObjectType.GROUP:
        fields["department"] = obj.department_id
    updated_at = getattr(obj, "updated_at", None)
    return {"jfm_id": obj.pk, "updated_at": canonical(updated_at), "fields": fields}
