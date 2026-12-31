"""Values for the placeholders, limited to what the caller may see."""

import re

from django.utils import timezone

from inventory.api.access import filter_item_department_queryset_for_user, visible_item_department_ids
from inventory.models import Stock
from members.field_access import has_member_right, hidden_fields
from members.models import Member, MemberFieldDefinition

from .photos import Photo
from .placeholders import EXTRA, FIELDS, FIELDS_BY_KEY, LISTS_BY_KEY, PHOTO

EXPORT_RIGHTS = ("members.view_member", "members.export_member")
# XML 1.0 allows no other control characters; tabs and form feeds would become markup in docxtpl.
CONTROL = re.compile(r"[\x00-\x09\x0b-\x1f\x7f\ufffe\uffff]")


class MissingRights(Exception):
    def __init__(self, labels):
        super().__init__(", ".join(labels))
        self.labels = labels


class MissingEntries(Exception):
    """The template has fields of its own that the request does not mention."""

    def __init__(self, keys):
        super().__init__(", ".join(keys))
        self.keys = keys


def exportable_members(user, member_ids):
    """The members in the order of the ids, or ``None`` if one is unknown, anonymized or not exportable."""
    members = {
        member.pk: member
        for member in Member.objects.filter(pk__in=member_ids, anonymized_at__isnull=True)
        .select_related("status")
        .prefetch_related("departments", "groups", "parent_set")
    }
    if len(members) != len(set(member_ids)):
        return None
    if not all(_may_export(user, member) for member in members.values()):
        return None
    return [members[pk] for pk in dict.fromkeys(member_ids)]


def _may_export(user, member):
    """Both rights in the same department, as for the spreadsheet export."""
    from departments.mixins import DepartmentScopeViewSetMixin

    scope = DepartmentScopeViewSetMixin()
    departments = [department.pk for department in member.departments.all()] or [None]
    return any(all(scope._has_right_in_department(user, right, pk) for right in EXPORT_RIGHTS) for pk in departments)


def build_contexts(request, members, usage, shared=None, individual=None):
    """One context per member. Raises ``MissingRights`` instead of leaving gaps in a letter.

    ``shared`` and ``individual`` (by member id) hold what the user entered for the template's own fields.
    """
    denied = _denied(request, members, usage)
    if denied:
        raise MissingRights(denied)
    types = dict(MemberFieldDefinition.objects.filter(key__in=usage.extra).values_list("key", "field_type"))
    contexts = [_context(request.user, member, usage, types) for member in members]
    _add_entries(contexts, members, usage.custom, shared or {}, individual or {})
    if usage.photo:
        # Like the photo in the member list, it needs no right beyond seeing the member.
        for number, (member, context) in enumerate(zip(members, contexts, strict=True), start=1):
            context[PHOTO] = Photo(number, member.avatar or None)
    return contexts


def _add_entries(contexts, members, keys, shared, individual):
    """An empty entry is a choice of the user, a missing one means that the browser knew an older template."""
    entries = [{**shared, **individual.get(member.pk, {})} for member in members]
    missing = [key for key in keys if any(key not in entry for entry in entries)]
    if missing:
        raise MissingEntries(missing)
    for context, entry in zip(contexts, entries, strict=True):
        context.update({key: _text(entry[key].strip()) for key in keys})


def _denied(request, members, usage):
    denied = []
    context = {"request": request}
    hidden = set().union(*(hidden_fields(member, context) for member in members))
    denied += [field.label for field in FIELDS if field.key in usage.fields and field.source in hidden]
    cache = {}
    for key, entry in LISTS_BY_KEY.items():
        if key in usage.lists and not _may_read_list(request.user, members, entry, cache):
            denied.append(entry.label)
    return denied


def _may_read_list(user, members, entry, cache):
    if entry.key == "material":
        # Material belongs to the department of the article, not of the member.
        return visible_item_department_ids(user, entry.permission) != set()
    return all(has_member_right(user, member, entry.permission, cache) for member in members)


