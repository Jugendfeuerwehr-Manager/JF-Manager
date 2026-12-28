"""The placeholders a document template may use, and what they need.

``source`` is the member field behind a placeholder. ``members.field_access`` decides by that
name whether the caller may see it. Health notes are deliberately not available here.
"""

from dataclasses import dataclass

from members.services.extra_fields import definitions_for

EXTRA = "zusatz"
# Not in FIELDS: it stands for a picture, see ``photos``.
PHOTO = "foto"


@dataclass(frozen=True)
class Placeholder:
    key: str
    label: str
    source: str = ""


@dataclass(frozen=True)
class PlaceholderList:
    """A repeatable list, e.g. for table rows. ``permission`` is needed on top of the member rights."""

    key: str
    label: str
    item: str
    permission: str
    fields: tuple[Placeholder, ...]


FIELDS = (
    Placeholder("vorname", "Vorname"),
    Placeholder("nachname", "Nachname"),
    Placeholder("name", "Vor- und Nachname"),
    Placeholder("geschlecht", "Geschlecht (Männlich, Weiblich, Divers)"),
    Placeholder("geburtsdatum", "Geburtsdatum", "birthday"),
    Placeholder("alter", "Alter in Jahren"),
    Placeholder("strasse", "Straße", "street"),
    Placeholder("plz", "PLZ", "zip_code"),
    Placeholder("ort", "Ort", "city"),
    Placeholder("email", "E-Mail", "email"),
    Placeholder("telefon", "Telefon", "phone"),
    Placeholder("mobil", "Mobil", "mobile"),
    Placeholder("eingetreten", "Eingetreten am"),
    Placeholder("ausgetreten", "Ausgetreten am"),
    Placeholder("status", "Status"),
    Placeholder("gruppen", "Gruppen, durch Komma getrennt"),
    Placeholder("abteilungen", "Abteilungen, durch Komma getrennt"),
    Placeholder("ausweisnummer", "Ausweisnummer", "identityCardNumber"),
    Placeholder("schwimmer", "Kann schwimmen (Ja, Nein)", "canSwimm"),
    Placeholder("bemerkungen", "Bemerkungen", "notes"),
    Placeholder("datum", "Heutiges Datum"),
)

LISTS = (
    PlaceholderList(
        "eltern",
        "Eltern",
        "e",
        "members.view_parent",
        (
            Placeholder("vorname", "Vorname"),
            Placeholder("nachname", "Nachname"),
            Placeholder("name", "Vor- und Nachname"),
            Placeholder("strasse", "Straße"),
            Placeholder("plz", "PLZ"),
            Placeholder("ort", "Ort"),
            Placeholder("email", "E-Mail"),
            Placeholder("telefon", "Telefon"),
            Placeholder("mobil", "Mobil"),
        ),
    ),
    PlaceholderList(
        "material",
        "Ausgeliehenes Material",
        "m",
        "inventory.view_stock",
        (
            Placeholder("artikel", "Artikel mit Größe bzw. Variante"),
            Placeholder("menge", "Menge"),
            Placeholder("einheit", "Einheit"),
            Placeholder("kategorie", "Kategorie"),
            Placeholder("inventarnummer", "Inventarnummer"),
        ),
    ),
    PlaceholderList(
        "qualifikationen",
        "Qualifikationen",
        "q",
        "qualifications.view_qualification",
        (
            Placeholder("name", "Bezeichnung"),
            Placeholder("erworben", "Erworben am"),
            Placeholder("gueltig_bis", "Gültig bis"),
            Placeholder("ausgestellt_von", "Ausgestellt von"),
        ),
    ),
    PlaceholderList(
        "sonderaufgaben",
        "Sonderaufgaben",
        "s",
        "qualifications.view_specialtask",
        (
            Placeholder("name", "Bezeichnung"),
            Placeholder("von", "Beginn"),
            Placeholder("bis", "Ende"),
        ),
    ),
)

# Confirmation that somebody took part in an operation (operations.confirmations). Deliberately without address, birthday
# or anything about breathing apparatus: the paper goes to the employer.
OPERATION_FIELDS = (
    Placeholder("name", "Vor- und Nachname"),
    Placeholder("vorname", "Vorname"),
    Placeholder("nachname", "Nachname"),
    Placeholder("teilnahme_von", "Beginn der Teilnahme, Datum und Uhrzeit"),
    Placeholder("teilnahme_bis", "Ende der Teilnahme, Datum und Uhrzeit"),
    Placeholder("nicht_arbeitsfaehig_bis", "Ende plus Aufschlag, Datum und Uhrzeit"),
    Placeholder("aufschlag", "Aufschlag in Minuten"),
    Placeholder("dauer", "Dauer der Teilnahme in Stunden und Minuten"),
    Placeholder("einsatz_datum", "Datum des Einsatzes"),
    Placeholder("einsatz_nummer", "Einsatznummer"),
    Placeholder("stichwort", "Alarmstichwort"),
    Placeholder("einsatzort", "Ort des Einsatzes"),
    Placeholder("abteilung", "Abteilung, die den Einsatz führt"),
    Placeholder("datum", "Heutiges Datum"),
)

FIELDS_BY_KEY = {field.key: field for field in FIELDS}
LISTS_BY_KEY = {entry.key: entry for entry in LISTS}
OPERATION_FIELDS_BY_KEY = {field.key: field for field in OPERATION_FIELDS}


def extra_definitions(department_id):
    """Additional member fields a template may use; organisation templates may use those of every department."""
    if department_id is None:
        from members.models import MemberFieldDefinition

        return MemberFieldDefinition.objects.filter(active=True)
    return definitions_for([department_id])


def catalog(extra_fields, *, operations=False):
    return {
        "operation_fields": [{"key": field.key, "label": field.label} for field in OPERATION_FIELDS if operations],
        "fields": [{"key": field.key, "label": field.label} for field in FIELDS],
        "extra_fields": [
            {"key": f"{EXTRA}.{definition.key}", "label": definition.label} for definition in extra_fields
        ],
        "lists": [
            {
                "key": entry.key,
                "label": entry.label,
                "item": entry.item,
                "fields": [{"key": field.key, "label": field.label} for field in entry.fields],
            }
            for entry in LISTS
        ],
    }
