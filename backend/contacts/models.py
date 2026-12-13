"""Adressbuch der Wehr: Behörden, Firmen, Hersteller, Prüfstellen, Lieferanten und ihre Ansprechpersonen.

Entspricht den MPF-Tabellen ``ADR_STAMM`` (Adressen) und ``LIF_STAMM`` (Lieferanten) und wird mit ihnen abgeglichen.
Orte (``PAR_ORT``) dienen als Vorschlagsliste Postleitzahl → Ort.
"""

from django.db import models


class Contact(models.Model):
    """Eine Adresse (Firma, Behörde oder Person). ``is_supplier`` = Lieferant mit Konditionen und Bankdaten."""

    is_supplier = models.BooleanField(default=False, verbose_name="Lieferant")
    company = models.CharField(max_length=60, blank=True, default="", verbose_name="Firma / Behörde")
    short_name = models.CharField(max_length=30, blank=True, default="", verbose_name="Kurzbezeichnung")
    number = models.CharField(max_length=15, blank=True, default="", verbose_name="Nummer")
    extra1 = models.CharField(max_length=60, blank=True, default="", verbose_name="Zusatz 1")
    extra2 = models.CharField(max_length=60, blank=True, default="", verbose_name="Zusatz 2")
    salutation = models.CharField(max_length=15, blank=True, default="", verbose_name="Anrede")
    first_name = models.CharField(max_length=60, blank=True, default="", verbose_name="Vorname")
    last_name = models.CharField(max_length=60, blank=True, default="", verbose_name="Nachname")
    function = models.CharField(max_length=30, blank=True, default="", verbose_name="Funktion")
    street = models.CharField(max_length=60, blank=True, default="", verbose_name="Straße")
    postal_code = models.CharField(max_length=5, blank=True, default="", verbose_name="PLZ")
    city = models.CharField(max_length=60, blank=True, default="", verbose_name="Ort")
    district = models.CharField(max_length=60, blank=True, default="", verbose_name="Ortsteil")
    country = models.CharField(max_length=60, blank=True, default="", verbose_name="Land")
    phone_work = models.CharField(max_length=20, blank=True, default="", verbose_name="Telefon geschäftlich")
    phone_private = models.CharField(max_length=20, blank=True, default="", verbose_name="Telefon privat")
    mobile_work = models.CharField(max_length=20, blank=True, default="", verbose_name="Mobil geschäftlich")
    mobile_private = models.CharField(max_length=20, blank=True, default="", verbose_name="Mobil privat")
    fax_work = models.CharField(max_length=20, blank=True, default="", verbose_name="Fax geschäftlich")
    fax_private = models.CharField(max_length=20, blank=True, default="", verbose_name="Fax privat")
    email_work = models.CharField(max_length=50, blank=True, default="", verbose_name="E-Mail geschäftlich")
    email_private = models.CharField(max_length=50, blank=True, default="", verbose_name="E-Mail privat")
    website = models.CharField(max_length=100, blank=True, default="", verbose_name="Internet")
    reference = models.CharField(max_length=30, blank=True, default="", verbose_name="Unser Zeichen")
    categories = models.JSONField(default=list, blank=True, verbose_name="Adressarten")
    usage = models.JSONField(
        default=list,
        blank=True,
        verbose_name="Verwendung in MPF",
        help_text="Nur zur Anzeige (z. B. Hersteller (Geräte)).",
    )
    notes = models.TextField(blank=True, default="", verbose_name="Bemerkung")
    # nur Lieferanten
    customer_number = models.CharField(max_length=30, blank=True, default="", verbose_name="Kundennummer")
    creditor_number = models.CharField(max_length=30, blank=True, default="", verbose_name="Kreditorennummer")
    vat_id = models.CharField(max_length=20, blank=True, default="", verbose_name="USt-IdNr.")
    payment_terms = models.CharField(max_length=30, blank=True, default="", verbose_name="Zahlungsbedingungen")
    delivery_terms = models.CharField(max_length=30, blank=True, default="", verbose_name="Lieferbedingungen")
    discount = models.PositiveSmallIntegerField(null=True, blank=True, verbose_name="Rabatt (%)")
    online_shop = models.CharField(max_length=100, blank=True, default="", verbose_name="Onlineshop")
    account_holder = models.CharField(max_length=50, blank=True, default="", verbose_name="Kontoinhaber")
    iban = models.CharField(max_length=30, blank=True, default="", verbose_name="IBAN")
    bic = models.CharField(max_length=11, blank=True, default="", verbose_name="BIC")
    bank = models.CharField(max_length=27, blank=True, default="", verbose_name="Bank")
    department = models.ForeignKey(
        "departments.Department",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="Abteilung (MPF)",
    )
    archived_at = models.DateField(null=True, blank=True, verbose_name="Archiviert am")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Adresse"
        verbose_name_plural = "Adressbuch"
        ordering = ["company", "last_name", "first_name", "pk"]

    def __str__(self):
        return self.display_name

    @property
    def person_name(self):
        return " ".join(p for p in (self.first_name, self.last_name) if p)

    @property
    def display_name(self):
        return self.company or self.person_name or self.short_name or f"Adresse {self.pk}"


class ContactPerson(models.Model):
    """Ansprechperson einer Adresse (MPF ``ADR_ANSPR``/``LIF_ANSPR``)."""

    contact = models.ForeignKey(Contact, on_delete=models.CASCADE, related_name="people", verbose_name="Adresse")
    salutation = models.CharField(max_length=15, blank=True, default="", verbose_name="Anrede")
    first_name = models.CharField(max_length=60, blank=True, default="", verbose_name="Vorname")
    last_name = models.CharField(max_length=60, blank=True, default="", verbose_name="Nachname")
    function = models.CharField(max_length=30, blank=True, default="", verbose_name="Funktion")
    phone = models.CharField(max_length=20, blank=True, default="", verbose_name="Telefon")
    mobile = models.CharField(max_length=20, blank=True, default="", verbose_name="Mobil")
    email = models.CharField(max_length=50, blank=True, default="", verbose_name="E-Mail")
    notes = models.TextField(blank=True, default="", verbose_name="Bemerkung")
    sort_order = models.PositiveSmallIntegerField(default=0, verbose_name="Reihenfolge")

    class Meta:
        verbose_name = "Ansprechperson"
        verbose_name_plural = "Ansprechpersonen"
        ordering = ["sort_order", "last_name", "first_name", "pk"]

    def __str__(self):
        return " ".join(p for p in (self.first_name, self.last_name) if p) or self.function or "Ansprechperson"


class Place(models.Model):
    """Ort mit Postleitzahl und Vorwahl (MPF ``PAR_ORT``): Vorschlag beim Erfassen von Adressen."""

    postal_code = models.CharField(max_length=5, blank=True, default="", verbose_name="PLZ")
    city = models.CharField(max_length=60, verbose_name="Ort")
    district = models.CharField(max_length=60, blank=True, default="", verbose_name="Ortsteil")
    dialing_code = models.CharField(max_length=10, blank=True, default="", verbose_name="Vorwahl")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Ort"
        verbose_name_plural = "Orte"
        ordering = ["postal_code", "city", "district"]

    def __str__(self):
        return " ".join(p for p in (self.postal_code, self.city, self.district and f"({self.district})") if p)
