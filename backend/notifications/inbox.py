"""Inbox for staff and portal notices (NOTIF-01.1, concept 4.9.2, E15).

Producers call ``notify`` with a short title (no free text from requests or
cancellation notes), a department, the permission that makes an entry
relevant, and optionally explicit recipients (D10: responsible staff of a
service). Notices with a ``group_key`` are bundled: a new event raises the
count, moves the entry up and marks it unread again. Tasks carry a team status
and are completed automatically once their subject is done.
"""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.db.models import F, Q
from django.utils import timezone

from .models import InboxItem, InboxRecipient

User = get_user_model()


def staff_with_permission(permission, department_id):
    """Active staff accounts holding ``permission`` in ``department_id`` (D9).

    Either a department role grants it there, or the global right plus an
    assignment to the department (or organisation-wide scope). Active staff
    superusers always see every team entry (``may_see``), so they are addressed
    as well (UX-10.1); e-mail and push stay off for them unless they opt in
    (``dispatch.wants``).
    """
    app_label, codename = permission.split(".", 1)
    grants = {
        "groups__permissions__content_type__app_label": app_label,
        "groups__permissions__codename": codename,
    }
    direct = Q(user_permissions__content_type__app_label=app_label, user_permissions__codename=codename)
    global_right = direct | Q(**grants)
    org_wide = Q(
        user_permissions__codename="can_access_all_departments",
        user_permissions__content_type__app_label="departments",
    ) | Q(
        groups__permissions__codename="can_access_all_departments",
        groups__permissions__content_type__app_label="departments",
    )
    staff = User.objects.filter(is_active=True, account_kind=User.AccountKind.STAFF)
    superusers = set(staff.filter(is_superuser=True).values_list("pk", flat=True))
    if department_id is None:
        ids = set(staff.filter(global_right & org_wide).values_list("pk", flat=True))
        return User.objects.filter(pk__in=ids | superusers)
    role = Q(
        department_roles__department_id=department_id,
        department_roles__groups__permissions__content_type__app_label=app_label,
        department_roles__groups__permissions__codename=codename,
    )
    assigned = Q(department_roles__department_id=department_id)
    ids = set(superusers)
    ids |= set(staff.filter(role).values_list("pk", flat=True))
    ids |= set(staff.filter(global_right).filter(assigned | org_wide).values_list("pk", flat=True))
    return User.objects.filter(pk__in=ids)


def _sees_session(user, session_id):
    from training.models import TrainingSession
    from training.visibility import can_see

    session = TrainingSession.objects.filter(pk=session_id, restricted=True).first()
    return session is None or can_see(user, session)


def may_see(user, item):
    """Re-check at read time; withdrawn rights hide team entries (4.9.2)."""
    if not user.is_active:
        return False
    if item.object_type == "training.trainingsession" and not _sees_session(user, item.object_id):
        return False  # hidden service (issue #57)
    if not item.permission:
        return True  # personal notices carry no team right
    if user.is_superuser:
        return True
    from portal.invitations import departments_with_permission

    allowed = departments_with_permission(user, item.permission)
    if allowed is None:
        return True
    # Organisation-wide entries (no department) need organisation-wide scope.
    return item.department_id is not None and item.department_id in allowed


