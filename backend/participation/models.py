"""Participation in planned services (PART-01.1, concept 4.5 and 5.1).

Positions (``Slot``), minimum staffing and the waiting list per position belong to PART-04
(concept 4.7).
"""

from datetime import time

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q, Value


class Mode(models.TextChoices):
    OPT_OUT = "opt_out", "Abmeldung"
    OPT_IN = "opt_in", "Anmeldung"
    ASSIGNMENT = "assignment", "Zuteilung"


class WaitlistMode(models.TextChoices):
    AUTO = "auto", "Automatisch nachrücken"
    MANUAL = "manual", "Manuell"


class ParticipationDefaults(models.Model):
    """Defaults per department; ``department`` NULL is the organisation row (E3, E4, E5)."""

    department = models.ForeignKey(
        "departments.Department",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="participation_defaults",
        verbose_name="Abteilung",
    )
    mode = models.CharField(max_length=12, choices=Mode.choices, default=Mode.OPT_OUT, verbose_name="Teilnahmemodus")
    registration_offset_h = models.PositiveIntegerField(
        default=48, validators=[MaxValueValidator(24 * 90)], verbose_name="Anmeldeschluss (Stunden vor Beginn)"
    )
    cancellation_offset_h = models.PositiveIntegerField(
        default=2, validators=[MaxValueValidator(24 * 90)], verbose_name="Abmeldeschluss (Stunden vor Beginn)"
    )
    waitlist_mode = models.CharField(
        max_length=8, choices=WaitlistMode.choices, default=WaitlistMode.AUTO, verbose_name="Warteliste"
    )
    urgent_notice_h = models.PositiveIntegerField(
        default=24,
        validators=[MinValueValidator(0), MaxValueValidator(24 * 90)],
        verbose_name="Sofortmeldung bei Änderung (Stunden vor Beginn)",
    )
    # Answers of the staff themselves and reminders (issue #57); everything is off until switched on.
    staff_request = models.BooleanField(default=False, verbose_name="Betreuende um Rückmeldung bitten")
    staff_response_offset_h = models.PositiveIntegerField(
        default=48,
        validators=[MaxValueValidator(24 * 90)],
        verbose_name="Rückmeldefrist für Betreuende (Stunden vor Beginn)",
    )
    decline_reason_required = models.BooleanField(default=False, verbose_name="Grund bei Absage verlangen")
    # Hours before the response deadline ("open") and before the start ("start").
    reminders_open = models.JSONField(default=list, blank=True)
    reminders_start = models.JSONField(default=list, blank=True)
    quiet_from = models.TimeField(default=time(21), verbose_name="Nachtruhe ab")
    quiet_until = models.TimeField(default=time(8), verbose_name="Nachtruhe bis")
    version = models.PositiveIntegerField(default=1)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Teilnahme-Standard"
        verbose_name_plural = "Teilnahme-Standards"
        constraints = [
            models.UniqueConstraint(
                fields=["department"], condition=Q(department__isnull=False), name="participation_defaults_dept_unique"
            ),
            # One organisation row: every row with a NULL department collides on the constant.
            models.UniqueConstraint(
                Value(1), condition=Q(department__isnull=True), name="participation_defaults_org_unique"
            ),
        ]

    def __str__(self):
        return f"Standard {self.department or 'Organisation'}"


class StaffCircle(models.Model):
    """Named group of staff accounts of one department who are asked for a service (issue #57, E20).

    A circle only decides who is asked; it never grants a right. Its people are the chosen accounts
    and everybody holding one of ``roles`` in the department. The default circle replaces the
    built-in one (all staff who may record attendance).
    """

    department = models.ForeignKey("departments.Department", on_delete=models.CASCADE, related_name="staff_circles")
    name = models.CharField(max_length=80, verbose_name="Name")
    users = models.ManyToManyField(settings.AUTH_USER_MODEL, blank=True, related_name="staff_circles")
    roles = models.ManyToManyField("auth.Group", blank=True, related_name="+")
    is_default = models.BooleanField(default=False, verbose_name="Standardkreis")
    archived_at = models.DateTimeField(null=True, blank=True)
    version = models.PositiveIntegerField(default=1)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Personenkreis"
        verbose_name_plural = "Personenkreise"
        ordering = ["name", "pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["department"],
                condition=Q(is_default=True, archived_at__isnull=True),
                name="staff_circle_one_default",
            ),
        ]

    def __str__(self):
        return self.name


