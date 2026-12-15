from django.db.models import Q
from rest_framework.exceptions import PermissionDenied, ValidationError


def is_org_wide_user(user) -> bool:
    """Return whether the user may act across all departments without scoping."""
    if not user or not user.is_authenticated:
        return False
    return user.is_superuser or user.has_perm("departments.can_access_all_departments")


def get_user_department_ids(user) -> set[int]:
    """Return all department ids granted through scoped department-role assignments."""
    if not user or not user.is_authenticated:
        return set()
    return set(user.department_roles.values_list("department_id", flat=True))


def visible_item_department_ids(user, permission: str) -> set[int] | None:
    """Return permitted department IDs, or None for full organization scope."""
    if is_org_wide_user(user) and user.has_perm(permission):
        return None
    allowed_ids = get_user_department_ids(user)
    if not user.has_perm(permission):
        app_label, codename = permission.split(".", 1)
        allowed_ids &= set(
            user.department_roles.filter(
                groups__permissions__content_type__app_label=app_label,
                groups__permissions__codename=codename,
            ).values_list("department_id", flat=True)
        )
    return allowed_ids


def can_view_item_department(user, department_id: int | None, permission: str) -> bool:
    """Check a nested item read against its own model right and owner."""
    allowed_ids = visible_item_department_ids(user, permission)
    if allowed_ids is None:
        return True
    return bool(allowed_ids) if department_id is None else department_id in allowed_ids


def can_manage_department(user, department_id: int | None, permission: str) -> bool:
    """
    Return whether the user may mutate data owned by the given department.

    Central records require both org-wide scope and a global model right.
    Department records require a right for their actual department.
    """
    if is_org_wide_user(user) and user.has_perm(permission):
        return True
    if department_id is None:
        # Central/main-org records are visible for everyone but mutable only org-wide.
        return False
    if department_id not in get_user_department_ids(user):
        return False
    if user.has_perm(permission):
        return True
    app_label, codename = permission.split(".", 1)
    return user.department_roles.filter(
        department_id=department_id,
        groups__permissions__content_type__app_label=app_label,
        groups__permissions__codename=codename,
    ).exists()


def is_location_allowed_for_item_department(location, item_department_id: int | None) -> bool:
    """
    Whether material of ``item_department_id`` may lie at ``location`` for non-org-wide users.

    Allowed are the department's own locations, central storage locations
    (``department=NULL``) and locations another department shared with it.
    A member's personal location serves every department the member belongs
    to, so a member shared with a second department keeps one location for
    the material of both. Central items stay on central locations.
    """
    location_department_id = getattr(location, "department_id", None)
    if location_department_id == item_department_id:
        return True
    if getattr(location, "is_member", False):
        if location_department_id is None:
            return True
        return item_department_id is not None and item_department_id in personal_location_department_ids(location)
    if item_department_id is None:
        return False
    if location_department_id is None:
        return True
    return location.shared_with.filter(pk=item_department_id).exists()


CENTRAL_ITEM_HAND_OUT_TYPES = ("LOAN", "RETURN")


def can_issue_item_to_member(user, item_department_id: int | None, member) -> bool:
    """
    Whether the user may issue an article to the member.

    Department articles need the booking right for their own department.
    Central articles (``department=NULL``) are managed organisation-wide, but
    every department may hand them out to its own members: the right then
    comes from a department the member belongs to.
    """
    permission = "inventory.add_transaction"
    if can_manage_department(user, item_department_id, permission):
        return True
    if item_department_id is not None:
        return False
    member_department_ids = member.departments.values_list("id", flat=True)
    return any(can_manage_department(user, department_id, permission) for department_id in member_department_ids)


