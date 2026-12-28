from django.db import models


class OIDCAcrMapping(models.Model):
    """Assurance level of one ``acr`` value; values without a mapping count as one factor."""

    class Level(models.TextChoices):
        AAL1 = "aal1", "Ein Faktor"
        AAL2 = "aal2", "Zwei Faktoren"

    oidc_config = models.ForeignKey(
        "settings_manager.OIDCConfig",
        on_delete=models.CASCADE,
        related_name="acr_mappings",
        verbose_name="OIDC Konfiguration",
    )
    acr_value = models.CharField(max_length=255, verbose_name="acr-Wert")
    level = models.CharField(max_length=4, choices=Level.choices, verbose_name="Stufe")

    class Meta:
        verbose_name = "OIDC acr-Zuordnung"
        verbose_name_plural = "OIDC acr-Zuordnungen"
        ordering = ["level", "acr_value"]
        constraints = [models.UniqueConstraint(fields=["oidc_config", "acr_value"], name="unique_oidc_acr_value")]

    def __str__(self):
        return f"{self.acr_value} → {self.level}"
