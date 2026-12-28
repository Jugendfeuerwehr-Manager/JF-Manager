from django.contrib.auth.models import AbstractUser
from django.core.validators import RegexValidator
from django.db import models
from django.urls import reverse
from phonenumber_field.modelfields import PhoneNumberField

from jf_manager_backend.encrypted_fields import StrictEncryptedCharField


# Create your models here.
class CustomUser(AbstractUser):
    # add additional fields in here

    class Meta(AbstractUser.Meta):
        constraints = [
            models.UniqueConstraint(
                fields=["oidc_issuer", "oidc_subject"],
                condition=~models.Q(oidc_subject=""),
                name="unique_oidc_identity",
            ),
            # Portal accounts (parents, members) never become staff and never come
            # from LDAP/OIDC; the portal boundary relies on this (PORTAL-01).
            models.CheckConstraint(
                condition=models.Q(account_kind="staff")
                | models.Q(is_staff=False, is_superuser=False, auth_source="local"),
                name="portal_account_is_plain_local",
            ),
        ]

    class AuthSource(models.TextChoices):
        LOCAL = "local", "Lokal"
        LDAP = "ldap", "LDAP"
        OIDC = "oidc", "OIDC"

    auth_source = models.CharField(
        max_length=10,
        choices=AuthSource.choices,
        default=AuthSource.LOCAL,
        verbose_name="Authentifizierungsquelle",
        help_text="Gibt an, ob der Benutzer lokal oder über ein externes System (LDAP/OIDC) verwaltet wird.",
    )

    class AccountKind(models.TextChoices):
        STAFF = "staff", "Verwaltung"
        PORTAL = "portal", "Portal (Eltern/Mitglied)"

    account_kind = models.CharField(
        max_length=10,
        choices=AccountKind.choices,
        default=AccountKind.STAFF,
        verbose_name="Kontoart",
        help_text="Portalkonten (Eltern, Mitglieder) erreichen nur Portalfunktionen und erhalten nie Rollen.",
    )

    oidc_issuer = models.CharField(max_length=500, blank=True, default="", editable=False)
    oidc_subject = models.CharField(max_length=255, blank=True, default="", editable=False)

    phone = PhoneNumberField(blank=True)
    mobile_phone = PhoneNumberField(blank=True)
    street = models.CharField(max_length=200, blank=True, default="")
    zip_code = models.CharField(max_length=200, blank=True, default="")
    city = models.CharField(max_length=200, blank=True, default="")

    # TODO: Add pre_delete hook to make sure to remove the file, not just the DB Recoard.
    avatar = models.ImageField(blank=True)

    # Email signature for bulk emails
    email_signature = models.TextField(
        blank=True, default="", verbose_name="E-Mail-Signatur", help_text="Ihre persönliche Signatur für E-Mails"
    )

    THEME_MODE_CHOICES = [
        ("light", "Light"),
        ("dark", "Dark"),
        ("system", "System"),
    ]
    theme_mode = models.CharField(
        max_length=10,
        choices=THEME_MODE_CHOICES,
        default="system",
        verbose_name="Theme-Modus",
        help_text="Bevorzugter Farbmodus (Hell, Dunkel, System)",
    )

    # Device types that already showed the one-time install guide or run the installed app. Kept on
    # the account because Safari and the home screen app do not share their storage.
    INSTALL_GUIDE_DEVICES = ["ios", "android", "desktop"]
    install_guide_seen = models.JSONField(default=list, blank=True, editable=False)

    # Address of the module in the middle of the bottom bar on phones. Only a shortcut: the page checks its own rights.
    quick_module = models.CharField(
        max_length=60,
        blank=True,
        default="",
        validators=[RegexValidator(r"^/[a-z][a-z-]*(/[a-z][a-z-]*)*\Z", "Ungültiges Modul.")],
    )

    favorite_department = models.ForeignKey(
        "departments.Department",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="favorite_users",
        verbose_name="Bevorzugte Abteilung",
        help_text="Wird beim Login als Standard-Abteilung gewählt",
    )

    @property
    def is_portal_account(self):
        return self.account_kind == self.AccountKind.PORTAL

    def __str__(self):
        if self.last_name and self.first_name:
            return self.get_full_name()
        else:
            return self.username

    def get_absolute_url(self):
        return reverse("users:profile", kwargs={"pk": self.pk})

    """
    As we do not want users to save their 10MB DSLR Picutres on our Disk, we compress them on save.
    """

    def save(self, *args, **kwargs):
        if self.avatar and not self.avatar._committed:
            from jf_manager_backend.upload_safety import clean_avatar

            self.avatar = clean_avatar(self.avatar)
        super().save(*args, **kwargs)


