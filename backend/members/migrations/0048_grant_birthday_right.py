import hashlib
import json

from django.contrib.auth.management import create_permissions
from django.db import migrations

# Role template -> version that ships the right (departments.role_catalog).
LEADERSHIP = {"youth_director": 14, "department_youth_director": 14, "youth_leader": 3}


def _digest(template):
    """Same content as departments.delegation.approval_digest."""
    names = sorted(
        f"{app}.{code}" for app, code in template.group.permissions.values_list("content_type__app_label", "codename")
    )
    snapshot = [template.group_id, template.scope, names]
    return hashlib.sha256(json.dumps(snapshot, separators=(",", ":")).encode()).hexdigest()


def keep_birthday_for_leadership(apps, schema_editor):
    """The birthday used to come with reading members. Youth directors and leaders keep it;
    everyone else sees the age only, which is the point of the new right."""
    app_config = apps.get_app_config("members")
    app_config.models_module = True
    create_permissions(app_config, apps=apps, verbosity=0)
    app_config.models_module = None
    Permission = apps.get_model("auth", "Permission")
    RoleTemplate = apps.get_model("departments", "RoleTemplate")
    birthday = Permission.objects.get(content_type__app_label="members", codename="view_member_birthday")

    templates = RoleTemplate.objects.select_related("group").filter(
        key__in=LEADERSHIP,
        group__permissions__content_type__app_label="members",
        group__permissions__codename="view_member",
    )
    for template in templates.distinct():
        approved = bool(template.delegation_approval) and template.delegation_approval == _digest(template)
        template.group.permissions.add(birthday)
        changes = {}
        if approved:
            # The approval is bound to the exact rights; keeping what the role already showed is no extension.
            changes["delegation_approval"] = _digest(template)
        if template.template_version == LEADERSHIP[template.key] - 1:
            changes["template_version"] = LEADERSHIP[template.key]
        if changes:
            RoleTemplate.objects.filter(pk=template.pk).update(**changes)


class Migration(migrations.Migration):
    dependencies = [
        ("members", "0047_member_birthday_right"),
        ("departments", "0007_personal_permission_set"),
    ]

    operations = [migrations.RunPython(keep_birthday_for_leadership, migrations.RunPython.noop)]
