"""Signals other apps can connect to (NOTIF-01); nothing is delivered from here."""

from django.dispatch import Signal

# Sent with ``session`` once a planned service became published (and so registrable), after commit.
# ``members_only`` is set when a hidden service was opened: its staff was asked before (issue #57).
session_published = Signal()

# Sent with ``session`` and ``registration_ids`` (newly flagged ``Registration.conflict``, PART-03.5), after commit.
eligibility_conflict = Signal()

# Sent after commit when a published, not yet started and portal-visible service was moved, changed
# (place) or cancelled. Arguments: ``session``, ``kind`` ("moved" | "cancelled" | "changed"), ``old`` and
# ``new`` (dicts with ``date``, ``start_time``, ``end_time``, ``place``) and ``member_ids`` (sorted list:
# registered, waitlisted, applied or assigned people and, in opt-out services, the target group minus the
# cancelled ones). Eligibility is not applied; receivers decide whom to notify.
session_changed = Signal()

# Sent after commit for every recorded state change (NOTIF-01.5): ``registration_id``, ``session_id``,
# ``member_id``, ``from_state``, ``to_state``, ``actor_id`` and ``via`` (a source or "system").
registration_changed = Signal()

# Sent after commit when a place became free but nobody moves up automatically (manual waiting list or
# assignment mode, E5): ``session_id``, ``slot_label`` ("" without position) and ``waiting`` (count).
place_freed = Signal()

# Sent after commit when a staff account answered or a planner recorded the answer (issue #57):
# ``response_id`` and ``actor_id``.
staff_response_changed = Signal()

# Sent after commit when staff should answer: ``session`` and ``user_ids``. ``reason`` is "published",
# "asked" (a planner asks again) or "added" (people were added to a published service).
staff_asked = Signal()

# Like ``session_changed`` for the staff asked for a service: ``session``, ``kind``, ``old``, ``new``.
# Independent of the portal.
staff_session_changed = Signal()

# Sent after commit when staff ask for a response (NOTIF-02.3): ``session`` and ``member_ids`` (target people
# without a registration who meet the requirements).
response_requested = Signal()
