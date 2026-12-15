"""Stocktaking: count what is physically in the storage locations and book the differences.

A count never changes stock by itself. Counting writes lines; only booking a
reviewed count posts ledger movements (``inventory.Transaction``), so the
stock ledger stays the single source of quantities.
"""

from django.conf import settings
from django.db import models
from django.db.models import Q


class StockCount(models.Model):
    class Status(models.TextChoices):
        OPEN = "open", "Läuft"
        BOOKED = "booked", "Gebucht"
        CANCELLED = "cancelled", "Abgebrochen"

    title = models.CharField(max_length=200, verbose_name="Titel")
    department = models.ForeignKey(
        "departments.Department",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="stock_counts",
        verbose_name="Abteilung",
        help_text="Leer für das zentrale Lager der Organisation.",
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.OPEN, verbose_name="Status")
    blind = models.BooleanField(
        default=True,
        verbose_name="Blindzählung",
        help_text="Die Soll-Menge wird erst beim Abschluss eines Bereichs oder Artikels gezeigt.",
    )
    note = models.TextField(blank=True, default="", verbose_name="Notiz")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Gestartet am")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, related_name="+", verbose_name="Gestartet von"
    )
    closed_at = models.DateTimeField(null=True, blank=True, verbose_name="Abgeschlossen am")
    closed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="Abgeschlossen von",
    )

    class Meta:
        verbose_name = "Inventur"
        verbose_name_plural = "Inventuren"
        ordering = ["-created_at", "-pk"]
        permissions = [
            ("count_stockcount", "Inventur zählen"),
            ("book_stockcount", "Inventur anlegen, prüfen und buchen"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["department"], condition=Q(status="open"), name="stockcount_one_open_per_department"
            ),
        ]

    def __str__(self):
        return self.title

    @property
    def is_open(self):
        return self.status == self.Status.OPEN


class StockCountArea(models.Model):
    """One storage location in the scope of a count: counted 'by place'."""

    count = models.ForeignKey(StockCount, on_delete=models.CASCADE, related_name="areas")
    location = models.ForeignKey("inventory.StorageLocation", on_delete=models.PROTECT, related_name="+")
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    completed_at = models.DateTimeField(null=True, blank=True)
    completed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        verbose_name = "Inventurbereich"
        verbose_name_plural = "Inventurbereiche"
        constraints = [models.UniqueConstraint(fields=["count", "location"], name="stockcountarea_unique_location")]


class StockCountArticle(models.Model):
    """Progress of one article counted 'by article' across all locations of the count."""

    count = models.ForeignKey(StockCount, on_delete=models.CASCADE, related_name="articles")
    item = models.ForeignKey("inventory.Item", on_delete=models.PROTECT, related_name="+")
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    completed_at = models.DateTimeField(null=True, blank=True)
    completed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        verbose_name = "Inventurartikel"
        verbose_name_plural = "Inventurartikel"
        constraints = [models.UniqueConstraint(fields=["count", "item"], name="stockcountarticle_unique_item")]


class StockCountLine(models.Model):
    """The counted quantity of one article or size at one location."""

    class ReviewStatus(models.TextChoices):
        OPEN = "open", "Offen"
        CONFIRMED = "confirmed", "Bestätigt"
        RECOUNT = "recount", "Nachzählen"

    class Resolution(models.TextChoices):
        NONE = "", "Ungeklärt"
        ADJUST = "adjust", "Inventurdifferenz"
        DISCARD = "discard", "Aussortierung"
        LOAN = "loan", "Ausgabe an Mitglied nachbuchen"
        MOVE = "move", "Umlagerung"

    count = models.ForeignKey(StockCount, on_delete=models.CASCADE, related_name="lines")
    location = models.ForeignKey("inventory.StorageLocation", on_delete=models.PROTECT, related_name="+")
    item = models.ForeignKey("inventory.Item", on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    item_variant = models.ForeignKey(
        "inventory.ItemVariant", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    counted_quantity = models.PositiveIntegerField(null=True, blank=True, verbose_name="Gezählt")
    counted_at = models.DateTimeField(null=True, blank=True)
    counted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    review_status = models.CharField(max_length=20, choices=ReviewStatus.choices, default=ReviewStatus.OPEN)
    resolution = models.CharField(max_length=20, choices=Resolution.choices, blank=True, default="")
    discard_reason = models.CharField(max_length=20, blank=True, default="")
    resolution_member = models.ForeignKey(
        "members.Member", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    resolution_location = models.ForeignKey(
        "inventory.StorageLocation", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    resolution_note = models.CharField(max_length=500, blank=True, default="")
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    # Frozen at booking for the history ("weicht immer wieder ab").
    booked_expected = models.IntegerField(null=True, blank=True)
    booked_difference = models.IntegerField(null=True, blank=True)

    class Meta:
        verbose_name = "Inventurposition"
        verbose_name_plural = "Inventurpositionen"
        constraints = [
            models.CheckConstraint(
                check=Q(item__isnull=False, item_variant__isnull=True)
                | Q(item__isnull=True, item_variant__isnull=False),
                name="stockcountline_item_xor_variant",
            ),
            models.UniqueConstraint(
                fields=["count", "location", "item"],
                condition=Q(item__isnull=False),
                name="stockcountline_unique_item",
            ),
            models.UniqueConstraint(
                fields=["count", "location", "item_variant"],
                condition=Q(item_variant__isnull=False),
                name="stockcountline_unique_variant",
            ),
        ]


class StockCountOperation(models.Model):
    """A replayed counting step (offline queue, double tap) is applied only once."""

    count = models.ForeignKey(StockCount, on_delete=models.CASCADE, related_name="+")
    key = models.CharField(max_length=64)
    line = models.ForeignKey(StockCountLine, on_delete=models.CASCADE, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["count", "key"], name="stockcountoperation_unique_key")]


class StockCountBooking(models.Model):
    """Ledger movement posted when a count was booked."""

    count = models.ForeignKey(StockCount, on_delete=models.PROTECT, related_name="bookings")
    line = models.ForeignKey(StockCountLine, on_delete=models.PROTECT, related_name="bookings")
    transaction = models.OneToOneField("inventory.Transaction", on_delete=models.PROTECT, related_name="+")

    class Meta:
        verbose_name = "Inventurbuchung"
        verbose_name_plural = "Inventurbuchungen"
