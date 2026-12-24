from django.db import models


class TrainingSession(models.Model):
    """
    A single training event. Multiple groups train at the same time.
    May be part of a recurring series (series_parent FK).
    """

    class Meta:
        verbose_name = "Trainingseinheit"
        verbose_name_plural = "Trainingseinheiten"
        ordering = ["-date", "start_time"]
        constraints = [
            models.UniqueConstraint(fields=["series_uuid", "original_date"], name="unique_training_series_occurrence")
        ]
        permissions = [
            ("can_manage_training", "Kann Trainingseinheiten verwalten"),
        ]

    class RecurrenceFrequency(models.TextChoices):
        WEEKLY = "WEEKLY", "Wöchentlich"
        BIWEEKLY = "BIWEEKLY", "Zweiwöchentlich"
        MONTHLY = "MONTHLY", "Monatlich"

    class Status(models.TextChoices):
        DRAFT = "draft", "Entwurf"
        PUBLISHED = "published", "Veröffentlicht"
        COMPLETED = "completed", "Abgeschlossen"
        CANCELLED = "cancelled", "Abgesagt"

    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DRAFT, verbose_name="Status")
    title = models.CharField(max_length=300, verbose_name="Titel")
    description = models.TextField(blank=True, verbose_name="Beschreibung")

    date = models.DateField(verbose_name="Datum")
    start_time = models.TimeField(verbose_name="Beginn")
    end_time = models.TimeField(verbose_name="Ende")
    location = models.CharField(max_length=300, blank=True, verbose_name="Ort")
    notes = models.TextField(blank=True, verbose_name="Notizen")

    groups = models.ManyToManyField(
        "members.Group",
        blank=True,
        related_name="training_sessions",
        verbose_name="Gruppen",
        help_text="Leerlassen = Alle Gruppen",
    )

    # Only selected people and planners know this service exists (issue #57, training.visibility).
    restricted = models.BooleanField(default=False, verbose_name="Nur für ausgewählte Personen")

    # A course: whoever passes receives this qualification. Conditions and places are the usual participation rules.
    awards_type = models.ForeignKey(
        "qualifications.QualificationType",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="Vermittelt Qualifikation",
    )

    # When it was published or last moved: reminders due before that moment are not sent later (NOTIF-04).
    reminders_from = models.DateTimeField(null=True, blank=True, editable=False)

    # Recurrence support
    series_parent = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="series_children",
        verbose_name="Serienvorlage",
    )
    recurrence_rule = models.JSONField(
        null=True,
        blank=True,
        verbose_name="Wiederholungsregel",
        help_text='{"frequency": "WEEKLY|BIWEEKLY|MONTHLY", "end_date": "YYYY-MM-DD"}',
    )

    created_by = models.ForeignKey(
        "users.CustomUser",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_training_sessions",
        verbose_name="Erstellt von",
    )
    department = models.ForeignKey(
        "departments.Department",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name="Abteilung",
        related_name="training_sessions",
    )
    series_uuid = models.UUIDField(null=True, blank=True, db_index=True, editable=False)
    original_date = models.DateField(null=True, blank=True, editable=False)
    series_baseline_hash = models.CharField(max_length=64, blank=True, editable=False)
    # Documented when publishing despite planning warnings (TRAIN-02).
    publish_justification = models.TextField(blank=True, verbose_name="Begründung der Veröffentlichung")
    publish_warnings = models.JSONField(
        default=list, blank=True, editable=False, verbose_name="Warnungen bei Veröffentlichung"
    )
    revision = models.PositiveBigIntegerField(default=1, editable=False, verbose_name="Planversion")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.title} ({self.date})"

    @property
    def duration_minutes(self):
        """Total session duration in minutes."""
        from datetime import date, datetime

        start = datetime.combine(date.today(), self.start_time)
        end = datetime.combine(date.today(), self.end_time)
        return int((end - start).total_seconds() / 60)
