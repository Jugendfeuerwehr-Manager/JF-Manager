"""Mitgelieferte Berichtsvorlagen und Textbausteine.

„Allgemein“ gilt auch dann, wenn eine Wehr noch keine eigenen Vorlagen hat. Die übrigen legt „Standardvorlagen anlegen“
als eigene, frei änderbare Vorlagen an.
"""


def _question(key, label, options, **extra):
    return {"id": key, "key": key, "type": "choice", "label": label, "options": options, **extra}


def _number(key, label, **extra):
    return {"id": key, "key": key, "type": "number", "label": label, **extra}


RESCUED = "Von uns gerettet"

FIRE = [
    _question("brandobjekt", "Was hat gebrannt?", ["Zimmer", "Küche", "Keller", "Dachstuhl", "Fahrzeug", "Vegetation"]),
    _question(
        "lage",
        "Lage beim Eintreffen",
        ["Rauch aus Fenster", "Flammen sichtbar", "Rauch im Treppenraum", "Feuer aus"],
        required=True,
        target="situation",
    ),
    _question("personen", "Personen in Gefahr?", ["Nein", "Selbst im Freien", RESCUED], required=True),
    _number(
        "gerettet",
        "Wie viele Personen wurden gerettet?",
        required=True,
        target="rescued_people",
        visible_if={"field": "personen", "equals": RESCUED},
    ),
    _question(
        "ursache",
        "Ursache",
        ["Unbekannt", "Technischer Defekt", "Angebranntes Essen", "Ermittelt die Polizei"],
        target="cause",
    ),
]
TECHNICAL = [
    _question(
        "anlass",
        "Anlass",
        ["Verkehrsunfall", "Türöffnung", "Person in Aufzug", "Ölspur", "Tragehilfe"],
        required=True,
        target="situation",
    ),
    _question("eingeklemmt", "War jemand eingeklemmt?", ["Nein", "Eingeschlossen", "Eingeklemmt"], required=True),
    _number(
        "gerettet",
        "Wie viele Personen wurden befreit?",
        target="rescued_people",
        visible_if={"field": "eingeklemmt", "equals": "Eingeklemmt"},
    ),
    {
        "id": "stoffe",
        "key": "stoffe",
        "type": "multi",
        "label": "Ausgelaufene Stoffe",
        "options": ["Kraftstoff", "Öl", "Kühlmittel"],
    },
    _question("stelle", "Zuständige Stelle verständigt?", ["Nicht nötig", "Straßenmeisterei", "Untere Wasserbehörde"]),
]
FALSE_ALARM = [
    _question(
        "ausloeser",
        "Auslöser",
        ["Brandmeldeanlage", "Rauchwarnmelder", "In gutem Glauben", "Böswillig"],
        required=True,
        target="situation",
    ),
    _question(
        "grund",
        "Grund der Auslösung",
        ["Kochdunst", "Bauarbeiten", "Technischer Defekt", "Nicht feststellbar"],
        target="cause",
    ),
    _question("rueckstellung", "Anlage zurückgestellt?", ["Ja", "Nein", "Durch Betreiber"]),
]
STORM = [
    _question(
        "ereignis",
        "Ereignis",
        ["Baum auf Straße", "Keller unter Wasser", "Loses Dachteil", "Überflutete Straße"],
        required=True,
        target="situation",
    ),
    _question(
        "wasserstand",
        "Wasserstand",
        ["Unter 10 cm", "10 bis 50 cm", "Über 50 cm"],
        visible_if={"field": "ereignis", "equals": "Keller unter Wasser"},
    ),
    _question("strom", "Strom abgeschaltet?", ["Nicht nötig", "Ja", "Durch Netzbetreiber"]),
]
FIRE_WATCH = [
    _question("veranstaltung", "Veranstaltung", ["Theater", "Konzert", "Zirkus", "Markt oder Fest"], required=True),
    _question("rundgang", "Rundgang vor Beginn", ["Ohne Mängel", "Mängel behoben", "Mängel an Betreiber gemeldet"]),
    {
        "id": "vorkommnis",
        "key": "vorkommnis",
        "type": "yesno",
        "label": "Gab es ein Vorkommnis?",
        "required": True,
    },
    {
        "id": "vorkommnis_text",
        "key": "vorkommnis_text",
        "type": "text",
        "label": "Was ist passiert?",
        "required": True,
        "visible_if": {"field": "vorkommnis", "equals": "Ja"},
    },
]
GENERAL = [
    {"id": "lage", "key": "lage", "type": "text", "label": "Lage beim Eintreffen"},
    {"id": "massnahmen", "key": "massnahmen", "type": "text", "label": "Was wurde getan?"},
]
VEHICLE = [
    {
        "id": "aufgabe",
        "key": "aufgabe",
        "type": "multi",
        "label": "Aufgabe",
        "options": ["Menschenrettung", "Brandbekämpfung", "Wasserversorgung", "Absicherung", "Bereitstellung"],
        "required": True,
    },
    {
        "id": "loeschmittel",
        "key": "loeschmittel",
        "type": "multi",
        "label": "Löschmittel",
        "options": ["Wasser", "Schaum", "CO₂", "Pulver"],
    },
    _number("wasser", "Wasser", unit="l", step=100, visible_if={"field": "loeschmittel", "equals": "Wasser"}),
    _number("schlaeuche_b", "Schläuche B", unit="Stück"),
]

