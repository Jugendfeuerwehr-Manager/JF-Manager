"""Remove a user account at once: delete it when nothing refers to it, else anonymize it.

Only superusers use this (admin interface, step-up). Accounts referred to by bookings,
service records, orders, training plans and the like keep a placeholder name so that
these histories stay consistent; everything personal goes immediately instead of after
the retention period of deactivated accounts (privacy ``staff_account_anonymize_days``).
"""

import logging
from dataclasses import dataclass, field

from django.contrib.auth import get_user_model
from django.contrib.sessions.models import Session
from django.db import transaction
from django.db.models import ProtectedError

security_log = logging.getLogger("security.accounts")

# Rows that only belong to the account itself (sign-in, roles, settings, own inbox).
# They go with the account in both cases and never stand in the way of deleting it.
# Every other relation counts as a reference that the account has to keep, including
# entries in the Django admin log, which are history.
ACCOUNT_OWN = {
    ("guardian.userobjectpermission", "user"),
    ("departments.rolegrant", "user"),
    ("departments.personalpermissionset", "user"),
    ("departments.userdepartmentrole", "user"),
    ("users.mfadevice", "user"),
    ("users.mfarecoverycode", "user"),
    ("users.passkeycredential", "user"),
    ("users.usersession", "user"),
    ("users.listpreference", "user"),
    ("orders.notificationpreference", "user"),
    ("notifications.notificationpreference", "user"),
    ("notifications.pushsubscription", "user"),
    ("notifications.inboxrecipient", "user"),
    ("notifications.emaildelivery", "user"),
    ("participation.registrationseen", "user"),
    ("privacy.consentrecord", "user"),
}

BLOCKER_DETAILS = {
    "self": "Das eigene Konto kann nicht entfernt werden.",
    "portal_link": "Dieser Portalzugang gehört noch zu einer Person. Beende ihn bei der Person (Mitglied oder Elternteil).",
}


class AccountRemovalError(Exception):
    def __init__(self, code):
        super().__init__(BLOCKER_DETAILS[code])
        self.code, self.detail = code, BLOCKER_DETAILS[code]


@dataclass
class RemovalPlan:
    mode: str  # "delete" or "anonymize"
    blocker: str | None = None
    references: list = field(default_factory=list)  # [{"label": str, "count": int}]

    def as_dict(self):
        detail = BLOCKER_DETAILS.get(self.blocker) if self.blocker else None
        return {"mode": self.mode, "blocker": self.blocker, "detail": detail, "references": self.references}


def anonymized_username(user):
    """Placeholder sign-in name; ``.invalid`` can never be an address."""
    return f"removed-{user.pk}@account.invalid"


def _relations():
    """Every reverse relation to the user model, including hidden ones (``related_name="+"``)."""
    User = get_user_model()
    for relation in User._meta.get_fields(include_hidden=True):
        if not relation.auto_created or relation.concrete:
            continue
        if relation.related_model._meta.auto_created:
            continue  # through tables of many-to-many fields; the relation itself is listed
        yield relation


def _key(relation):
    return (relation.related_model._meta.label_lower, relation.field.name)


def _rows(relation, user):
    return relation.related_model._base_manager.filter(**{relation.field.name: user})


def references(user):
    """Records outside the account that refer to it, grouped by model."""
    counts = {}
    for relation in _relations():
        if _key(relation) in ACCOUNT_OWN:
            continue
        count = _rows(relation, user).count()
        if not count:
            continue
        label = str(relation.related_model._meta.verbose_name_plural)
        counts[label] = counts.get(label, 0) + count
    return [{"label": label, "count": count} for label, count in sorted(counts.items())]


def blocker(user, actor):
    if user.pk == actor.pk:
        return "self"
    from portal.models import AccountLink

    if AccountLink.objects.filter(user=user).exists():
        return "portal_link"
    return None


def plan(user, actor):
    found = references(user)
    return RemovalPlan(mode="anonymize" if found else "delete", blocker=blocker(user, actor), references=found)


def _end_sessions(user):
    from users.models import UserSession

    Session.objects.filter(pk__in=UserSession.objects.filter(user=user).values("session_id")).delete()


def _drop_account_rows(user):
    for relation in _relations():
        if _key(relation) in ACCOUNT_OWN:
            _rows(relation, user).delete()
    user.groups.clear()
    user.user_permissions.clear()


def _anonymize(user):
    _drop_account_rows(user)
    if user.avatar:
        user.avatar.delete(save=False)
    user.username = anonymized_username(user)
    user.first_name = "Ehemaliges"
    user.last_name = f"Konto {user.pk}"
    user.email = user.phone = user.mobile_phone = user.street = user.zip_code = user.city = ""
    user.email_signature = ""
    user.oidc_issuer = user.oidc_subject = ""
    user.favorite_department = None
    user.is_active = user.is_staff = user.is_superuser = False
    user.set_unusable_password()
    user.save()


def remove_account(user, *, actor):
    """Delete ``user`` if nothing refers to it, otherwise anonymize it; returns the mode used."""
    User = get_user_model()
    with transaction.atomic():
        locked = User.objects.select_for_update().get(pk=user.pk)
        reason = blocker(locked, actor)
        if reason:
            raise AccountRemovalError(reason)
        _end_sessions(locked)
        mode = "anonymize" if references(locked) else "delete"
        if mode == "delete":
            try:
                avatar = locked.avatar.name if locked.avatar else ""
                with transaction.atomic():
                    locked.delete()
                if avatar:
                    storage = User._meta.get_field("avatar").storage
                    transaction.on_commit(lambda: storage.delete(avatar))
            except ProtectedError:
                mode = "anonymize"
        if mode == "anonymize":
            _anonymize(locked)
    security_log.warning("account_removed target=%s actor=%s mode=%s", user.pk, actor.pk, mode)
    return mode