class SessionParticipation(models.Model):
    session = models.OneToOneField(
        "training.TrainingSession", on_delete=models.CASCADE, related_name="participation", verbose_name="Dienst"
    )
    mode = models.CharField(max_length=12, choices=Mode.choices, default=Mode.OPT_OUT, verbose_name="Teilnahmemodus")
    portal_visible = models.BooleanField(default=True, verbose_name="Im Portal sichtbar")
    public_note = models.CharField(max_length=1000, blank=True, default="", verbose_name="Hinweis für Teilnehmende")
    registration_opens_at = models.DateTimeField(null=True, blank=True)
    registration_closes_at = models.DateTimeField(null=True, blank=True)
    cancellation_closes_at = models.DateTimeField(null=True, blank=True)
    # With positions this is derived: sum of the position maxima plus ``extra_places`` (concept 4.7).
    max_participants = models.PositiveIntegerField(null=True, blank=True)
    min_participants = models.PositiveIntegerField(null=True, blank=True)
    # "Weitere Teilnehmende ohne Position" (e.g. guests); only meaningful with positions.
    extra_places = models.PositiveIntegerField(null=True, blank=True, verbose_name="Weitere Plätze ohne Position")
    waitlist_mode = models.CharField(max_length=8, choices=WaitlistMode.choices, default=WaitlistMode.AUTO)
    # Rule language v1 (participation.rules); {} means no requirement.
    eligibility = models.JSONField(default=dict, blank=True)
    revision = models.PositiveBigIntegerField(default=1)
    # Assignment mode (PART-04.4): draft {"entries": {member_id: slot_id | "extra"}} until published.
    assignment_draft = models.JSONField(default=dict, blank=True)
    assignment_published_at = models.DateTimeField(null=True, blank=True)
    # "Bewerbungen offen lassen": unassigned applicants stay applied instead of not selected.
    assignment_keep_open = models.BooleanField(default=False)
    # Last "Um Rückmeldung bitten" (NOTIF-02.3); a new request is possible after REQUEST_INTERVAL.
    response_requested_at = models.DateTimeField(null=True, blank=True)
    # Staffing template the configuration was copied from (PART-04.5); later template changes do not apply.
    template_source = models.ForeignKey(
        "participation.StaffingTemplate", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    # Answers of the staff (issue #57). NULL follows the defaults; without circles and people the
    # default circle of the department is asked.
    staff_request = models.BooleanField(null=True, blank=True, verbose_name="Betreuende um Rückmeldung bitten")
    staff_circles = models.ManyToManyField(StaffCircle, blank=True, related_name="+")
    staff_users = models.ManyToManyField(settings.AUTH_USER_MODEL, blank=True, related_name="+")
    staff_response_closes_at = models.DateTimeField(null=True, blank=True)
    staff_requested_at = models.DateTimeField(null=True, blank=True)
    # NULL follows the defaults, otherwise {"open": [hours], "start": [hours]}; empty lists mean none.
    reminders = models.JSONField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Teilnahme-Konfiguration"
        verbose_name_plural = "Teilnahme-Konfigurationen"

    def __str__(self):
        return f"Teilnahme {self.session_id}"


class Slot(models.Model):
    """A named position of a service with minimum (staffing) and maximum (places) and its own rule."""

    participation = models.ForeignKey(
        SessionParticipation, on_delete=models.CASCADE, related_name="slots", verbose_name="Teilnahme"
    )
    label = models.CharField(max_length=80, verbose_name="Bezeichnung")
    min_count = models.PositiveSmallIntegerField(default=0, verbose_name="Mindestens")
    max_count = models.PositiveSmallIntegerField(default=1, verbose_name="Plätze")
    # Rule language v1 (participation.rules), in addition to the general requirements; {} = none.
    rule = models.JSONField(default=dict, blank=True)
    position = models.PositiveSmallIntegerField(default=0, verbose_name="Reihenfolge")

    class Meta:
        verbose_name = "Position"
        verbose_name_plural = "Positionen"
        ordering = ["position", "pk"]
        constraints = [
            models.CheckConstraint(condition=Q(min_count__lte=models.F("max_count")), name="slot_min_lte_max"),
            models.CheckConstraint(condition=Q(max_count__gte=1), name="slot_max_positive"),
        ]

    def __str__(self):
        return self.label


class Registration(models.Model):
    class State(models.TextChoices):
        # In opt-out services "registered" is the confirmed/expected state: it is what a taken-back
        # cancellation returns to; a person without a row is "expected" as well (no row is ever deleted).
        REGISTERED = "registered", "Angemeldet"
        WAITLISTED = "waitlisted", "Warteliste"
        APPLIED = "applied", "Beworben"
        ASSIGNED = "assigned", "Zugeteilt"
        NOT_SELECTED = "not_selected", "Nicht berücksichtigt"
        CANCELLED = "cancelled", "Abgemeldet"

    class Reason(models.TextChoices):
        ILLNESS = "krankheit", "Krankheit"
        SCHOOL_WORK = "schule_beruf", "Schule/Beruf"
        HOLIDAY = "urlaub", "Urlaub"
        FAMILY = "familie", "Familie"
        OTHER = "sonstiges", "Sonstiges"

    class Source(models.TextChoices):
        PORTAL_PARENT = "portal_parent", "Elternkonto"
        PORTAL_MEMBER = "portal_member", "Mitgliedskonto"
        STAFF = "staff", "Betreuende"

    session = models.ForeignKey("training.TrainingSession", on_delete=models.CASCADE, related_name="registrations")
    member = models.ForeignKey("members.Member", on_delete=models.CASCADE, related_name="registrations")
    state = models.CharField(max_length=12, choices=State.choices)
    # Position held while registered/assigned (NULL: no positions or a place without position).
    slot = models.ForeignKey(Slot, null=True, blank=True, on_delete=models.SET_NULL, related_name="registrations")
    # Position asked for (Anmeldung) or wished (Zuteilung, Q3); NULL = any suitable position.
    preferred_slot = models.ForeignKey(Slot, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    reason_category = models.CharField(max_length=12, choices=Reason.choices, blank=True, default="")
    # Short free text, visible to responsible staff only, deleted 90 days after the service (D4).
    reason_note = models.CharField(max_length=200, blank=True, default="")
    source = models.CharField(max_length=14, choices=Source.choices)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    state_changed_at = models.DateTimeField()
    conflict = models.BooleanField(default=False)
    conflict_reasons = models.JSONField(default=list, blank=True)
    late = models.BooleanField(default=False)
    version = models.PositiveIntegerField(default=1)

    class Meta:
        verbose_name = "Meldung"
        verbose_name_plural = "Meldungen"
        constraints = [models.UniqueConstraint(fields=["session", "member"], name="registration_unique_member")]
        indexes = [models.Index(fields=["session", "state", "created_at"], name="registration_session_state")]

    def __str__(self):
        return f"{self.member_id} @ {self.session_id}: {self.state}"


class RegistrationEvent(models.Model):
    """Append-only history of state changes."""

    registration = models.ForeignKey(Registration, on_delete=models.CASCADE, related_name="events")
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    from_state = models.CharField(max_length=12, blank=True, default="")
    to_state = models.CharField(max_length=12)
    at = models.DateTimeField()
    via = models.CharField(max_length=14)  # a Registration.Source value or "system" (waitlist promotion)

    class Meta:
        ordering = ["at", "pk"]

    def save(self, *args, **kwargs):
        if self.pk:
            raise ValueError("RegistrationEvent is append-only.")
        super().save(*args, **kwargs)


class RegistrationSeen(models.Model):
    """When a staff account last looked at the registrations of a service (NOTIF-02.3).

    Responses recorded later by someone else count as new in the calendar and the planner.
    """

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    session = models.ForeignKey("training.TrainingSession", on_delete=models.CASCADE, related_name="+")
    seen_at = models.DateTimeField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "session"], name="unique_registration_seen")]


