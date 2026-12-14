from django.db import models

from jf_manager_backend.encrypted_fields import EncryptedTextField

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
    # Default for new entries of this type; each entry can deviate (issue #58).
    parent_visible = models.BooleanField(default=False, verbose_name="Im Elternportal sichtbar")

    def __str__(self):
        return self.name


class Event(models.Model):
    """An entry in a member's history ("Eintrag").

    The text lives in exactly one of two columns: ``notes_encrypted`` for entries
    shown to parents (always) and for internal entries while the setting
    ``privacy__encrypt_entry_notes`` is on, ``notes`` otherwise. Read and write it
    through ``text``; ``save()`` puts it into the right column.
    """

    type = models.ForeignKey(EventType, on_delete=models.CASCADE, null=True)
    datetime = models.DateField(verbose_name="Datum", null=False, blank=False)
    # Zeitraum-Einträge (Dienstgrad, Dienststellung, Funktion …): bis wann es galt; leer = gilt noch bzw. Einzelereignis.
    end_date = models.DateField(null=True, blank=True, verbose_name="Bis")
    title = models.CharField(max_length=200, blank=True, default="", verbose_name="Bezeichnung")
    notes = models.TextField(blank=True, default="", verbose_name="Bemerkungen")
    notes_encrypted = EncryptedTextField(blank=True, default="", verbose_name="Bemerkungen (verschlüsselt)")
    member = models.ForeignKey(Member, blank=False, null=True, on_delete=models.CASCADE)
    service = models.ForeignKey(
        "servicebook.Service",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="member_events",
        verbose_name="Dienst",
    )
    parent_visible = models.BooleanField(default=False, verbose_name="Für Eltern sichtbar")
    # First time the entry became visible to parents; parents are notified once.
    published_at = models.DateTimeField(null=True, blank=True, verbose_name="Für Eltern freigegeben am")

    created_by = models.ForeignKey(
        "users.CustomUser",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="Erstellt von",
    )
    created_at = models.DateTimeField(auto_now_add=True, null=True, verbose_name="Erstellt am")
    updated_by = models.ForeignKey(
        "users.CustomUser",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="Geändert von",
    )
    updated_at = models.DateTimeField(auto_now=True, null=True, verbose_name="Geändert am")

    @property
    def text(self):
        return self.notes_encrypted or self.notes

    @text.setter
    def text(self, value):
        self.notes, self.notes_encrypted = value or "", ""

    def encrypts_text(self):
        if self.parent_visible:
            return True
        from members.services.parent_notes import encryption_enabled

        return encryption_enabled()

    def save(self, *args, **kwargs):
        value = self.text
        if self.encrypts_text():
            self.notes, self.notes_encrypted = "", value
        else:
            self.notes, self.notes_encrypted = value, ""
        update_fields = kwargs.get("update_fields")
        if update_fields is not None:
            kwargs["update_fields"] = {*update_fields, "notes", "notes_encrypted", "updated_at"}
        super().save(*args, **kwargs)
