"""Entries shown to parents ("Elternrückmeldungen", issue #58).

An entry (``members.Event``) becomes visible in the parent portal when its
``parent_visible`` flag is set (default from its type). Reading or writing such
entries needs ``members.manage_parent_notes`` in one of the member's
departments, on top of the ordinary entry rights. Their text is always
encrypted; staff see it only through a separate endpoint after a fresh
confirmation, and every disclosure and change is logged (as for health notes).
Parents are told once, when an entry first becomes visible to them; the
message never carries the text.
"""

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

PERMISSION = "members.manage_parent_notes"
ALL = None  # department_ids(): no restriction


def encryption_enabled():
    from dynamic_preferences.registries import global_preferences_registry

    return bool(global_preferences_registry.manager()["privacy__encrypt_entry_notes"])


def encryption_setting_saved(before, after):
    """Re-store internal entry texts in the background after the setting changed."""
    if bool(before) == bool(after):
        return
    from members.tasks import reroute_event_notes_job

    transaction.on_commit(reroute_event_notes_job.delay)


def reroute_internal_notes():
    """Move each internal entry's text into the column the setting asks for; returns the count."""
    from members.models import Event

    encrypt = encryption_enabled()
    source = Q(notes__gt="") if encrypt else Q(notes_encrypted__gt="")
    moved = 0
    for event in Event.objects.filter(source, parent_visible=False).only("pk", "notes", "notes_encrypted").iterator():
        text = event.text
        # update(): the text moves, the entry's change date stays.
        values = {"notes": "", "notes_encrypted": text} if encrypt else {"notes": text, "notes_encrypted": ""}
        Event.objects.filter(pk=event.pk).update(**values)
        moved += 1
    return moved


def may_manage(user, member, cache=None):
    from members.field_access import has_member_right

    return member is not None and has_member_right(user, member, PERMISSION, cache)


def department_ids(user):
    """Departments where ``user`` holds the right; ``ALL`` for unrestricted holders, else a set."""
    from departments.mixins import DepartmentScopeViewSetMixin

    if user.is_superuser:
        return ALL
    scope = DepartmentScopeViewSetMixin()
    org_wide = scope._user_is_org_wide(user)
    if user.has_perm(PERMISSION):
        return ALL if org_wide else set(scope._user_department_ids(user))
    app_label, codename = PERMISSION.split(".")
    return set(
        user.department_roles.filter(
            groups__permissions__content_type__app_label=app_label, groups__permissions__codename=codename
        ).values_list("department_id", flat=True)
    )


def visible_entries_q(user):
    """Entries ``user`` may know about: internal ones, and parent entries of members in a right's department."""
    ids = department_ids(user)
    if ids is ALL:
        return Q()
    return Q(parent_visible=False) | Q(member__departments__id__in=ids)


def audit(user, member, action):
    from members.models import ExportAudit

    ExportAudit.objects.create(
        actor_id=user.pk,
        action=action,
        object_type="members.member",
        object_id=member.pk,
        department_ids=list(member.departments.values_list("id", flat=True)),
        status_code=200,
    )


def after_save(event, user, *, was_parent_visible):
    """Log changes of parent entries and notify parents the first time an entry is shown to them."""
    if not (event.parent_visible or was_parent_visible):
        return
    audit(user, event.member, "parent_note_change")
    if not event.parent_visible or event.published_at is not None:
        return
    from members.models import Event

    event.published_at = timezone.now()
    Event.objects.filter(pk=event.pk).update(published_at=event.published_at)

    def notify():
        from notifications.parent_note_producers import parent_note_published

        parent_note_published(event.pk)

    transaction.on_commit(notify)


def after_delete(member, user, *, was_parent_visible):
    if was_parent_visible and member is not None:
        audit(user, member, "parent_note_delete")


def portal_entries(member):
    """Entries the portal shows for ``member``, newest first."""
    from members.models import Event

    return (
        Event.objects.filter(member=member, parent_visible=True)
        .select_related("type", "service", "created_by")
        .order_by("-datetime", "-pk")
    )
