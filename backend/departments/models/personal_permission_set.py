from django.conf import settings
from django.contrib.auth.models import Group
from django.db import models

from .department import Department


class PersonalPermissionSet(models.Model):
    """Individual permissions of one person in one department.

    The permissions live on a private group that is projected into the
    person's department membership, so every department-scoped check keeps
    working unchanged. Organisation-wide individual permissions stay on
    ``user.user_permissions``.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="personal_permission_sets",
        verbose_name="Benutzer",
    )
    department = models.ForeignKey(
        Department,
        on_delete=models.CASCADE,
        related_name="personal_permission_sets",
        verbose_name="Abteilung",
    )
    group = models.OneToOneField(
        Group,
        on_delete=models.PROTECT,
        related_name="personal_permission_set",
        verbose_name="Interne Gruppe",
    )

    class Meta:
        verbose_name = "Einzelrechte in einer Abteilung"
        verbose_name_plural = "Einzelrechte in Abteilungen"
        constraints = [
            models.UniqueConstraint(fields=["user", "department"], name="unique_personal_permission_set"),
        ]

    def __str__(self):
        return f"Einzelrechte {self.user} → {self.department}"