def can_hand_out_central_item(user, transaction_type: str | None, source, target) -> bool:
    """
    Whether a department may book this movement of a central article.

    Only issuing from a central storage location to a member's personal
    location and taking it back there is allowed, and only for members of a
    department where the user has the booking right. Every other movement of
    central stock stays organisation-wide.
    """
    if transaction_type not in CENTRAL_ITEM_HAND_OUT_TYPES:
        return False
    store, personal = (source, target) if transaction_type == "LOAN" else (target, source)
    if store is None or personal is None:
        return False
    if store.is_member or store.department_id is not None:
        return False
    if not personal.is_member:
        return False
    return any(
        can_manage_department(user, department_id, "inventory.add_transaction")
        for department_id in personal_location_department_ids(personal)
    )


def personal_location_department_ids(location) -> set[int]:
    """Departments a personal location serves: its own and every department of its member."""
    ids = {location.department_id} if location.department_id is not None else set()
    if location.member_id is not None:
        ids |= set(location.member.departments.values_list("id", flat=True))
    return ids


def personal_locations_q(department_ids) -> Q:
    """Personal locations of members who belong to one of the departments."""
    return Q(is_member=True) & (Q(department_id__in=department_ids) | Q(member__departments__in=department_ids))


def usable_locations_q(department_id: int, prefix: str = "") -> Q:
    """Storage locations (not personal ones) where a department keeps its own material."""
    return Q(**{f"{prefix}is_member": False}) & (
        Q(**{f"{prefix}department_id": department_id})
        | Q(**{f"{prefix}department__isnull": True})
        | Q(**{f"{prefix}shared_with": department_id})
    )


def department_material_q(department_id: int, prefix: str = "") -> Q:
    """Stock or transaction rows whose article belongs to the department."""
    return Q(**{f"{prefix}item__department_id": department_id}) | Q(
        **{f"{prefix}item_variant__parent_item__department_id": department_id}
    )


def filter_item_department_queryset_for_user(qs, user, permission):
    """
    Filter stock/transaction-like querysets by owning item department.

    These querysets do not carry their own department field, so visibility is
    derived from the linked item or variant parent item. Central items remain
    visible across departments.
    """
    if is_org_wide_user(user) and user.has_perm(permission):
        return qs

    allowed_ids = get_user_department_ids(user)
    if not user.has_perm(permission):
        app_label, codename = permission.split(".", 1)
        permitted_ids = set(
            user.department_roles.filter(
                groups__permissions__content_type__app_label=app_label,
                groups__permissions__codename=codename,
            ).values_list("department_id", flat=True)
        )
        allowed_ids = permitted_ids if is_org_wide_user(user) else allowed_ids & permitted_ids
    visible = Q(item__isnull=False, item__department_id__in=allowed_ids) | Q(
        item_variant__isnull=False, item_variant__parent_item__department_id__in=allowed_ids
    )
    if allowed_ids:
        visible |= Q(item__isnull=False, item__department__isnull=True) | Q(
            item_variant__isnull=False, item_variant__parent_item__department__isnull=True
        )
    return qs.filter(visible)


def requested_department_id(request) -> int | None:
    """The active department context (``?department=``) of a read, validated like the scope mixin.

    It only narrows what is shown; it never widens rights.
    """
    raw = request.query_params.get("department")
    if not raw:
        return None
    try:
        department_id = int(raw)
    except (TypeError, ValueError) as exc:
        raise ValidationError({"department": "Ungültiger Wert – muss eine Zahl sein."}) from exc
    if not is_org_wide_user(request.user) and department_id not in get_user_department_ids(request.user):
        raise PermissionDenied("Sie haben keinen Zugriff auf die angeforderte Abteilung.")
    return department_id


def narrow_to_department_material(qs, request):
    """Limit stock/transaction rows to the active department's and central material."""
    department_id = requested_department_id(request)
    if department_id is None:
        return qs
    central = Q(item__isnull=False, item__department__isnull=True) | Q(
        item_variant__isnull=False, item_variant__parent_item__department__isnull=True
    )
    return qs.filter(department_material_q(department_id) | central)
