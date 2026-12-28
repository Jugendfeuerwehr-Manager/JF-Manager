"""Filters and sorting of the member table (issue #70).

Every column has one key, and its filter uses the same key as query parameter:

* ``<key>``                 selection or text (``status=1,2``, ``city=Muster``)
* ``<key>.min``/``.max``    range, inclusive (``age.min=10``, ``joined.max=2024-12-31``)
* ``<key>.set``             ``true``/``false``: value present or missing
* ``qualification.<id>``    ``valid``, ``missing``, ``expiring`` or ``expired``; ``.days`` widens ``expiring``
* ``qualifications``        several types (``3,7``) in one state: ``.state`` (``valid`` if absent), ``.match``
                          (``any`` or ``all`` of them) and ``.days``; without types any recorded one counts
* ``extra.<key>``           additional member fields, with the forms above

A filter or sort order on a field with its own right (``members.field_access``) must not tell
more than the table itself: it only ever matches members whose field the caller may see.
"""

import json
from datetime import date, timedelta
from functools import reduce
from operator import and_, or_

from django.db.models import Case, Exists, F, IntegerField, Min, OuterRef, Q, Subquery, TextField, Value, When
from django.db.models.fields.json import KeyTextTransform, KeyTransform
from django.db.models.functions import Cast, ExtractYear, NullIf
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from members.field_access import FIELD_RIGHTS, members_with_right
from members.models import Group, Member, MemberFieldDefinition, Parent
from qualifications.models import Qualification

EXPIRING_DAYS = 30  # same window as Qualification.expires_soon and the qualification list
MAX_EXPIRING_DAYS = 730
QUALIFICATION_STATES = ("valid", "missing", "expiring", "expired")
VIEW_QUALIFICATION = "qualifications.view_qualification"
VIEW_PARENT = "members.view_parent"

PERMISSION_BY_FIELD = {field: permission for permission, fields in FIELD_RIGHTS.items() for field in fields}

CHOICE_FIELDS = ("status", "group", "departments", "gender")
RANGE_FIELDS = ("age", "joined", "left_at")
PRESENCE_FIELDS = (*CHOICE_FIELDS, *RANGE_FIELDS, "city", "email", "phone", "mobile", "parents", "qualifications")

PLAIN_ORDERINGS = ("name", "lastname", "birthday", "joined", "left_at", "gender", "city")


def visible_definitions(scope, user):
    """Active additional fields of the organisation and the caller's departments, by key."""
    definitions = MemberFieldDefinition.objects.filter(active=True)
    if not scope._user_is_org_wide(user):
        definitions = definitions.filter(
            Q(department__isnull=True) | Q(department_id__in=scope._user_department_ids(user))
        )
    return {definition.key: definition for definition in definitions}


# ── Values ───────────────────────────────────────────────────────────────


def _invalid(name, message="Ungültiger Filterwert."):
    return ValidationError({name: message})


def _ids(name, value):
    parts = [part for part in value.split(",") if part]
    if not parts or not all(part.isdecimal() and len(part) < 10 for part in parts):
        raise _invalid(name)
    return [int(part) for part in parts]


def _bool(name, value):
    if value.lower() in ("true", "1"):
        return True
    if value.lower() in ("false", "0"):
        return False
    raise _invalid(name)


def _whole_number(name, value):
    if not value.isdecimal() or len(value) > 3:
        raise _invalid(name)
    return int(value)


def _number(name, value):
    try:
        number = float(value.replace(",", "."))
    except ValueError as exc:
        raise _invalid(name) from exc
    if number != number or abs(number) == float("inf"):
        raise _invalid(name)
    return number


def _date(name, value):
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise _invalid(name, "Ungültiges Datum.") from exc


# ── Queryset helpers ─────────────────────────────────────────────────────


def with_age(queryset, today=None):
    """Annotate ``table_age`` in whole years, the same number ``Member.get_age`` shows."""
    today = today or timezone.localdate()
    had_no_birthday_yet = Q(birthday__month__gt=today.month) | Q(
        birthday__month=today.month, birthday__day__gt=today.day
    )
    return queryset.annotate(
        table_age=Case(
            When(birthday__isnull=True, then=Value(None)),
            When(had_no_birthday_yet, then=Value(today.year - 1) - ExtractYear("birthday")),
            default=Value(today.year) - ExtractYear("birthday"),
            output_field=IntegerField(),
        )
    )


