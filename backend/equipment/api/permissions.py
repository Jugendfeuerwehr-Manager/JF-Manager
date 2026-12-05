"""Rechte für Geräte & PSA - wie in der Kleiderkammer je Abteilung des Stücks.

Stücke ohne Abteilung (zentral) sehen alle mit Leserecht; ändern dürfen sie nur organisationsweite Nutzer.
"""

from django.db.models import Q

from inventory.api.access import can_manage_department, visible_item_department_ids

VIEW = "equipment.view_asset"
CHANGE = "equipment.change_asset"
VIEW_INSPECTIONS = "equipment.view_assetinspection"


def filter_visible(qs, user, permission=VIEW, prefix=""):
    """Nur Stücke (bzw. über ``prefix`` verknüpfte Zeilen) aus Abteilungen, für die der Nutzer das Recht hat."""
    allowed = visible_item_department_ids(user, permission)
    if allowed is None:
        return qs
    if not allowed:
        return qs.none()
    return qs.filter(Q(**{f"{prefix}department_id__in": allowed}) | Q(**{f"{prefix}department__isnull": True}))


def may_view(user, permission=VIEW) -> bool:
    return visible_item_department_ids(user, permission) != set()


def may_change(user, asset) -> bool:
    return can_manage_department(user, asset.department_id, CHANGE)
