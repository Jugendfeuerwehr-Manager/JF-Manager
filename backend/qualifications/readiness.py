"""Do we have enough people for each function, and who holds which evidence.

Medical types (e.g. the G26 examination) are taken out *before* anything is evaluated when the reader lacks the health
right. The answer then depends only on what the reader may see anyway: no date, no name and no deviating number tells
that somebody's examination is missing.
"""

from django.utils import timezone

from participation.eligibility import load_facts

from . import access
from .evidence import EXPIRED, FUTURE, MISSING, SOON, evidence
from .hierarchy import satisfying_types
from .models import FunctionRequirement, QualificationType


class People:
    """Members of a department with their facts, loaded once."""

    def __init__(self, members, *, medical, day=None):
        self.day = day or timezone.localdate()
        self.medical = medical
        self.members = list(members)
        self.types = {t.pk: t for t in QualificationType.objects.all()}
        self.hidden = set() if medical else {pk for pk, t in self.types.items() if t.is_medical}
        self.satisfying = satisfying_types()
        facts = load_facts([m.pk for m in self.members])
        self.entries = {
            pk: {t: rows for t, rows in person.qualifications.items() if t not in self.hidden}
            for pk, person in facts.items()
        }

    def evidence(self, member_id, type_id):
        return evidence(type_id, self.entries.get(member_id, {}), self.satisfying, self.day)

    def cell(self, member_id, type_id):
        found = self.evidence(member_id, type_id)
        via = self.types[found.via] if found.via else None
        return {
            "state": found.state,
            "until": found.until,
            "via": (via.short_name or via.name) if via else "",
        }


def for_department(user, department_id):
    return People(access.department_members(department_id), medical=access.may(user, access.HEALTH, department_id))


def _type(row):
    return {
        "id": row.pk,
        "name": row.name,
        "short_name": row.short_name,
        "is_medical": row.is_medical,
        "expires": row.expires,
    }


def member_name(member):
    return f"{member.name} {member.lastname}".strip()


def person_state(cells):
    """``cells``: what a person holds of the needed types."""
    if any(cell["state"] in (EXPIRED, FUTURE, MISSING) for cell in cells):
        return "missing"
    return "soon" if any(cell["state"] == SOON for cell in cells) else "ready"


def function_row(function, people):
    needed = sorted(function.types.all(), key=lambda t: (t.expires, t.name))
    types = [t for t in needed if t.pk not in people.hidden]
    persons = []
    for member in people.members:
        cells = [{"type": t.pk, **people.cell(member.pk, t.pk)} for t in types]
        if all(cell["state"] == MISSING for cell in cells):
            continue  # not on the way to this function; listing everyone would bury the others
        persons.append({"id": member.pk, "name": member_name(member), "state": person_state(cells), "evidence": cells})
    rank = {"missing": 0, "soon": 1, "ready": 2}
    persons.sort(key=lambda person: rank[person["state"]])
    available = [person for person in persons if person["state"] != "missing"]
    return {
        "id": function.pk,
        "name": function.name,
        "needed": function.needed,
        "available": len(available),
        "expiring": sum(person["state"] == "soon" for person in available),
        "provisional": len(types) < len(needed),
        "types": [_type(t) for t in types],
        "people": persons,
    }


def requirements(department_id):
    return FunctionRequirement.objects.filter(department_id=department_id).prefetch_related("types")


def overview(user, department_id):
    people = for_department(user, department_id)
    return {
        "day": people.day,
        "medical": people.medical,
        "members": len(people.members),
        "functions": [function_row(function, people) for function in requirements(department_id)],
        "can_manage": access.may(user, access.MANAGE_DEMAND, department_id),
    }


def matrix(user, department_id):
    """People and evidence: types a function needs come first, then everything somebody holds."""
    people = for_department(user, department_id)
    needed = {t.pk for function in requirements(department_id) for t in function.types.all()}
    held = {pk for rows in people.entries.values() for pk in rows}
    columns = [people.types[pk] for pk in (needed | held) - people.hidden]
    columns.sort(key=lambda t: (t.pk not in needed, t.expires, t.name))
    return {
        "day": people.day,
        "medical": people.medical,
        "types": [_type(t) for t in columns],
        "people": [
            {
                "id": member.pk,
                "name": member_name(member),
                "cells": {str(t.pk): people.cell(member.pk, t.pk) for t in columns},
            }
            for member in people.members
        ],
    }
