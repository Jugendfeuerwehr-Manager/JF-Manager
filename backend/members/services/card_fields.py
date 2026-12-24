"""Fields on the member cards of the phone list, per organisation and department (issue #70).

Name, picture, status and the call button are always there; one or two fields are chosen here.
A field is a column key of the member table. The choice grants nothing: the list endpoint still
leaves out what the reader may not see.
"""

from django.db import transaction
from rest_framework.exceptions import ValidationError

from members.models import MemberCardFields
from members.services.extra_fields import definitions_for
from qualifications.models import QualificationType

EDIT_PERMISSION = "members.manage_member_table"
MAX_FIELDS = 2
DEFAULT_FIELDS = ("age", "group")
PLAIN_FIELDS = frozenset(
    {
        "age",
        "birthday",
        "gender",
        "canSwimm",
        "group",
        "departments",
        "joined",
        "left_at",
        "mobile",
        "phone",
        "email",
        "city",
        "parents",
        "qualifications",
    }
)


class StaleCardFields(Exception):
    """The row changed since the client read it."""


def _exists(key, department):
    if key in PLAIN_FIELDS:
        return True
    prefix, _, rest = key.partition(".")
    if prefix == "qualification":
        return rest.isdecimal() and len(rest) < 10 and QualificationType.objects.filter(pk=int(rest)).exists()
    if prefix == "extra":
        # The organisation row can only use fields that every department has.
        return definitions_for([department.pk if department else None]).filter(key=rest).exists()
    return False


def _check(fields, department):
    if not 1 <= len(fields) <= MAX_FIELDS or len(set(fields)) != len(fields):
        raise ValidationError({"fields": "Ein oder zwei verschiedene Angaben wählen."})
    if not all(_exists(key, department) for key in fields):
        raise ValidationError({"fields": "Diese Angabe gibt es nicht (mehr)."})


@transaction.atomic
def set_card_fields(*, department, fields, version, user):
    """Store one row; ``fields=None`` removes a department row ("wie Organisation").

    ``version`` is the one the client read (0 while there is no row). The caller has checked the right.
    """
    if department is None and fields is None:
        raise ValidationError({"fields": "Die Organisation braucht eine Auswahl."})
    row = MemberCardFields.objects.select_for_update().filter(department=department).first()
    if version != (row.version if row else 0):
        raise StaleCardFields
    if fields is None:
        if row:
            row.delete()
        return
    _check(fields, department)
    if row is None:
        MemberCardFields.objects.create(department=department, fields=fields, updated_by=user)
        return
    row.fields = fields
    row.updated_by = user
    row.version += 1
    row.save()
