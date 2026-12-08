"""Rechte für Geräte & PSA - wie in der Kleiderkammer je Abteilung des Stücks, zusätzlich je Gerätegruppe.

Stücke ohne Abteilung (zentral) sehen alle mit Leserecht; ändern dürfen sie nur organisationsweite Nutzer.

Gerätegruppen (``GroupAccess``): Eine Rolle ohne Einträge gilt für alle Gruppen. Mit Einträgen gilt sie nur für die
gelisteten Gruppen bis zur jeweiligen Stufe. Für ein Stück zählen alle Rollen, die das geforderte Recht gewähren und
in der Abteilung des Stücks (oder global) gelten; ihre Gruppen addieren sich.
"""

from django.contrib.auth.models import Group
from django.db.models import Q

from equipment.models import GroupAccess
from inventory.api.access import can_manage_department, get_user_department_ids, visible_item_department_ids

VIEW = "equipment.view_asset"
CHANGE = "equipment.change_asset"
VIEW_INSPECTIONS = "equipment.view_assetinspection"
INSPECT = "equipment.add_assetinspection"

LEVEL_FOR_PERMISSION = {
    VIEW: GroupAccess.Level.VIEW,
    VIEW_INSPECTIONS: GroupAccess.Level.VIEW,
    INSPECT: GroupAccess.Level.INSPECT,
    "equipment.change_assetinspection": GroupAccess.Level.INSPECT,
    CHANGE: GroupAccess.Level.MANAGE,
    "equipment.add_asset": GroupAccess.Level.MANAGE,
    "equipment.delete_asset": GroupAccess.Level.MANAGE,
}

ALL = None  # keine Beschränkung auf Gerätegruppen


def _granting_roles(queryset, permission):
    app_label, codename = permission.split(".", 1)
    return queryset.filter(permissions__content_type__app_label=app_label, permissions__codename=codename).distinct()


def _union(roles, level):
    """Erlaubte Gerätegruppen-IDs der Rollen (None = alle), oder ein leeres Set, wenn keine Rolle das Recht gibt."""
    role_ids = [role.pk for role in roles]
    if not role_ids:
        return set()
    restricted = set(GroupAccess.objects.filter(role_id__in=role_ids).values_list("role_id", flat=True))
    if any(role_id not in restricted for role_id in role_ids):
        return ALL
    return set(GroupAccess.objects.filter(role_id__in=role_ids, level__gte=level).values_list("group_id", flat=True))


def _merge(a, b):
    if a is ALL or b is ALL:
        return ALL
    return a | b


def group_scope(user, permission):
    """Gerätegruppen je Abteilung: ``{department_id: set|None}`` plus Schlüssel ``"global"`` für Rollen ohne
    Abteilung. ``None`` als Rückgabe = keinerlei Gruppenbeschränkung (der Normalfall ohne ``GroupAccess``)."""
    if not user or not user.is_authenticated or user.is_superuser:
        return None
    level = LEVEL_FOR_PERMISSION.get(permission, GroupAccess.Level.VIEW)
    cache = getattr(user, "_equipment_group_scope", {})
    if permission in cache:
        return cache[permission]
    scope = {"global": _union(_granting_roles(user.groups.all(), permission), level)}
    for role in user.department_roles.all():
        scope[role.department_id] = _merge(
            scope["global"], _union(_granting_roles(role.groups.all(), permission), level)
        )
    result = None if all(value is ALL for value in scope.values()) else scope
    cache[permission] = result
    user._equipment_group_scope = cache
    return result


def allowed_groups(user, permission, department_id):
    """Erlaubte Gerätegruppen für Stücke einer Abteilung (``None`` = alle)."""
    scope = group_scope(user, permission)
    if scope is None:
        return ALL
    if department_id is None:  # zentrale Stücke: alles, was irgendeine Rolle erlaubt
        result = set()
        for value in scope.values():
            result = _merge(result, value)
            if result is ALL:
                break
        return result
    return scope.get(department_id, scope["global"])


def filter_visible(qs, user, permission=VIEW, prefix=""):
    """Nur Stücke (bzw. über ``prefix`` verknüpfte Zeilen) aus Abteilungen und Gerätegruppen, für die der Nutzer
    das Recht hat."""
    allowed = visible_item_department_ids(user, permission)
    if allowed is not None and not allowed:
        return qs.none()
    if allowed is not None:
        qs = qs.filter(Q(**{f"{prefix}department_id__in": allowed}) | Q(**{f"{prefix}department__isnull": True}))
    scope = group_scope(user, permission)
    if scope is None:
        return qs
    department_ids = allowed if allowed is not None else get_user_department_ids(user)
    condition = Q()
    unrestricted = []
    for department_id in department_ids:
        groups = scope.get(department_id, scope["global"])
        if groups is ALL:
            unrestricted.append(department_id)
        elif groups:
            condition |= Q(**{f"{prefix}department_id": department_id, f"{prefix}group_id__in": groups})
    if unrestricted:
        condition |= Q(**{f"{prefix}department_id__in": unrestricted})
    if allowed is None:  # organisationsweit: Abteilungen ohne eigene Rolle nach den globalen Rollen
        global_groups = scope["global"]
        others = ~Q(**{f"{prefix}department_id__in": list(department_ids)})
        if global_groups is ALL:
            condition |= others
        elif global_groups:
            condition |= others & Q(**{f"{prefix}group_id__in": global_groups})
    central = allowed_groups(user, permission, None)
    if central is ALL:
        condition |= Q(**{f"{prefix}department__isnull": True})
    elif central:
        condition |= Q(**{f"{prefix}department__isnull": True, f"{prefix}group_id__in": central})
    return qs.filter(condition) if condition else qs.none()


def may_view(user, permission=VIEW) -> bool:
    if visible_item_department_ids(user, permission) == set():
        return False
    scope = group_scope(user, permission)
    return scope is None or any(value is ALL or value for value in scope.values())


def _group_allows(user, asset, permission) -> bool:
    groups = allowed_groups(user, permission, asset.department_id)
    return groups is ALL or asset.group_id in groups


def may_change(user, asset) -> bool:
    return can_manage_department(user, asset.department_id, CHANGE) and _group_allows(user, asset, CHANGE)


def may_create(user, department_id, group_id) -> bool:
    """Neues Stück anlegen: Recht ``add_asset`` in der Abteilung und Stufe „Verwalten“ für die Gerätegruppe."""
    if not can_manage_department(user, department_id, "equipment.add_asset"):
        return False
    groups = allowed_groups(user, "equipment.add_asset", department_id)
    return groups is ALL or group_id in groups


def may_inspect(user, asset) -> bool:
    """Prüfung erfassen (Phase F): Recht in der Abteilung und Stufe „Prüfen“ für die Gerätegruppe."""
    return can_manage_department(user, asset.department_id, INSPECT) and _group_allows(user, asset, INSPECT)


def role_ids_with_access():
    """Rollen, die auf Gerätegruppen beschränkt sind (für Verwaltungsoberflächen)."""
    return Group.objects.filter(equipment_access__isnull=False).distinct()
