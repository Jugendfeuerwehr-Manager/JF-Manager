"""MP-FEUER-Benutzer und ihre Rechte im JF Manager (Phase G).

Ablauf:

1. Der Connector meldet die Konten aus ``BEN_STAMM`` mit ihren Rechten (``BEN_RECHT``) und freigeschalteten Modulen
   je Abteilung (``BEN_ABT``) - ohne Passwörter (Aktion ``accounts``).
2. Der Server berechnet je Konto einen **Vorschlag**: welche Rechte in welcher JF-Manager-Abteilung, auf welche
   Gerätegruppen beschränkt (``rights_map``).
3. Eine Person mit ``departments.can_assign_roles`` gibt den Vorschlag frei (ggf. ohne sensible Rechte) und legt
   dabei das JF-Manager-Konto an oder verknüpft ein vorhandenes. Erst dann entstehen Rollen.
4. Spätere Änderungen in MP-FEUER: Erweiterungen warten auf eine neue Freigabe, Einschränkungen und Sperren wirken
   sofort (wirksam ist immer die Schnittmenge aus Freigabe und aktuellem Vorschlag).

Rollen: je Konto und Abteilung eine eigene Django-Gruppe ``mpf_rights__<konto>__<abteilung>`` mit genau den
übersetzten Rechten und den Gerätegruppen-Beschränkungen (``equipment.GroupAccess``); Herkunft als
``RoleGrant(source="mpf", source_key=<externe ID>)``. Lokal vergebene Rollen bleiben unberührt.
"""

import hashlib
import json

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.db import transaction
from django.utils import timezone

from departments.assignment_sources import capture_untracked_local, project_sources
from departments.models import Department, RoleGrant, RoleTemplate
from equipment.models import EquipmentGroup, GroupAccess
from external_sync.models import ExternalAccount, SyncBinding

from .apply import ApplyError
from .rights_map import translate

SOURCE = "mpf"
ORG = "org"
ACCOUNT_FIELDS = (
    "username",
    "number",
    "short_sign",
    "first_name",
    "last_name",
    "email",
    "is_admin",
    "is_active_source",
    "uses_directory",
)


def _hash(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, default=str).encode()).hexdigest()


def apply_accounts(job, items):
    """Konten aus MP-FEUER übernehmen bzw. aktualisieren; Einschränkungen sofort anwenden."""
    results = []
    for item in items:
        external_id = str(item.get("external_id") or "")
        fields = item.get("fields") or {}
        if not external_id:
            results.append({"external_id": external_id, "status": "error", "error": "external_id fehlt."})
            continue
        with transaction.atomic():
            account, created = ExternalAccount.objects.select_for_update().get_or_create(
                job=job, external_id=external_id
            )
            for name in ACCOUNT_FIELDS:
                if name in fields:
                    value = fields[name]
                    field = ExternalAccount._meta.get_field(name)
                    setattr(
                        account,
                        name,
                        bool(value)
                        if field.get_internal_type() == "BooleanField"
                        else str(value or "")[: field.max_length],
                    )
            account.rights = list(fields.get("rights") or [])
            account.modules = dict(fields.get("modules") or {})
            account.profiles = list(fields.get("profiles") or [])
            account.source_hash = _hash([account.rights, account.modules, account.is_admin, account.is_active_source])
            account.last_seen_at = timezone.now()
            account.save()
            enforce(account)
        results.append(
            {"external_id": external_id, "status": "created" if created else "updated", "jfm_id": account.pk}
        )
    return {"results": results, "applied": len(results)}


def delete_account(job, external_id):
    """In MP-FEUER gelöscht: Rollen aus dieser Quelle sofort entziehen, Konto als inaktiv markieren."""
    account = ExternalAccount.objects.filter(job=job, external_id=external_id).first()
    if account is None:
        return {"status": "unknown"}
    account.is_active_source = False
    account.save(update_fields=["is_active_source", "updated_at"])
    enforce(account)
    return {"status": "deactivated"}


# --- Vorschlag -------------------------------------------------------------------------------------


def _department_for(job, kind, abt_id):
    binding = SyncBinding.objects.filter(
        job=job, object_type=SyncBinding.ObjectType.DEPARTMENT, external_id=f"{kind}:{abt_id}"
    ).first()
    return Department.objects.filter(pk=binding.object_id).first() if binding else None