def _holds(type_ids, condition):
    return Exists(Qualification.objects.filter(condition, member=OuterRef("pk"), type_id__in=type_ids))


def qualification_condition(type_ids, state, days=EXPIRING_DAYS, today=None):
    """Condition on members: one qualification is in ``state``. ``type_ids`` all satisfy it."""
    today = today or timezone.localdate()
    still_valid = Q(date_expires__isnull=True) | Q(date_expires__gte=today)
    if state == "valid":
        return Q(_holds(type_ids, still_valid))
    if state == "missing":
        return ~Q(_holds(type_ids, still_valid))
    if state == "expiring":
        lasting = Q(date_expires__isnull=True) | Q(date_expires__gt=today + timedelta(days=days))
        return Q(_holds(type_ids, still_valid)) & ~Q(_holds(type_ids, lasting))
    return Q(_holds(type_ids, Q(date_expires__lt=today))) & ~Q(_holds(type_ids, still_valid))


def filter_qualifications(queryset, type_ids, state, *, match_all=False, days=EXPIRING_DAYS):
    """Members by the state of several qualifications; higher types count for the ones they include.

    Without ``type_ids`` every type on record counts: "anything that expires", "nothing valid".
    """
    from qualifications.hierarchy import satisfying_types

    satisfied_by = satisfying_types()
    if not type_ids:
        type_ids = Qualification.objects.order_by().values_list("type_id", flat=True).distinct()
        # "Missing" without a choice means: not one valid qualification.
        match_all = state == "missing"
    conditions = [qualification_condition(satisfied_by.get(pk, {pk}), state, days) for pk in type_ids]
    if not conditions:
        return queryset if state == "missing" else queryset.none()
    return queryset.filter(reduce(and_ if match_all else or_, conditions))