GENERAL_NAME = "Allgemein"
BUILTIN = {"total": {"elements": GENERAL}, "vehicle": {"elements": VEHICLE}}

# (Bericht, Einsatzart, Stichwörter, Fragen, Allgemein)
TEMPLATES = [
    ("total", "Brand", ["B 1", "B 2", "B 3", "B 4", "B Wald"], FIRE, False),
    ("total", "Technische Hilfe", ["TH 1", "TH 2", "TH 3"], TECHNICAL, False),
    ("total", "Fehlalarm", ["BMA"], FALSE_ALARM, False),
    ("total", "Unwetter", ["Unwetter"], STORM, False),
    ("total", "Brandsicherheitswache", ["BSW"], FIRE_WATCH, False),
    ("total", GENERAL_NAME, [], GENERAL, True),
    ("vehicle", GENERAL_NAME, [], VEHICLE, True),
]

INTRO = "Um {alarm} Uhr wurde die Feuerwehr zu „{stichwort}“ alarmiert, Einsatzort {ort}. Im Einsatz: {fahrzeuge}."
# (Titel, Text, Einsatzarten, im Vorschlag)
TEXT_BLOCKS = [
    ("Alarmierung", INTRO, [], True),
    ("Lage", "Beim Eintreffen der ersten Kräfte: {lage}. Betroffen: {brandobjekt}.", ["Brand"], True),
    ("Innenangriff", "Kräfte unter Atemschutz im Einsatz: {atemschutz}.", ["Brand"], False),
    ("Nachkontrolle", "Die Einsatzstelle wurde mit der Wärmebildkamera kontrolliert.", ["Brand"], False),
    ("Lage", "Anlass: {anlass}. Personen eingeklemmt: {eingeklemmt}.", ["Technische Hilfe"], True),
    ("Bindemittel", "Ausgelaufene Stoffe ({stoffe}) wurden aufgenommen.", ["Technische Hilfe"], False),
    ("Erkundung", "Der Bereich wurde kontrolliert, es wurde kein Feuer festgestellt.", ["Fehlalarm"], True),
    ("Grund", "Auslöser: {ausloeser}. Grund: {grund}. Anlage zurückgestellt: {rueckstellung}.", ["Fehlalarm"], True),
    ("Lage", "Ereignis: {ereignis}.", ["Unwetter"], True),
    ("Pumparbeiten", "Das Wasser wurde abgepumpt.", ["Unwetter"], False),
    ("Übergabe Polizei", "Die Einsatzstelle wurde an die Polizei übergeben.", [], False),
    ("Übergabe Eigentum", "Die Einsatzstelle wurde an die berechtigte Person übergeben.", [], False),
]
