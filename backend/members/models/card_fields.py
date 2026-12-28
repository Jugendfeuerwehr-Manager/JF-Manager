from django.conf import settings
from django.db import models


class MemberCardFields(models.Model):
    """Which one or two fields the member cards on phones show below the name (issue #70).

    ``department`` NULL is the organisation row, the default for every department without a row
    of its own. Read and write it through ``members.services.card_fields``.
    """

    department = models.OneToOneField(
        "departments.Department", null=True, blank=True, on_delete=models.CASCADE, related_name="member_card_fields"
    )
    fields = models.JSONField("Angaben auf der Karte", default=list, blank=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    updated_at = models.DateTimeField(auto_now=True)
    version = models.PositiveIntegerField(default=1)

    class Meta:
        verbose_name = "Handykarten-Einstellung"
        verbose_name_plural = "Handykarten-Einstellungen"
        constraints = [
            # One organisation row: every row with a NULL department collides on the constant.
            models.UniqueConstraint(
                models.Value(1), condition=models.Q(department__isnull=True), name="one_org_member_card_fields"
            ),
        ]

    def __str__(self):
        return f"Handykarten {self.department or 'Organisation'}"
