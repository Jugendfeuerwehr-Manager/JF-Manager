from django.db import models

from .member import Member


class EventType(models.Model):
    name = models.CharField(max_length=200, default="", verbose_name="Ereignistyp")
    department = models.ForeignKey(
        "departments.Department",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="member_event_types",
        verbose_name="Abteilung",
    )

    def __str__(self):
        return self.name


class Event(models.Model):
    type = models.ForeignKey(EventType, on_delete=models.CASCADE, null=True)
    datetime = models.DateField(verbose_name="Datum", null=False, blank=False)
    # Zeitraum-Einträge (Dienstgrad, Dienststellung, Funktion …): bis wann es galt; leer = gilt noch bzw. Einzelereignis.
    end_date = models.DateField(null=True, blank=True, verbose_name="Bis")
    title = models.CharField(max_length=200, blank=True, default="", verbose_name="Bezeichnung")
    notes = models.TextField(blank=True, default="", verbose_name="Bemerkungen")
    member = models.ForeignKey(Member, blank=False, null=True, on_delete=models.CASCADE)

    created_by = models.ForeignKey(
        "users.CustomUser",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="Erstellt von",
    )
    created_at = models.DateTimeField(auto_now_add=True, null=True, verbose_name="Erstellt am")
