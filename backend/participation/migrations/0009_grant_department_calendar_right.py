from django.contrib.auth.management import create_permissions
from django.db import migrations

# Role template -> version that ships the right (departments.role_catalog). Neither is delegable,
# so no delegation approval depends on their exact rights.
YOUTH_DIRECTORS = {"youth_director": 16, "department_youth_director": 16}


def let_youth_directors_share_calendars(apps, schema_editor):
    """Creating calendar links of a department is up to the youth directors (user decision 31.12.2026)."""
    app_config = apps.get_app_config("participation")
    app_config.models_module = True
    create_permissions(app_config, apps=apps, verbosity=0)
    app_config.models_module = None
    Permission = apps.get_model("auth", "Permission")
    RoleTemplate = apps.get_model("departments", "RoleTemplate")
    right = Permission.objects.get(content_type__app_label="participation", codename="manage_department_calendar")

    templates = RoleTemplate.objects.select_related("group").filter(
        key__in=YOUTH_DIRECTORS,
        group__permissions__content_type__app_label="training",
        group__permissions__codename="view_trainingsession",
    )
    for template in templates.distinct():
        template.group.permissions.add(right)
        if template.template_version == YOUTH_DIRECTORS[template.key] - 1:
            RoleTemplate.objects.filter(pk=template.pk).update(template_version=YOUTH_DIRECTORS[template.key])


class Migration(migrations.Migration):
    dependencies = [
        ("participation", "0008_department_calendar"),
        ("departments", "0007_personal_permission_set"),
    ]

    operations = [migrations.RunPython(let_youth_directors_share_calendars, migrations.RunPython.noop)]