class StaffResponse(models.Model):
    """Whether a staff account comes to a planned service (issue #57, E20).

    Independent of ``Registration``: places, waiting list and requirements do not apply to staff.
    Written only through ``participation.staff_responses``.
    """

    class State(models.TextChoices):
        YES = "yes", "Zugesagt"
        NO = "no", "Abgesagt"

    class Source(models.TextChoices):
        SELF = "self", "Selbst"
        STAFF = "staff", "Durch Planende"

    session = models.ForeignKey("training.TrainingSession", on_delete=models.CASCADE, related_name="staff_responses")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="staff_responses")
    state = models.CharField(max_length=3, choices=State.choices)
    reason_category = models.CharField(max_length=12, choices=Registration.Reason.choices, blank=True, default="")
    # Short free text, visible to planners only, deleted 90 days after the service (D4).
    reason_note = models.CharField(max_length=200, blank=True, default="")
    source = models.CharField(max_length=5, choices=Source.choices)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    late = models.BooleanField(default=False)
    responded_at = models.DateTimeField()
    version = models.PositiveIntegerField(default=1)

    class Meta:
        verbose_name = "Rückmeldung (Betreuende)"
        verbose_name_plural = "Rückmeldungen (Betreuende)"
        constraints = [models.UniqueConstraint(fields=["session", "user"], name="staff_response_unique_user")]

    def __str__(self):
        return f"{self.user_id} @ {self.session_id}: {self.state}"