def proposal(account):
    """Vorschlag: ``{"departments": {id: {...}}, "organization": {...}, "unmapped": [...], "later": [...]}``."""
    by_abt = {}
    for right in account.rights:
        by_abt.setdefault(str(right.get("department") or ""), []).append(
            (right.get("module"), right.get("area"), right.get("level"))
        )
    for abt_id in account.modules:
        by_abt.setdefault(str(abt_id), [])
    result = {"departments": {}, "organization": {"permissions": [], "sensitive": []}, "unmapped": [], "later": []}
    if not account.is_active_source:
        return result
    unmapped, later = set(), set()
    for abt_id, rights in by_abt.items():
        modules = account.modules.get(abt_id) or []
        translation = translate(rights, is_admin=account.is_admin, modules_with_access=modules)
        unmapped |= translation.unmapped
        later |= translation.later
        if translation.can_assign_roles:
            result["organization"]["sensitive"] = ["departments.can_assign_roles"]
        for kind in translation.kinds():
            # Nur Abteilungen, deren Modul in MP-FEUER freigeschaltet ist (BEN_ABT), sofern Angaben vorliegen.
            department = _department_for(account.job, kind, abt_id)
            if department is None:
                continue
            entry = result["departments"].setdefault(
                str(department.pk),
                {
                    "department": department.name,
                    "kind": kind,
                    "permissions": set(),
                    "sensitive": set(),
                    "equipment": {},
                },
            )
            entry["permissions"] |= translation.permissions.get(kind, set())
            entry["sensitive"] |= translation.sensitive.get(kind, set()) - entry["permissions"]
            for code, level in translation.equipment.get(kind, {}).items():
                entry["equipment"][code] = max(level, entry["equipment"].get(code, 0))
    for entry in result["departments"].values():
        entry["permissions"] = sorted(entry["permissions"])
        entry["sensitive"] = sorted(entry["sensitive"] - set(entry["permissions"]))
    result["unmapped"] = sorted(unmapped)
    result["later"] = sorted(later)
    return result


def _effective(approved, current):
    """Wirksam = freigegeben ∩ aktueller Vorschlag (Erweiterungen brauchen eine neue Freigabe)."""
    effective = {"departments": {}, "organization": []}
    current_departments = current.get("departments", {})
    for department_id, granted in (approved.get("departments") or {}).items():
        now = current_departments.get(department_id)
        if not now:
            continue
        allowed = set(now["permissions"]) | set(now["sensitive"])
        permissions = sorted(set(granted.get("permissions", [])) & allowed)
        equipment = {
            code: min(level, now["equipment"][code])
            for code, level in (granted.get("equipment") or {}).items()
            if code in now["equipment"]
        }
        if permissions:
            effective["departments"][department_id] = {"permissions": permissions, "equipment": equipment}
    current_org = set(current.get("organization", {}).get("sensitive", [])) | set(
        current.get("organization", {}).get("permissions", [])
    )
    effective["organization"] = sorted(set(approved.get("organization") or []) & current_org)
    return effective


def diff(account):
    """Unterschied zwischen wirksamen Rechten und aktuellem Vorschlag (für die Freigabe-Ansicht)."""
    current = proposal(account)
    effective = _effective(account.approved_rights or {}, current)
    departments = []
    for department_id, entry in current["departments"].items():
        has = set(effective["departments"].get(department_id, {}).get("permissions", []))
        has_equipment = effective["departments"].get(department_id, {}).get("equipment", {})
        offered = set(entry["permissions"]) | set(entry["sensitive"])
        departments.append(
            {
                "department_id": int(department_id),
                "department": entry["department"],
                "kind": entry["kind"],
                "permissions": entry["permissions"],
                "sensitive": entry["sensitive"],
                "equipment": entry["equipment"],
                "added": sorted(offered - has),
                "equipment_added": {c: lvl for c, lvl in entry["equipment"].items() if has_equipment.get(c, 0) < lvl},
                "active": sorted(has),
            }
        )
    removed = []
    for department_id, granted in (account.approved_rights or {}).get("departments", {}).items():
        missing = set(granted.get("permissions", [])) - set(
            effective["departments"].get(department_id, {}).get("permissions", [])
        )
        if missing:
            removed.append({"department_id": int(department_id), "permissions": sorted(missing)})
    pending = any(d["added"] or d["equipment_added"] for d in departments) or bool(
        set(current["organization"]["sensitive"]) - set(effective["organization"])
    )
    return {
        "departments": sorted(departments, key=lambda d: d["department"]),
        "organization": current["organization"],
        "organization_active": effective["organization"],
        "removed": removed,
        "unmapped": current["unmapped"],
        "later": current["later"],
        "pending": pending,
    }


# --- Freigabe und Anwendung --------------------------------------------------------------------------


@transaction.atomic
def approve(account, approver, *, include_sensitive=(), user=None, create_user=None, member=None):
    """Vorschlag freigeben. ``include_sensitive``: ausdrücklich bestätigte sensible Rechte (Codename-Liste).

    ``create_user``: ``{"username", "email"}`` → neues, inaktives Konto ohne Passwort; ``user``: vorhandenes Konto
    verknüpfen. Ohne beides muss das Konto bereits verknüpft sein.
    """
    if not approver.has_perm("departments.can_assign_roles"):
        raise ApplyError("Keine Berechtigung, Rollen zu vergeben.")
    if user is not None and create_user is not None:
        raise ApplyError("Entweder ein vorhandenes Konto verknüpfen oder ein neues anlegen.")
    if user is not None:
        if ExternalAccount.objects.filter(user=user).exclude(pk=account.pk).exists():
            raise ApplyError("Dieses Konto ist bereits mit einem anderen MP-FEUER-Benutzer verknüpft.")
        if user.pk == approver.pk:
            raise ApplyError("Eigene Rechte können nicht selbst freigegeben werden.")
        account.user = user
        account.user_created = False
    elif create_user is not None:
        account.user = _create_user(account, create_user)
        account.user_created = True
    if account.user is None:
        raise ApplyError("Kein JF-Manager-Konto verknüpft.")
    if account.user.pk == approver.pk:
        raise ApplyError("Eigene Rechte können nicht selbst freigegeben werden.")
    if member is not None:
        account.member = member
    current = proposal(account)
    sensitive_ok = set(include_sensitive or ())
    approved = {"departments": {}, "organization": sorted(set(current["organization"]["sensitive"]) & sensitive_ok)}
    for department_id, entry in current["departments"].items():
        permissions = set(entry["permissions"]) | (set(entry["sensitive"]) & sensitive_ok)
        approved["departments"][department_id] = {"permissions": sorted(permissions), "equipment": entry["equipment"]}
    account.approved_rights = approved
    account.approved_at = timezone.now()
    account.approved_by = approver
    account.save()
    enforce(account)
    return account


