"""Target group of a session, shared by the staff list, eligibility and change notices.

Members of the session's groups; without groups all members of its department; ``None`` for a
session with neither. A member in several of the session's groups is in the result once:
``members_in_groups`` filters through a subquery instead of a join, so slicing, ``.only()`` and
"notify every row" stay correct (issue #76).
"""

from members.models import Member
from members.services.groups import members_in_groups


def target_queryset(session):
    if session.restricted:
        return Member.objects.none()  # a hidden service is for selected staff only (issue #57)
    group_ids = list(session.groups.values_list("pk", flat=True))
    if group_ids:
        return members_in_groups(group_ids)
    if session.department_id:
        return Member.objects.filter(departments=session.department_id)
    return None