def _context(user, member, usage, extra_types):
    values = {key: _text(_member_value(member, key)) for key in usage.fields}
    values[EXTRA] = {
        key: _text(_extra_value(member.extra_fields.get(key), field_type)) for key, field_type in extra_types.items()
    }
    for key in usage.lists:
        rows = LIST_ROWS[key](user, member)
        values[key] = [{name: _text(value) for name, value in row.items()} for row in rows]
    return values


def _text(value):
    if value is None:
        return ""
    return CONTROL.sub("", str(value).replace("\r\n", "\n").replace("\t", " "))


def _date(value):
    return value.strftime("%d.%m.%Y") if value else ""


def _member_value(member, key):
    source = FIELDS_BY_KEY[key].source
    if key == "schwimmer":
        return "Ja" if member.canSwimm else "Nein"
    if key in COMPUTED:
        return COMPUTED[key](member)
    return getattr(member, source)


def _extra_value(value, field_type):
    if value is None:
        return ""
    if field_type == MemberFieldDefinition.FieldType.CHECKBOX:
        return "Ja" if value else "Nein"
    if field_type == MemberFieldDefinition.FieldType.DATE:
        year, month, day = str(value).split("-")
        return f"{day}.{month}.{year}"
    if field_type == MemberFieldDefinition.FieldType.NUMBER:
        return str(value).replace(".", ",")
    return value


COMPUTED = {
    "vorname": lambda member: member.name,
    "nachname": lambda member: member.lastname,
    "name": lambda member: member.get_full_name(),
    "geschlecht": lambda member: member.get_gender_display(),
    "geburtsdatum": lambda member: _date(member.birthday),
    "alter": lambda member: member.get_age() if member.birthday else "",
    "eingetreten": lambda member: _date(member.joined),
    "ausgetreten": lambda member: _date(member.left_at),
    "status": lambda member: member.status.name if member.status else "",
    "gruppen": lambda member: ", ".join(sorted(group.name for group in member.groups.all())),
    "abteilungen": lambda member: ", ".join(sorted(department.name for department in member.departments.all())),
    "datum": lambda member: _date(timezone.localdate()),
}


def _parents(user, member):
    return [
        {
            "vorname": parent.name,
            "nachname": parent.lastname,
            "name": parent.get_full_name(),
            "strasse": parent.street,
            "plz": parent.zip_code,
            "ort": parent.city,
            "email": parent.email,
            "telefon": parent.phone,
            "mobil": parent.mobile,
        }
        for parent in sorted(member.parent_set.all(), key=lambda parent: (parent.lastname, parent.name, parent.pk))
    ]


def _material(user, member):
    stocks = Stock.objects.filter(location__member=member, quantity__gt=0).select_related(
        "item__category", "item_variant__parent_item__category"
    )
    rows = []
    for stock in filter_item_department_queryset_for_user(stocks, user, "inventory.view_stock"):
        item = stock.item or stock.item_variant.parent_item
        category = stock.get_category()
        rows.append(
            {
                "artikel": str(stock.get_item_object()),
                "menge": stock.quantity,
                "einheit": item.base_unit,
                "kategorie": category.name if category else "",
                "inventarnummer": item.identifier1,
            }
        )
    return sorted(rows, key=lambda row: row["artikel"])


def _qualifications(user, member):
    return [
        {
            "name": qualification.type.name,
            "erworben": _date(qualification.date_acquired),
            "gueltig_bis": _date(qualification.date_expires),
            "ausgestellt_von": qualification.issued_by,
        }
        for qualification in member.qualifications.select_related("type").order_by("date_acquired", "pk")
    ]


def _special_tasks(user, member):
    return [
        {"name": task.task.name, "von": _date(task.start_date), "bis": _date(task.end_date)}
        for task in member.special_tasks.select_related("task").order_by("start_date", "pk")
    ]


LIST_ROWS = {
    "eltern": _parents,
    "material": _material,
    "qualifikationen": _qualifications,
    "sonderaufgaben": _special_tasks,
}