class MFADevice(models.Model):
    """TOTP authenticator of one user; the shared secret is stored encrypted."""

    user = models.OneToOneField(CustomUser, on_delete=models.CASCADE, related_name="mfa_device")
    secret = StrictEncryptedCharField(max_length=64)
    confirmed_at = models.DateTimeField(null=True, blank=True)
    # Highest accepted TOTP time step; codes at or below it are replays.
    last_used_step = models.BigIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "MFA-Gerät"
        verbose_name_plural = "MFA-Geräte"

    @property
    def is_confirmed(self):
        return self.confirmed_at is not None


class MFARecoveryCode(models.Model):
    """One-time recovery code; only a salted SHA-256 digest is stored."""

    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name="mfa_recovery_codes")
    salt = models.CharField(max_length=32)
    code_hash = models.CharField(max_length=64)
    used_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "MFA-Wiederherstellungscode"
        verbose_name_plural = "MFA-Wiederherstellungscodes"


class PasskeyCredential(models.Model):
    """WebAuthn credential (passkey or security key) used as second factor.

    Only the public key is stored; it is not secret. The signature counter
    detects cloned authenticators that report counters.
    """

    MAX_PER_USER = 10

    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name="passkeys")
    name = models.CharField(max_length=64)
    credential_id = models.BinaryField(max_length=1024, unique=True)
    public_key = models.BinaryField(max_length=2048)
    sign_count = models.BigIntegerField(default=0)
    transports = models.JSONField(default=list, blank=True)
    backed_up = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    last_used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "Passkey"
        verbose_name_plural = "Passkeys"
        ordering = ["created_at"]


class UserSession(models.Model):
    """Signed-in device shown in the profile so a user can end it remotely.

    Linked to Django's session row: when the session expires, is cleared or is
    logged out, this entry disappears with it. Only a shortened browser
    description is kept, no IP address.
    """

    session = models.OneToOneField("sessions.Session", on_delete=models.CASCADE, related_name="device")
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name="device_sessions")
    user_agent = models.CharField(max_length=200, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    last_seen_at = models.DateTimeField()
    # Display only; the session itself holds the binding assurance state.
    assurance_level = models.CharField(max_length=4, default="aal1")
    # Provider session id (`sid`), so a back-channel logout can find this session.
    oidc_sid = models.CharField(max_length=255, blank=True, default="", db_index=True)
    # The provider ended its session while the person was confirming there; without
    # a successful confirmation this session ends at that time as well.
    ends_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "Angemeldetes Gerät"
        verbose_name_plural = "Angemeldete Geräte"
        ordering = ["-last_seen_at"]


class ListPreference(models.Model):
    """Saved filters, sorting and page size of a list view per user and department (UX-02.3).

    Only layout and filter choices are stored, never search texts or other personal content.
    """

    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name="list_preferences")
    view = models.CharField(max_length=40)
    department = models.ForeignKey(
        "departments.Department", on_delete=models.CASCADE, null=True, blank=True, related_name="+"
    )
    data = models.JSONField(default=dict, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Listeneinstellung"
        verbose_name_plural = "Listeneinstellungen"
        constraints = [
            models.UniqueConstraint(fields=["user", "view", "department"], name="unique_list_preference"),
            models.UniqueConstraint(
                fields=["user", "view"],
                condition=models.Q(department__isnull=True),
                name="unique_list_preference_without_department",
            ),
        ]


class SavedListView(models.Model):
    """A named table view: columns, filters and sort order (issue #70).

    It belongs to one account or, with ``user`` NULL, to everybody who works with the list in this
    department. A shared view therefore outlives the account that shared it. Like
    ``ListPreference`` it never holds search texts or other personal content.
    """

    user = models.ForeignKey(
        CustomUser, on_delete=models.CASCADE, null=True, blank=True, related_name="saved_list_views"
    )
    view = models.CharField(max_length=40)
    department = models.ForeignKey(
        "departments.Department", on_delete=models.CASCADE, null=True, blank=True, related_name="+"
    )
    name = models.CharField(max_length=60)
    data = models.JSONField(default=dict, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Gespeicherte Ansicht"
        verbose_name_plural = "Gespeicherte Ansichten"
        ordering = ["name", "pk"]
        constraints = [
            models.UniqueConstraint(fields=["user", "view", "department", "name"], name="unique_saved_list_view"),
            models.UniqueConstraint(
                fields=["user", "view", "name"],
                condition=models.Q(department__isnull=True),
                name="unique_saved_list_view_without_department",
            ),
            models.UniqueConstraint(
                fields=["view", "department", "name"],
                condition=models.Q(user__isnull=True),
                name="unique_shared_list_view",
            ),
            models.UniqueConstraint(
                fields=["view", "name"],
                condition=models.Q(user__isnull=True, department__isnull=True),
                name="unique_shared_list_view_without_department",
            ),
        ]