def _create_user(account, data):
    User = get_user_model()
    username = str(data.get("username") or account.username or "").strip()
    if not username:
        raise ApplyError("Benutzername fehlt.")
    if User.objects.filter(username__iexact=username).exists():
        raise ApplyError(f"Benutzername „{username}“ ist bereits vergeben.")
    user = User(
        username=username,
        first_name=account.first_name,
        last_name=account.last_name,
        email=str(data.get("email") or account.email or "").strip(),
        is_active=False,  # erst mit der Einladung aktiv
    )
    user.set_unusable_password()  # Passwörter aus MP-FEUER werden nie übernommen
    user.save()
    return user


def enforce(account):
    """Wirksame Rollen herstellen: freigegeben ∩ aktueller Vorschlag; gesperrt/gelöscht → keine Rollen."""
    user = account.user
    if user is None:
        return
    effective = _effective(account.approved_rights or {}, proposal(account)) if account.approved_at else None
    if effective is not None and effective != _normalized(account.approved_rights):
        # Entzug in MP-FEUER schrumpft auch die Freigabe: kommt ein Recht später wieder, braucht es eine neue Freigabe.
        account.approved_rights = effective
        account.save(update_fields=["approved_rights", "updated_at"])
    existing = RoleGrant.objects.filter(user=user, source=SOURCE, source_key=account.external_id)
    areas = set(existing.values_list("department_id", flat=True))
    desired = {}
    if effective:
        for department_id, entry in effective["departments"].items():
            desired[int(department_id)] = _role_group(
                account, int(department_id), entry["permissions"], entry["equipment"]
            )
        if effective["organization"]:
            desired[None] = _role_group(account, None, effective["organization"], {})
    areas |= set(desired)
    for area in areas:
        capture_untracked_local(user, area)
    for grant in existing:
        if desired.get(grant.department_id) is None or desired[grant.department_id].pk != grant.group_id:
            grant.delete()
    for area, group in desired.items():
        RoleGrant.objects.get_or_create(
            user=user, group=group, department_id=area, source=SOURCE, source_key=account.external_id
        )
    for area in areas:
        project_sources(user, area)
    if account.user_created and not account.is_active_source and user.is_active:
        user.is_active = False
        user.save(update_fields=["is_active"])


def _normalized(approved):
    approved = approved or {}
    return {
        "departments": {
            key: {"permissions": sorted(value.get("permissions", [])), "equipment": dict(value.get("equipment") or {})}
            for key, value in (approved.get("departments") or {}).items()
            if value.get("permissions")
        },
        "organization": sorted(approved.get("organization") or []),
    }


def _role_group(account, department_id, permission_names, equipment):
    suffix = ORG if department_id is None else str(department_id)
    group, _ = Group.objects.get_or_create(name=f"mpf_rights__{account.pk}__{suffix}")
    permissions = []
    for name in permission_names:
        app_label, codename = name.split(".", 1)
        permission = Permission.objects.filter(content_type__app_label=app_label, codename=codename).first()
        if permission is not None:
            permissions.append(permission)
    group.permissions.set(permissions)
    GroupAccess.objects.filter(role=group).exclude(group__code__in=list(equipment)).delete()
    for code, level in equipment.items():
        equipment_group = EquipmentGroup.objects.filter(code=code).first()
        if equipment_group is not None:
            GroupAccess.objects.update_or_create(role=group, group=equipment_group, defaults={"level": level})
    department = Department.objects.filter(pk=department_id).first() if department_id else None
    RoleTemplate.objects.update_or_create(
        key=f"mpf_rights_{account.pk}_{suffix}",
        defaults={
            "group": group,
            "name": f"MP-FEUER-Rechte {account}" + (f" ({department.name})" if department else " (Organisation)"),
            "description": "Aus MP-FEUER übernommen und freigegeben; wird beim Abgleich angepasst (Einschränkungen sofort).",
            "scope": RoleTemplate.Scope.ORGANIZATION if department_id is None else RoleTemplate.Scope.DEPARTMENT,
        },
    )
    return group
