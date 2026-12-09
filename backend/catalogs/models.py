from django.db import models


class ValueListEntry(models.Model):
    """Ein Wert einer Auswahlliste. ``list_key`` ist der Schlüssel der Liste (wie in MP-FEUER, z. B. ``GSO_TYP``)."""

    list_key = models.CharField(max_length=100, db_index=True, verbose_name="Liste")
    value = models.CharField(max_length=200, verbose_name="Wert")
    sort_order = models.PositiveIntegerField(default=0, verbose_name="Reihenfolge")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Auswahllisten-Wert"
        verbose_name_plural = "Auswahllisten"
        ordering = ["list_key", "sort_order", "value"]

    def __str__(self):
        return f"{self.list_key}: {self.value}"
