"""Regeln für Ehrungen und Beförderungen (MPF ``PAR_EHR``/``PAR_EHR_REGEL``, ``PAR_BEFOERD``/``PAR_BEFOERD_REGEL``).

Aus den Regeln berechnet der JF Manager, wer fällig ist; eingetragen wird die Ehrung bzw. Beförderung als
Werdegang-Eintrag am Mitglied (und damit auch in MPF ``PER_HIST``).
"""

from django.db import models


class AwardRule(models.Model):
    class Kind(models.TextChoices):
        HONOUR = "honour", "Ehrung"
        PROMOTION = "promotion", "Beförderung"

    class Gender(models.TextChoices):
        ANY = "", "alle"
        MALE = "male", "männlich"
        FEMALE = "female", "weiblich"

    kind = models.CharField(max_length=10, choices=Kind.choices, verbose_name="Art")
    name = models.CharField(
        max_length=60, verbose_name="Ehrung / Dienstgrad", help_text="Ehrung bzw. Dienstgrad, zu dem befördert wird"
    )
    person_kind = models.CharField(
        max_length=3,
        default="PER",
        verbose_name="Personenart",
        help_text="PER Einsatzabteilung, JUG Jugend, KIN Kinder",
    )
    level = models.CharField(max_length=5, blank=True, default="", verbose_name="Stufe")
    # Ehrung
    years_of_service = models.PositiveSmallIntegerField(null=True, blank=True, verbose_name="Dienstjahre")
    service_from_age = models.PositiveSmallIntegerField(
        null=True, blank=True, verbose_name="Dienstzeit zählt ab Alter", help_text="Jahre vor diesem Alter zählen nicht"
    )
    counts_active = models.BooleanField(default=True, verbose_name="Merkmal EA (MPF)")
    counts_other = models.BooleanField(default=False, verbose_name="Merkmal AD (MPF)")
    # Beförderung
    gender = models.CharField(max_length=6, choices=Gender.choices, blank=True, default="", verbose_name="Geschlecht")
    previous_rank = models.CharField(max_length=60, blank=True, default="", verbose_name="Bisheriger Dienstgrad")
    years_in_rank = models.PositiveSmallIntegerField(null=True, blank=True, verbose_name="Jahre im Dienstgrad")
    min_age = models.PositiveSmallIntegerField(null=True, blank=True, verbose_name="Mindestalter")
    required_course = models.CharField(max_length=60, blank=True, default="", verbose_name="Pflichtlehrgang")
    course_count = models.PositiveSmallIntegerField(null=True, blank=True, verbose_name="Anzahl Pflichtlehrgänge")
    other_course = models.CharField(max_length=60, blank=True, default="", verbose_name="Sonstiger Lehrgang")
    other_course_count = models.PositiveSmallIntegerField(
        null=True, blank=True, verbose_name="Anzahl sonstige Lehrgänge"
    )
    position = models.CharField(max_length=60, blank=True, default="", verbose_name="Dienststellung")
    # Bedingungen: [{"type": "require"|"exclude", "category": "Ehrung"|"Einheit"|…, "value": "…"}]
    conditions = models.JSONField(default=list, blank=True, verbose_name="Voraussetzungen und Ausnahmen")
    is_active = models.BooleanField(default=True, verbose_name="Aktiv")
    external_id = models.CharField(
        max_length=80,
        blank=True,
        default="",
        db_index=True,
        verbose_name="MPF-Kennung",
        help_text="leer = im JF Manager angelegt",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Regel (Ehrung/Beförderung)"
        verbose_name_plural = "Regeln für Ehrungen und Beförderungen"
        ordering = ["kind", "person_kind", "years_of_service", "name"]

    def __str__(self):
        return f"{self.get_kind_display()}: {self.name}"

    @property
    def from_mpf(self):
        return bool(self.external_id)