class MemberTableQuery:
    """Applies the table's filter and order parameters for one user."""

    def __init__(self, scope, user):
        self.scope = scope
        self.user = user
        self._definitions = None

    @property
    def definitions(self):
        if self._definitions is None:
            self._definitions = visible_definitions(self.scope, self.user)
        return self._definitions

    def _with_right(self, queryset, permission):
        return members_with_right(self.user, queryset, permission) if permission else queryset

    # Filters

    def filter(self, queryset, params):
        for name in params:
            value = params.get(name)
            if value in (None, ""):
                continue
            queryset = self._apply(queryset, name, value, params)
        return self._qualifications(queryset, params)

    def _apply(self, queryset, name, value, params):
        prefix, _, rest = name.partition(".")
        if prefix == "extra" and rest:
            return self._extra(queryset, name, rest, value)
        if prefix == "qualification" and rest:
            return self._qualification(queryset, name, rest, value, params)
        queryset_for = self._with_right
        if name == "canSwimm":
            allowed = queryset_for(queryset, PERMISSION_BY_FIELD["canSwimm"])
            return allowed.filter(canSwimm=_bool(name, value))
        if name == "city":
            return queryset_for(queryset, PERMISSION_BY_FIELD["city"]).filter(city__icontains=value)
        if name in CHOICE_FIELDS:
            return self._choice(queryset, name, value)
        if rest in ("min", "max") and prefix in RANGE_FIELDS:
            return self._range(queryset, name, prefix, rest, value)
        if rest == "set" and prefix in PRESENCE_FIELDS:
            return self._presence(queryset, prefix, _bool(name, value))
        return queryset  # search, ordering, paging and the like belong to others

    def _choice(self, queryset, name, value):
        if name == "gender":
            choices = value.split(",")
            if not set(choices) <= set(Member.Gender.values):
                raise _invalid(name)
            return queryset.filter(gender__in=choices)
        ids = _ids(name, value)
        if name == "status":
            return queryset.filter(status_id__in=ids)
        if name == "group":
            from members.services.groups import members_in_groups

            return members_in_groups(ids, queryset)
        through = Member.departments.through.objects.filter(department_id__in=ids)
        return queryset.filter(pk__in=through.values("member_id"))

    def _range(self, queryset, name, field, bound, value):
        lookup = "gte" if bound == "min" else "lte"
        if field == "age":
            return with_age(queryset).filter(**{f"table_age__{lookup}": _whole_number(name, value)})
        return queryset.filter(**{f"{field}__{lookup}": _date(name, value)})

    def _presence(self, queryset, field, present):
        queryset = self._with_right(queryset, PERMISSION_BY_FIELD.get(field))
        if field == "parents":
            queryset = self._with_right(queryset, VIEW_PARENT)
            condition = Q(Exists(Parent.children.through.objects.filter(member_id=OuterRef("pk"))))
        elif field == "qualifications":
            queryset = self._with_right(queryset, VIEW_QUALIFICATION)
            condition = Q(Exists(Qualification.objects.filter(member=OuterRef("pk"))))
        elif field == "group":
            condition = Q(pk__in=Member.groups.through.objects.values("member_id"))
        elif field == "departments":
            condition = Q(pk__in=Member.departments.through.objects.values("member_id"))
        elif field in ("status", "joined", "left_at"):
            condition = Q(**{f"{field}__isnull": False})
        elif field == "age":
            condition = Q(birthday__isnull=False)
        else:
            condition = ~Q(**{field: ""})
        return queryset.filter(condition if present else ~condition)

    @staticmethod
    def _state(name, value):
        if value not in QUALIFICATION_STATES:
            raise _invalid(name)
        return value

    @staticmethod
    def _days(name, params):
        value = params.get(name)
        if value in (None, ""):
            return EXPIRING_DAYS
        days = _whole_number(name, value)
        if not 1 <= days <= MAX_EXPIRING_DAYS:
            raise _invalid(name, f"Erlaubt sind 1 bis {MAX_EXPIRING_DAYS} Tage.")
        return days

    def _qualification(self, queryset, name, rest, state, params):
        raw_id, _, operation = rest.partition(".")
        type_ids = _ids(name, raw_id)
        if operation == "days":
            return queryset  # read together with its state
        if operation:
            raise _invalid(name)
        days = self._days(f"{name}.days", params)
        allowed = self._with_right(queryset, VIEW_QUALIFICATION)
        return filter_qualifications(allowed, type_ids, self._state(name, state), days=days)

    def _qualifications(self, queryset, params):
        """The combined filter; its parameters only make sense together."""
        types, state = params.get("qualifications"), params.get("qualifications.state")
        if not types and not state:
            return queryset
        match = params.get("qualifications.match") or "any"
        if match not in ("any", "all"):
            raise _invalid("qualifications.match")
        return filter_qualifications(
            self._with_right(queryset, VIEW_QUALIFICATION),
            _ids("qualifications", types) if types else [],
            self._state("qualifications.state", state or "valid"),
            match_all=match == "all",
            days=self._days("qualifications.days", params),
        )

    def _definition(self, name, key):
        definition = self.definitions.get(key)
        if definition is None:
            raise _invalid(name, "Dieses Zusatzfeld gibt es nicht (mehr).")
        return definition

    def _extra(self, queryset, name, rest, value):
        key, _, operation = rest.partition(".")
        kind = self._definition(name, key).field_type
        kinds = MemberFieldDefinition.FieldType
        raw = KeyTransform(key, "extra_fields")
        # Cast: JSON transforms compare as JSON on SQLite, the stored text is what counts here.
        text = Cast(KeyTextTransform(key, "extra_fields"), TextField())
        # Aliases may not contain the key: it could clash with a member field.
        queryset = queryset.alias(table_raw=raw, table_text=text)
        if operation == "set":
            condition = Q(extra_fields__has_key=key)
            return queryset.filter(condition if _bool(name, value) else ~condition)
        if operation in ("min", "max"):
            lookup = "gte" if operation == "min" else "lte"
            if kind == kinds.NUMBER:
                return queryset.filter(**{f"table_raw__{lookup}": _number(name, value)})
            if kind == kinds.DATE:
                return queryset.filter(**{f"table_text__{lookup}": _date(name, value).isoformat()})
            raise _invalid(name)
        if operation:
            raise _invalid(name)
        if kind == kinds.CHECKBOX:
            checked = Q(table_text="true")
            # Never ticked and "Nein" mean the same to whoever looks for members without it.
            if _bool(name, value):
                return queryset.filter(checked)
            return queryset.filter(Q(table_text="false") | ~Q(extra_fields__has_key=key))
        if kind == kinds.SELECT:
            return queryset.filter(table_text__in=self._options(name, value))
        if kind in (kinds.TEXT, kinds.TEXTAREA):
            return queryset.filter(table_text__icontains=value)
        raise _invalid(name)

    @staticmethod
    def _options(name, value):
        """Choices may contain commas, so they travel as a JSON list."""
        try:
            options = json.loads(value)
        except ValueError as exc:
            raise _invalid(name) from exc
        if not isinstance(options, list) or not all(isinstance(option, str) for option in options):
            raise _invalid(name)
        return options

    # Sorting

    def order(self, queryset, terms):
        """Order by the known ``terms``; unknown ones are ignored, empty values come last."""
        order = []
        for position, term in enumerate(terms):
            field = term.removeprefix("-")
            queryset, expression = self._expression(queryset, field, f"table_order_{position}")
            if expression is None:
                continue
            order.append(expression.desc(nulls_last=True) if term.startswith("-") else expression.asc(nulls_last=True))
        # Equal values follow the name; the id keeps pages stable.
        return queryset.order_by(*order, "lastname", "name", "pk")

    def _expression(self, queryset, field, alias):
        if field == "age":
            return with_age(queryset), F("table_age")
        if field == "status":
            # By name: every department orders its own stages, a common order does not exist.
            return queryset, F("status__name")
        if field == "group":
            first = (
                Group.objects.filter(members=OuterRef("pk")).order_by().values("members").annotate(first=Min("name"))
            )
            return queryset.annotate(**{alias: Subquery(first.values("first")[:1])}), F(alias)
        if field.startswith("extra."):
            key = field.removeprefix("extra.")
            if key not in self.definitions:
                return queryset, None
            return queryset.annotate(**{alias: KeyTransform(key, "extra_fields")}), F(alias)
        if field not in PLAIN_ORDERINGS:
            return queryset, None
        permission = PERMISSION_BY_FIELD.get(field)
        column = NullIf(F(field), Value("")) if field in ("city", "gender") else F(field)
        if permission is None:
            return queryset, column
        # Members whose field stays hidden sort like members without a value.
        allowed = members_with_right(self.user, Member.objects.all(), permission).values("pk")
        return queryset.annotate(**{alias: Case(When(pk__in=allowed, then=column), default=None)}), F(alias)