class StaffingTemplate(models.Model):
    """Reusable staffing (PART-04.5): mode, requirements, positions, numbers and waiting list.

    ``department`` NULL is an organisation-wide template. Applying copies ``body`` into a service;
    later changes of the template never reach services that used it (concept 4.7).
    """

    name = models.CharField(max_length=120, verbose_name="Name")
    description = models.CharField(max_length=1000, blank=True, default="", verbose_name="Beschreibung")
    department = models.ForeignKey(
        "departments.Department",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="staffing_templates",
        verbose_name="Abteilung",
    )
    # {mode, eligibility, max_participants, min_participants, extra_places, waitlist_mode, slots: [...]}
    body = models.JSONField(default=dict, blank=True)
    version = models.PositiveIntegerField(default=1)
    archived_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Besetzungsvorlage"
        verbose_name_plural = "Besetzungsvorlagen"
        ordering = ["name", "pk"]

    def __str__(self):
        return self.name


class TemplateParticipation(models.Model):
    """Participation configuration carried by an exercise template (TRAIN-03), as an independent copy."""

    template = models.OneToOneField("training.TrainingTemplate", on_delete=models.CASCADE, related_name="participation")
    body = models.JSONField(default=dict, blank=True)
    staffing_template = models.ForeignKey(
        StaffingTemplate, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    # {restricted, staff_request, circles, users, reminders} (issue #57)
    staff = models.JSONField(default=dict, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Teilnahme der Übungsvorlage"
        verbose_name_plural = "Teilnahme der Übungsvorlagen"


class CalendarAddress(models.Model):
    """What every secret calendar address has in common; see ``participation.calendar_feed``."""

    name = models.CharField(max_length=60, verbose_name="Gerät oder Kalender")
    token_hash = models.CharField(max_length=64, unique=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    last_used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        abstract = True


class CalendarSubscription(CalendarAddress):
    """Address under which a calendar app reads the own services of one account (CAL-01, issue #57).

    Only the SHA-256 hash of the random address is stored; the address itself is shown once when it
    is created. Revoking deletes the row. See ``participation.calendar_feed``.
    """

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="calendar_subscriptions")

    class Meta:
        verbose_name = "Kalender-Abo"
        verbose_name_plural = "Kalender-Abos"
        ordering = ["-created_at", "-pk"]

    def __str__(self):
        return f"{self.name} ({self.user_id})"


class DepartmentCalendar(CalendarAddress):
    """Address under which another system (e.g. a station monitor) reads the services of a department.

    It belongs to the department, not to the account that created it, so a monitor keeps working when
    that person leaves. See ``participation.department_calendar``.
    """

    department = models.ForeignKey(
        "departments.Department", on_delete=models.CASCADE, related_name="calendar_addresses", verbose_name="Abteilung"
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        verbose_name = "Abteilungskalender"
        verbose_name_plural = "Abteilungskalender"
        ordering = ["-created_at", "-pk"]
        default_permissions = ()
        permissions = [("manage_department_calendar", "Kann Kalender-Links der Abteilung verwalten")]

    def __str__(self):
        return f"{self.name} ({self.department_id})"