@transaction.atomic
def notify(
    *,
    kind,
    category,
    title,
    item_type=InboxItem.ItemType.NOTICE,
    department=None,
    obj=None,
    permission="",
    link="",
    recipients=None,
    group_key=None,
    push_text="",
    push_expires_at=None,
    counted=True,
):
    """Create or bundle an inbox entry; returns the item or None without recipients.

    ``push_text`` must not contain names (see ``push_text.py``). With ``counted=False`` a bundled
    entry is replaced by the newest notice instead of showing how many there were.
    """
    department_id = getattr(department, "pk", department)
    if recipients is None:
        recipients = staff_with_permission(permission, department_id) if permission else User.objects.none()
    user_ids = {getattr(u, "pk", u) for u in recipients}
    if not user_ids:
        return None
    object_type, object_id = ("", None)
    if obj is not None:
        object_type, object_id = f"{obj._meta.app_label}.{obj._meta.model_name}", obj.pk
    now = timezone.now()
    latest = {
        "kind": kind,
        "title": title[:200],
        "link": link,
        "push_text": push_text[:300],
        "push_expires_at": push_expires_at,
    }
    step = 1 if counted else 0
    item = None
    if group_key and item_type == InboxItem.ItemType.NOTICE:
        item = InboxItem.objects.select_for_update().filter(group_key=group_key).first()
    if item is not None:
        InboxItem.objects.filter(pk=item.pk).update(count=F("count") + step, updated_at=now, **latest)
        item.refresh_from_db()
        InboxRecipient.objects.filter(item=item).update(read_at=None, hidden_at=None)
    else:
        values = dict(
            category=category,
            item_type=item_type,
            department_id=department_id,
            object_type=object_type,
            object_id=object_id,
            **latest,
            permission=permission,
            group_key=group_key if item_type == InboxItem.ItemType.NOTICE else None,
            task_state=InboxItem.TaskState.OPEN if item_type == InboxItem.ItemType.TASK else "",
            updated_at=now,
        )
        try:
            with transaction.atomic():
                item = InboxItem.objects.create(**values)
        except IntegrityError:  # a parallel event created the bundle first
            item = InboxItem.objects.select_for_update().get(group_key=group_key)
            InboxItem.objects.filter(pk=item.pk).update(count=F("count") + step, updated_at=now, **latest)
            item.refresh_from_db()
    existing = set(InboxRecipient.objects.filter(item=item).values_list("user_id", flat=True))
    InboxRecipient.objects.bulk_create([InboxRecipient(item=item, user_id=uid) for uid in user_ids - existing])
    return item


def complete_tasks(obj=None, *, object_type=None, object_id=None, kind=None, by=None, via="auto"):
    """Mark open tasks about an object as done (team status), e.g. once a request is decided."""
    if obj is not None:
        object_type, object_id = f"{obj._meta.app_label}.{obj._meta.model_name}", obj.pk
    tasks = InboxItem.objects.filter(
        item_type=InboxItem.ItemType.TASK,
        task_state=InboxItem.TaskState.OPEN,
        object_type=object_type,
        object_id=object_id,
    )
    if kind:
        tasks = tasks.filter(kind=kind)
    return tasks.update(task_state=InboxItem.TaskState.DONE, done_by=by, done_at=timezone.now(), done_via=via)


def entries_for(user):
    """Recipient rows of ``user`` that are not hidden, with items; visibility re-checked by the caller."""
    return (
        InboxRecipient.objects.filter(user=user, hidden_at__isnull=True)
        .select_related("item", "item__done_by", "item__department")
        .order_by("-item__updated_at", "-item__pk")
    )


def is_open(entry):
    """Counts for the badge: an open task or an unread notice."""
    item = entry.item
    if item.item_type == InboxItem.ItemType.TASK:
        return item.task_state == InboxItem.TaskState.OPEN
    return entry.read_at is None


def visible_entries(user, entries=None):
    """The newest entries ``user`` may still see, without done tasks unless ``entries`` has them."""
    if entries is None:
        entries = entries_for(user).exclude(item__task_state=InboxItem.TaskState.DONE)
    return [entry for entry in entries[:500] if may_see(user, entry.item)]


def portal_entries(user):
    """Personal notices for portal accounts (no team entries)."""
    return entries_for(user).filter(item__permission="")[:100]


def badge_count(user):
    """Number on the app icon; the same as on the bell in the application or in the portal."""
    if user.is_portal_account:
        return sum(1 for entry in portal_entries(user) if entry.read_at is None)
    return sum(1 for entry in visible_entries(user) if is_open(entry))


def purge(now=None, days=180):
    """Delete done tasks and read notices after the retention period (4.9.2)."""
    cutoff = (now or timezone.now()) - timedelta(days=days)
    done = InboxItem.objects.filter(
        item_type=InboxItem.ItemType.TASK, task_state=InboxItem.TaskState.DONE, done_at__lt=cutoff
    )
    stale_notices = InboxItem.objects.filter(item_type=InboxItem.ItemType.NOTICE, updated_at__lt=cutoff).exclude(
        recipients__read_at__isnull=True
    )
    count = done.count() + stale_notices.count()
    done.delete()
    stale_notices.delete()
    return count
