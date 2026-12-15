"""Individual permissions next to role templates, per department or organisation-wide.

Organisation-wide individual permissions stay on ``user.user_permissions``.
Department permissions live on a private group per person and department
(``PersonalPermissionSet``) that is projected into the department membership,
so every existing department-scoped check applies them unchanged.
"""

import logging
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.db import transaction
from rest_framework.exceptions import PermissionDenied, ValidationError

from departments.assignment_sources import project_sources
from departments.delegation import permission_names
from departments.models import Department, PersonalPermissionSet, UserDepartmentRole
from departments.role_assignments import is_role_administrator
from users.mfa_policy import PRIVILEGED_PERMISSIONS

logger = logging.getLogger("security.roles")

ORGANIZATION_ONLY = frozenset(
    {
        "departments.can_access_all_departments",
        "departments.can_manage_all_departments",
    }
)
ADMINISTRATIVE_APPS = ("auth.", "users.", "settings_manager.", "departments.", "admin.", "guardian.")


def drop_private_group(sender, instance, **kwargs):
    """Remove the private group together with its permission set."""
    Group.objects.filter(pk=instance.group_id).delete()


def current_individual_permissions(user):
    return {
        "organization": sorted(
            f"{app}.{code}" for app, code in user.user_permissions.values_list("content_type__app_label", "codename")
        ),
        "departments": {
            str(entry.department_id): permission_names(entry.group)
            for entry in PersonalPermissionSet.objects.filter(user=user).select_related("group")
        },
    }


def resolve_permissions(names):
    if not isinstance(names, list) or any(not isinstance(name, str) for name in names):
        raise ValidationError({"permissions": "Eine Liste vollqualifizierter Rechte ist erforderlich."})
    if len(set(names)) != len(names):
        raise ValidationError({"permissions": "Doppelte Rechte sind nicht erlaubt."})
    resolved = []
    for name in names:
        app_label, _, codename = name.partition(".")
        if not app_label or not codename:
            raise ValidationError({"permissions": f"Ungültiges Recht: {name}"})
        matches = list(Permission.objects.filter(content_type__app_label=app_label, codename=codename))
        if len(matches) != 1:
            raise ValidationError({"permissions": f"Recht fehlt oder ist mehrdeutig: {name}"})
        resolved.append(matches[0])
    return resolved


def _administrative(name):
    return name in PRIVILEGED_PERMISSIONS or name.startswith(ADMINISTRATIVE_APPS)


def authorize(actor, target):
    if not actor.is_active or not (actor.is_superuser or is_role_administrator(actor)):
        raise PermissionDenied("Einzelrechte vergeben nur Rollenadministratoren.")
    if actor.pk == target.pk:
        raise PermissionDenied("Eigene Einzelrechte können nicht geändert werden.")
    if not target.is_active or target.username == "AnonymousUser":
        raise PermissionDenied("Nur aktive persönliche Konten können Einzelrechte erhalten.")


def _check_changes(actor, changed):
    if actor.is_superuser:
        return
    # Nobody passes on rights they do not hold, and administrative rights
    # stay with superusers so individual rights never become a back door.
    for name in sorted(changed):
        if _administrative(name):
            raise PermissionDenied(f"Verwaltungsrechte vergeben ausschließlich Superuser: {name}")
        if not actor.has_perm(name):
            raise PermissionDenied(f"Nur selbst gehaltene Rechte können vergeben werden: {name}")


@transaction.atomic
def set_individual_permissions(actor, target, department_id, names):
    """Replace the individual permissions of ``target`` in one area; returns the new state."""
    User = get_user_model()
    User.objects.select_for_update().filter(pk=target.pk).first()
    authorize(actor, target)
    permissions = resolve_permissions(names)
    wanted = set(names)
    if department_id is None:
        before = set(current_individual_permissions(target)["organization"])
    else:
        department = Department.objects.filter(pk=department_id, is_active=True).first()
        if department is None:
            raise ValidationError({"department_id": "Die Abteilung gibt es nicht oder sie ist nicht aktiv."})
        if wanted & ORGANIZATION_ONLY:
            raise ValidationError(
                {"permissions": "Organisationsweite Reichweite lässt sich nicht je Abteilung vergeben."}
            )
        entry = PersonalPermissionSet.objects.select_for_update().filter(user=target, department=department).first()
        before = set(permission_names(entry.group)) if entry else set()
    _check_changes(actor, wanted ^ before)
    if wanted == before:
        return current_individual_permissions(target)

    if department_id is None:
        target.user_permissions.set(permissions)
    elif not wanted:
        entry.delete()
        project_sources(target, department_id)
    else:
        if entry is None:
            group = Group.objects.create(name=f"jf_personal__{target.pk}__{department_id}__{uuid4().hex[:8]}")
            entry = PersonalPermissionSet.objects.create(user=target, department_id=department_id, group=group)
        entry.group.permissions.set(permissions)
        UserDepartmentRole.objects.get_or_create(user=target, department_id=department_id)
        project_sources(target, department_id)

    for cache in ("_perm_cache", "_user_perm_cache", "_group_perm_cache"):
        target.__dict__.pop(cache, None)
    logger.info(
        "individual_permissions actor=%s target=%s department=%s added=%s removed=%s",
        actor.pk,
        target.pk,
        department_id,
        ",".join(sorted(wanted - before)),
        ",".join(sorted(before - wanted)),
    )
    return current_individual_permissions(target)
