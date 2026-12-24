from django.contrib.auth.management import create_permissions
from django.db import migrations

# Role template -> version that ships the right (departments.role_catalog). Neither is delegable,
# so no delegation approval depends on their exact rights.
YOUTH_DIRECTORS = {"youth_director": 15, "department_youth_director": 15}


def let_youth_directors_share_views(apps, schema_editor):
    """Sharing table views and choosing the card fields starts with the youth directors only."""
    app_config = apps.get_app_config("members")
    app_config.models_module = True
    create_permissions(app_config, apps=apps, verbosity=0)
    app_config.models_module = None
    Permission = apps.get_model("auth", "Permission")
    RoleTemplate = apps.get_model("departments", "RoleTemplate")
    right = Permission.objects.get(content_type__app_label="members", codename="manage_member_table")

    templates = RoleTemplate.objects.select_related("group").filter(
        key__in=YOUTH_DIRECTORS,
        group__permissions__content_type__app_label="members",
        group__permissions__codename="view_member",
    )
    for template in templates.distinct():
        template.group.permissions.add(right)
        if template.template_version == YOUTH_DIRECTORS[template.key] - 1:
            RoleTemplate.objects.filter(pk=template.pk).update(template_version=YOUTH_DIRECTORS[template.key])


class Migration(migrations.Migration):
    dependencies = [
        ("members", "0049_member_card_fields"),
        ("departments", "0007_personal_permission_set"),
    ]

    operations = [migrations.RunPython(let_youth_directors_share_views, migrations.RunPython.noop)]
