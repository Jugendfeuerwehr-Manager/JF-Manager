from django.conf import settings
from django.db import models


class GroupPolicy(models.Model):
    """Whether a member may belong to several groups (issue #76).

    ``department`` NULL is the organisation row, the default for every department without a
    row of its own and for central groups. No row at all means one group per member, the
    behaviour before multiple groups existed. Read it through ``members.services.groups``.
    """

    department = models.OneToOneField(
        "departments.Department", null=True, blank=True, on_delete=models.CASCADE, related_name="group_policy"
    )
    allow_multiple_groups = models.BooleanField("Mehrere Gruppen pro Mitglied", default=False)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    updated_at = models.DateTimeField(auto_now=True)
    version = models.PositiveIntegerField(default=1)

    class Meta:
        verbose_name = "Gruppen-Einstellung"
        verbose_name_plural = "Gruppen-Einstellungen"
        constraints = [
            models.UniqueConstraint(
                fields=["department"], condition=models.Q(department__isnull=True), name="one_org_group_policy"
            ),
        ]

    def __str__(self):
        return f"Gruppen-Einstellung {self.department or 'Organisation'}"
