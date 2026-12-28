"""Is everything there that somebody needs to go in under breathing apparatus?

The answer is one yes or no per person. It includes health data (the G26 examination, ``Member.fit_for_respiratory``) and
goes to whoever fills in the crew, without the health right: decided on 2026-12-27. That is why it never says what is
missing. "Unknown" (None) must not look like "no".
"""

from .models import QualificationType
from .readiness import People


def respiratory_ready(members, day=None):
    """``{member id: True | False | None}``"""
    types = list(QualificationType.objects.filter(for_respiratory=True).values_list("pk", flat=True))
    people = People(members, medical=True, day=day) if types else None

    def ready(member):
        if member.fit_for_respiratory is False:
            return False
        if people is None:
            return member.fit_for_respiratory
        return all(people.evidence(member.pk, pk).holds for pk in types)

    return {member.pk: ready(member) for member in members}
