"""Does somebody hold the driving licence a vehicle needs?

The vehicle carries the class as text (``Asset.details["licence"]``), a qualification type names the classes it covers.
Without either there is no answer, and "unknown" must not look like "not allowed".
"""

import re

from .models import QualificationType
from .readiness import People

_CLASS = re.compile(r"\b(?:AM|A1|A2|A|B96|BE|B1|B|C1E|C1|CE|C|D1E|D1|DE|D|L|T|[1-5])\b")


def classes(text):
    return set(_CLASS.findall((text or "").upper()))


def drivers(members, vehicle, day=None):
    """Ids of the ``members`` who may drive ``vehicle``, or None when that cannot be said."""
    wanted = classes((vehicle.details or {}).get("licence"))
    if not wanted:
        return None
    types = [
        t.pk
        for t in QualificationType.objects.filter(is_medical=False).exclude(licence_classes="")
        if classes(t.licence_classes) & wanted
    ]
    if not types:
        return None
    people = People(members, medical=False, day=day)
    return {m.pk for m in people.members if any(people.evidence(m.pk, t).holds for t in types)}
