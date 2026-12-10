from django.apps import AppConfig


class DepartmentsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "departments"
    verbose_name = "Abteilungen"

    def ready(self):
        from django.db.models.signals import post_delete, post_migrate

        from departments.bootstrap import seed_standard_roles_after_migration
        from departments.models import PersonalPermissionSet
        from departments.services.individual_permissions import drop_private_group

        post_migrate.connect(seed_standard_roles_after_migration, dispatch_uid="departments.seed_standard_roles")
        post_delete.connect(drop_private_group, sender=PersonalPermissionSet, dispatch_uid="departments.personal_group")