# ── Qualifications per member ────────────────────────────────────────────


def _state(qualification, today):
    if qualification.date_expires is None:
        return "valid"
    if qualification.date_expires < today:
        return "expired"
    return "expiring" if qualification.date_expires <= today + timedelta(days=EXPIRING_DAYS) else "valid"


def qualification_overview(member_ids, today=None):
    """``{member_id: [row]}``: the longest-lasting record per type, by name.

    Rows with ``via`` come from a higher type that includes this one; ``held`` tells whether the
    member has a record of the type itself.
    """
    from qualifications.hierarchy import satisfying_types
    from qualifications.models import QualificationType

    today = today or timezone.localdate()
    best = {}  # (member, type) -> longest-lasting own record
    records = Qualification.objects.filter(member_id__in=member_ids).select_related("type")
    for record in records:
        key = (record.member_id, record.type_id)
        if key not in best or (record.date_expires or date.max) > (best[key].date_expires or date.max):
            best[key] = record

    by_member = {}
    for (member_id, type_id), record in best.items():
        by_member.setdefault(member_id, {})[type_id] = record
    satisfied_by = satisfying_types()
    names = dict(QualificationType.objects.values_list("pk", "name"))

    overview = {}
    for member_id, own in by_member.items():
        candidates = set(own) | {lower for lower, higher in satisfied_by.items() if higher & set(own)}
        rows = []
        for type_id in candidates:
            options = [own[pk] for pk in satisfied_by.get(type_id, {type_id}) if pk in own]
            # Own record first when both last equally long.
            record = max(options, key=lambda item: (item.date_expires or date.max, item.type_id == type_id))
            rows.append(
                {
                    "type": type_id,
                    "name": names[type_id],
                    "state": _state(record, today),
                    "date_expires": record.date_expires,
                    "via": None if record.type_id == type_id else record.type.name,
                    "held": type_id in own,
                }
            )
        overview[member_id] = sorted(rows, key=lambda row: row["name"].lower())
    return overview
