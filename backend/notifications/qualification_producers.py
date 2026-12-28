"""Notices about evidence: expiry (90 and 30 days before), hand-ins to check and their outcome.

Push texts name no person and no type; a medical type is not named to parents either.
"""

from datetime import timedelta

from django.db import IntegrityError, transaction
from django.db.models import Exists, OuterRef, Q
from django.utils import timezone

from members.selectors import current_members
from qualifications.models import EvidenceSubmission, Qualification, QualificationReminder
from users.models import CustomUser

from .dispatch import queue_push
from .inbox import complete_tasks, notify, staff_with_permission
from .models import InboxItem

SETTING = "service__qualification_reminders"
STAGES = (30, 90)  # the nearest one that applies is sent; an earlier one missed is not made up for
HOURS = range(8, 20)
OWN = "/ich/nachweise"
PORTAL = "/portal/nachweise"


def _link(user):
    return PORTAL if user.is_portal_account else OWN


def _accounts(qualification):
    """``[(user, relation)]``: the person, and in the portal the parents while they may act for the child."""
    from portal.policy import PolicySet

    from .producers import accounts_for_member

    if qualification.user_id:
        return [(qualification.user, "self")] if qualification.user.is_active else []
    member = qualification.member
    departments = list(member.departments.values_list("pk", flat=True))
    policies = PolicySet.load()
    found = []
    for user, relation in accounts_for_member(member):
        audience = "members" if relation == "self" else "parents"
        hidden = relation == "child" and qualification.type.is_medical
        if policies.visible("qualifications", audience, departments) and not hidden:
            found.append((user, relation))
    staff = CustomUser.objects.filter(
        is_active=True,
        account_kind=CustomUser.AccountKind.STAFF,
        account_link__member=member,
        account_link__status="confirmed",
    )
    return found + [(user, "self") for user in staff]


def _tell(user, relation, qualification, stage):
    who = "Dein Nachweis" if relation == "self" else f"Nachweis von {qualification.member.name}"
    item = notify(
        kind="evidence_expiring",
        category=InboxItem.Category.PARTICIPATION,
        title=f"{who} läuft am {qualification.date_expires:%d.%m.%Y} ab: {qualification.type.name}",
        obj=qualification,
        link=_link(user) if relation == "self" else "/portal/daten",
        recipients=[user],
        group_key=f"evidence_expiring:{qualification.pk}:{stage}:{user.pk}",
        push_text="Ein Nachweis läuft bald ab.",
        counted=False,
    )
    queue_push(user, item, "participation")


def _due(today):
    from members.models import Member
    from qualifications.api.filters import current_qualifications, expiring_within

    linked = Q(user__isnull=False) | Q(member__account_link__status="confirmed")
    linked |= Q(member__parent__account_link__status="confirmed")
    rows = expiring_within(current_qualifications(Qualification.objects.all()), max(STAGES), today)
    present = current_members(Member.objects.all()).values("pk")
    rows = rows.filter(linked).filter(Q(member__isnull=True) | Q(member__in=present))
    for stage in STAGES:
        sent = QualificationReminder.objects.filter(qualification=OuterRef("pk"), days__lte=stage)
        near = rows.filter(date_expires__lte=today + timedelta(days=stage))
        for later in STAGES:
            if later < stage:
                near = near.filter(date_expires__gt=today + timedelta(days=later))
        for row in near.filter(~Exists(sent)).select_related("type", "member", "user").distinct():
            yield row, stage


def remind_expiring_evidence(now=None):
    """Called by the notification worker; returns how many notices were queued. Safe in several workers."""
    from dynamic_preferences.registries import global_preferences_registry

    now = timezone.localtime(now)
    if now.hour not in HOURS or not global_preferences_registry.manager()[SETTING]:
        return 0
    sent = 0
    for qualification, stage in _due(now.date()):
        accounts = _accounts(qualification)
        try:
            with transaction.atomic():
                QualificationReminder.objects.create(qualification=qualification, days=stage)
                for user, relation in accounts:
                    _tell(user, relation, qualification, stage)
        except IntegrityError:
            continue
        sent += len(accounts)
    return sent


def evidence_submitted(row):
    """One task per department for everyone who may record evidence there."""
    for department_id in row.member.departments.values_list("pk", flat=True):
        reviewers = staff_with_permission("qualifications.add_qualification", department_id)
        if row.type.is_medical:
            reviewers = reviewers.filter(pk__in=staff_with_permission("members.view_member_health", department_id))
        reviewers = [user for user in reviewers if user.pk != row.submitted_by_id]
        item = notify(
            kind="evidence_submitted",
            category=InboxItem.Category.REQUESTS,
            item_type=InboxItem.ItemType.TASK,
            title=f"Nachweis prüfen: {row.member.name} {row.member.lastname}"[:200],
            department=department_id,
            obj=row,
            permission="qualifications.add_qualification",
            link="/qualifications/eingereicht",
            recipients=reviewers,
            push_text="Ein eingereichter Nachweis wartet auf die Prüfung.",
        )
        for user in reviewers:
            queue_push(user, item, "requests", explicit=False)


def evidence_decided(row):
    complete_tasks(row, by=row.decided_by)
    user = row.submitted_by
    if user is None or not user.is_active:
        return
    accepted = row.status == EvidenceSubmission.Status.ACCEPTED
    item = notify(
        kind="evidence_decided",
        category=InboxItem.Category.PARTICIPATION,
        title=f"Nachweis {'übernommen' if accepted else 'abgelehnt'}: {row.type.name}",
        obj=row,
        link=_link(user),
        recipients=[user],
        push_text="Dein eingereichter Nachweis wurde geprüft.",
    )
    queue_push(user, item, "participation")
