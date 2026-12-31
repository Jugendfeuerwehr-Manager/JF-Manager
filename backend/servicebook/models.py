from django.db import models

# Create your models here.
from django.urls import reverse

from members.models import Member
from users.models import CustomUser


class ReportCategory(models.TextChoices):
    """How a service counts in the DJF annual report; the portal asks for numbers per category."""

    TECHNICAL = "technical", "Feuerwehrtechnische Ausbildung"
    COMPETITION = "competition", "Wettbewerbstraining"
    GAMES = "games", "Spiele und Kreatives"
    OTHER_GROUP = "other_group", "Mit anderem Verein oder Gruppe"
    SPORT = "sport", "Sport"
    FIRST_AID = "first_aid", "Erste Hilfe und Prävention"
    MISC = "misc", "Sonstiges"
    DAY_EVENT = "day_event", "Tages- oder Sonderveranstaltung"
    NOT_COUNTED = "not_counted", "Zählt nicht mit"


#: The categories the portal counts as "Gruppenabende".
GROUP_EVENINGS = [
    ReportCategory.TECHNICAL,
    ReportCategory.COMPETITION,
    ReportCategory.GAMES,
    ReportCategory.OTHER_GROUP,
    ReportCategory.SPORT,
    ReportCategory.FIRST_AID,
    ReportCategory.MISC,
]


class ReportTopic(models.TextChoices):
    """Yes/no questions of the DJF annual report that a single service can answer with yes."""

    COMMUNITY = "community", "Teilnahme am Gemeinschaftsleben"
    EXTERNAL_EDUCATION = "external_education", "Teilnahme an externen Bildungsveranstaltungen"
    INTERNAL_EDUCATION = "internal_education", "Teilnahme an internen Bildungsveranstaltungen"
    INTERNATIONAL = "international", "Aktivitäten: internationale Jugendarbeit"
    ENVIRONMENT = "environment", "Aktivitäten: Natur / Umweltschutz"
    RECRUITING = "recruiting", "Aktivitäten: aktive Mitgliederwerbung"
    SCHOOLS = "schools", "Aktivitäten: an der Schule/Kindergärten"
    YOUTH_FLAME = "youth_flame", "Wettbewerbe: Jugendflamme"
    NATIONAL_COMPETITION = "national_competition", "Wettbewerbe: Bundeswettbewerb"
    ACHIEVEMENT_BADGE = "achievement_badge", "Wettbewerbe: Leistungsspange"
    CTIF = "ctif", "Wettbewerbe: CTIF"
    STATE_COMPETITION = "state_competition", "Wettbewerbe: landesspezifischer Wettbewerb"


class Service(models.Model):
    start = models.DateTimeField(verbose_name="Start", null=False, blank=False)
    end = models.DateTimeField(verbose_name="Ende", null=False, blank=False)
    place = models.CharField(verbose_name="Ort", null=True, blank=True, max_length=255)
    operations_manager = models.ManyToManyField(CustomUser, blank=True, verbose_name="Übungsleitung")
    topic = models.CharField(verbose_name="Thema", null=True, blank=True, max_length=255)
    description = models.TextField(verbose_name="Beschreibung", null=True, blank=True)
    events = models.TextField(verbose_name="Besondere Vorkommnisse", null=True, blank=True)
    attendees = models.ManyToManyField(Member, through="Attendance")
    department = models.ForeignKey(
        "departments.Department",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name="Abteilung",
        related_name="services",
    )
    training_session = models.OneToOneField(
        "training.TrainingSession",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="servicebook_entry",
        verbose_name="Verknüpfte Ausbildungseinheit",
    )
    # Copy of TrainingSession.restricted: the entry stays hidden when the exercise is deleted (issue #57).
    restricted = models.BooleanField(default=False, editable=False, verbose_name="Nur für ausgewählte Personen")
    # Empty = nobody decided yet; the annual report lists these services as open.
    report_category = models.CharField(
        max_length=20, choices=ReportCategory.choices, blank=True, verbose_name="Zählt in der Jahresmeldung als"
    )
    report_topics = models.JSONField(default=list, blank=True, verbose_name="Beantwortet in der Jahresmeldung")

    def has_events(self):
        return bool(self.events and len(self.events) > 0)

    def get_absolute_url(self):
        return reverse("servicebook:edit", kwargs={"pk": self.pk})

    def __str__(self):
        return f"{self.topic} am {self.start.date().__str__()}"


class Attendance(models.Model):
    STATES = (
        ("A", "Anwesend"),
        ("E", "Entschuldigt"),
        ("F", "Fehlend"),
    )
    person = models.ForeignKey(Member, on_delete=models.CASCADE, null=True)
    service = models.ForeignKey(Service, on_delete=models.CASCADE, null=True)
    state = models.CharField(max_length=1, choices=STATES, null=True)

    class Meta:
        unique_together = [["person", "service"]]
        indexes = [
            models.Index(fields=["person", "service"]),
        ]

    def __str__(self):
        return f"{self.person.name} war {self.state} bei {self.service.__str__()}"
        # return self.person.name + " war " + self.state + " bei " + self.service.__str__()


class StaffAttendance(models.Model):
    """Attendance of youth leaders and instructors, independent of exercise leadership."""

    person = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name="service_attendances")
    service = models.ForeignKey(Service, on_delete=models.CASCADE, related_name="staff_attendances")
    state = models.CharField(max_length=1, choices=Attendance.STATES)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["person", "service"], name="unique_staff_service_attendance")]
