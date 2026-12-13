"""MPF-Zugriffsrechte → JF-Manager-Rechte (Phase G).

MPF speichert je Benutzer, Abteilung, Modul und Bereich ein Recht (``BEN_RECHT``): 0 = kein, 1 = lesen,
2 = voll. Module sind Programmbereiche (``PER`` Personal, ``KLD`` Kleidung, ``GAS`` Atemschutz, ``UPE`` Übungen …),
Bereiche die Reiter bzw. Aktionen (``BASIS``, ``NEU``, ``LOESCHEN``, ``PRUEF`` …).

``translate()`` liefert je Ziel-Abteilungsart (PER/JUG/KIN, d. h. Einsatz-, Jugend- und Kinderabteilung) die
JF-Manager-Rechte, die Gerätegruppen mit Stufe und alles, was (noch) keine Entsprechung hat. Rechte mit
Gesundheits-, Bank- oder Rollenbezug sind als ``sensitive`` markiert: Sie werden bei der Freigabe nur übernommen,
wenn die freigebende Person sie ausdrücklich bestätigt.
"""

from dataclasses import dataclass, field

READ, FULL = 1, 2

# Modul → Abteilungsart der Ziel-Abteilung im JF Manager
PERSON_MODULES = {"PER": "PER", "JUG": "JUG", "KIN": "KIN"}
EXERCISE_MODULES = {"UPE": "PER", "UJU": "JUG", "UKI": "KIN"}
EQUIPMENT_MODULES = ("KLD", "GAS", "GSO", "GSL", "GEL", "GFU", "GMP", "FZG")
# Module, die erst mit späteren Phasen eine Entsprechung bekommen
LATER = {
    "EIN": "Einsätze (Phase K)",
    "EIW": "Einweisungen (Phase K)",
    "TER": "Termine (Phase I)",
    "BES": "Bestellungen",
    "INV": "Inventar (allgemein)",
    "ASU": "Atemschutz-Überwachung",
    "AKL": "Ausbildung/Kalender",
    "ASO": "sonstige Ausrüstung",
    "ASL": "Schläuche (Lager)",
    "AAS": "Atemschutz-Lager",
    "MIG": "Mitgliederverwaltung (Beiträge)",
    "NAC": "Nachrichten",
    "PSO": "Sonstige Personen",
    "PEI": "Personal-Einteilung",
    "ZAP": "Zahlungen",
    "WAS": "Wasserentnahme",
    "GHR": "Hydranten-Geräte",
    "EVT": "Ereignisse",
    # Programmfunktionen des MPF-Clients ohne Datenbezug: entfallen im JF Manager
    "DTP": "Desktop (Programmfunktion, entfällt)",
    "IDT": "Infoterminal (Programmfunktion, entfällt)",
    "PMT": "Programm-Mitteilungen (entfällt)",
    "TRA": "Datentransfer (Programmfunktion, entfällt)",
    "WORD": "Word-Vorlagen (entfällt)",
    "SMS": "SMS-Versand (entfällt)",
    "FMS32": "FMS-Anbindung (entfällt)",
}

PERSON_AREAS = {
    # Bereich: (Rechte bei lesen, zusätzliche Rechte bei voll, sensibel)
    "UEBERSICHT": (("members.view_member", "members.view_group"), (), False),
    "BASIS": (
        ("members.view_member", "members.view_group", "members.view_member_contact"),
        ("members.change_member", "members.change_group"),
        False,
    ),
    "NEU": ((), ("members.add_member",), False),
    "LOESCHEN": ((), ("members.delete_member",), False),
    "LEHRG": (
        ("qualifications.view_qualification", "qualifications.view_qualificationtype"),
        (
            "qualifications.add_qualification",
            "qualifications.change_qualification",
            "qualifications.delete_qualification",
        ),
        False,
    ),
    "WETTK": (
        ("qualifications.view_qualification", "qualifications.view_qualificationtype"),
        (
            "qualifications.add_qualification",
            "qualifications.change_qualification",
            "qualifications.delete_qualification",
        ),
        False,
    ),
    # Prüfungen sind in MPF u. a. G26/Belastungsübung → Gesundheitsdaten
    "PRUEF": (
        ("qualifications.view_qualification", "qualifications.view_qualificationtype", "members.view_member_health"),
        (
            "qualifications.add_qualification",
            "qualifications.change_qualification",
            "qualifications.delete_qualification",
        ),
        True,
    ),
    "DOKU": (
        ("members.view_attachment",),
        ("members.add_attachment", "members.change_attachment", "members.delete_attachment"),
        False,
    ),
    "HIST": (
        ("members.view_event", "members.view_eventtype"),
        ("members.add_event", "members.change_event", "members.delete_event"),
        False,
    ),
    "AUSR": (("equipment.view_asset",), (), False),
    "BANK": (("members.view_member_sensitive",), (), True),
}
EXERCISE_AREAS = {
    "UEBERSICHT": (("servicebook.view_service",), (), False),
    "BASIS": (("servicebook.view_service",), ("servicebook.change_service",), False),
    "NEU": ((), ("servicebook.add_service",), False),
    "LOESCHEN": ((), ("servicebook.delete_service",), False),
    "PERS": (
        ("servicebook.view_attendance", "servicebook.view_staffattendance"),
        (
            "servicebook.add_attendance",
            "servicebook.change_attendance",
            "servicebook.delete_attendance",
            "servicebook.add_staffattendance",
            "servicebook.change_staffattendance",
            "servicebook.delete_staffattendance",
        ),
        False,
    ),
    "DOKU": (("members.view_attachment",), ("members.add_attachment",), False),
}
# Gerätebereiche → (Stufe bei lesen, Stufe bei voll); 1 ansehen, 2 prüfen, 3 verwalten
EQUIPMENT_AREAS = {
    "UEBERSICHT": (1, 1),
    "BASIS": (1, 3),
    "AUSR": (1, 3),
    "HIST": (1, 1),
    "DOKU": (1, 1),
    "ZUSATZ": (1, 1),
    "PRUEF": (1, 2),
    "REPA": (1, 2),
    "REIN": (1, 2),
    "MANGEL": (1, 2),
    "NEU": (1, 3),
    "LOESCHEN": (1, 3),
    "BESTAND": (1, 1),
    "BETRIEB": (1, 1),
}
EQUIPMENT_PERMISSIONS = {
    1: ("equipment.view_asset", "equipment.view_assetinspection", "equipment.view_equipmentgroup"),
    2: ("equipment.add_assetinspection", "equipment.change_assetinspection"),
    3: ("equipment.change_asset", "equipment.add_asset"),
}
# Ohne Entsprechung, aber bekannt (werden nicht als „unbekannt“ gemeldet)
IGNORED_AREAS = {"GIS", "SAMMEL", "ZUSATZ", "VERF", "PKTKONTO", "TERMIN", "UEBER", "ANSPR", "DATEN", "SEND"}
CATALOG_PERMISSIONS = {
    "PER": (
        "qualifications.add_qualificationtype",
        "qualifications.change_qualificationtype",
        "members.add_eventtype",
        "members.change_eventtype",
    ),
    "JUG": ("qualifications.add_qualificationtype", "qualifications.change_qualificationtype"),
    "KIN": ("qualifications.add_qualificationtype", "qualifications.change_qualificationtype"),
    **{module: ("equipment.add_inspectiontype", "equipment.change_inspectiontype") for module in EQUIPMENT_MODULES},
}
ADMIN_LEVEL = FULL
CONTACT_MODULES = ("ADR", "LIF")
CONTACT_PERMISSIONS = {
    READ: ("contacts.view_contact",),
    FULL: ("contacts.add_contact", "contacts.change_contact", "contacts.delete_contact", "contacts.change_place"),
}


@dataclass
class Translation:
    """Ergebnis je Abteilungsart (``PER``/``JUG``/``KIN``)."""

    permissions: dict[str, set[str]] = field(default_factory=dict)
    sensitive: dict[str, set[str]] = field(default_factory=dict)
    equipment: dict[str, dict[str, int]] = field(default_factory=dict)
    can_assign_roles: bool = False
    unmapped: set[str] = field(default_factory=set)
    later: set[str] = field(default_factory=set)

    def add(self, kind, perms, sensitive=False):
        target = self.sensitive if sensitive else self.permissions
        target.setdefault(kind, set()).update(perms)

    def equip(self, kind, group, level):
        groups = self.equipment.setdefault(kind, {})
        groups[group] = max(level, groups.get(group, 0))

    def kinds(self):
        return sorted(set(self.permissions) | set(self.sensitive) | set(self.equipment))


def _areas_from_rights(rights):
    """``[(modul, bereich, recht)]`` → ``{modul: {bereich: recht}}`` (höchstes Recht gewinnt)."""
    result = {}
    for module, area, level in rights:
        module = (module or "").strip().upper()
        area = (area or "").strip().upper()
        if not module:
            continue
        current = result.setdefault(module, {})
        current[area] = max(int(level or 0), current.get(area, 0))
    return result


def translate(rights, *, is_admin=False, modules_with_access=None):
    """MPF-Rechte eines Benutzers in einer Abteilung übersetzen.

    ``rights``: ``[(modul, bereich, recht)]`` aus ``BEN_RECHT``.
    ``is_admin``: ``BEN_ADMIN`` - in MPF alle Rechte; hier als volle Rechte der freigeschalteten Module
    vorgeschlagen (``modules_with_access`` aus ``BEN_ABT``), nie als Superuser.
    """
    by_module = _areas_from_rights(rights)
    if is_admin:
        for module in modules_with_access or ():
            areas = by_module.setdefault(module.upper(), {})
            for area in (
                PERSON_AREAS
                if module in PERSON_MODULES
                else EXERCISE_AREAS
                if module in EXERCISE_MODULES
                else EQUIPMENT_AREAS
                if module in EQUIPMENT_MODULES
                else {}
            ):
                areas[area] = ADMIN_LEVEL
    result = Translation()
    for module, areas in by_module.items():
        base, _, suffix = module.partition("/")
        if suffix in {"LISTEN", "STAT"}:
            if any(level >= READ for level in areas.values()) and base in PERSON_MODULES:
                result.add(PERSON_MODULES[base], ("members.export_member",))
            continue
        if base == "PAR" and suffix == "PROGRAMM":
            for catalog_module, level in areas.items():
                if level >= FULL and catalog_module in CATALOG_PERMISSIONS:
                    kind = PERSON_MODULES.get(catalog_module, "PER")
                    result.add(kind, CATALOG_PERMISSIONS[catalog_module])
            continue
        if base == "BEN":
            if areas.get("ZUGRIFF", 0) >= FULL:
                result.can_assign_roles = True
            continue
        if base in PERSON_MODULES:
            _apply(result, PERSON_MODULES[base], PERSON_AREAS, areas, module)
        elif base in EXERCISE_MODULES:
            _apply(result, EXERCISE_MODULES[base], EXERCISE_AREAS, areas, module)
        elif base in CONTACT_MODULES:  # Adressen, Lieferanten → Adressbuch (organisationsweit)
            if any(level >= READ for level in areas.values()):
                result.add("PER", CONTACT_PERMISSIONS[READ])
            if any(level >= FULL for level in areas.values()):
                result.add("PER", CONTACT_PERMISSIONS[FULL])
        elif base in EQUIPMENT_MODULES:
            for area, level in areas.items():
                if level < READ:
                    continue
                if area in EQUIPMENT_AREAS:
                    read_level, full_level = EQUIPMENT_AREAS[area]
                    result.equip("PER", base, full_level if level >= FULL else read_level)
                elif area not in IGNORED_AREAS:
                    result.unmapped.add(f"{module}/{area}")
        elif base in LATER:
            if any(level >= READ for level in areas.values()):
                result.later.add(f"{base}: {LATER[base]}")
        elif any(level >= READ for level in areas.values()):
            result.unmapped.add(module)
    for kind, groups in result.equipment.items():
        for level in set(groups.values()):
            for step in range(1, level + 1):
                result.add(kind, EQUIPMENT_PERMISSIONS[step])
    return result


def _apply(result, kind, table, areas, module):
    for area, level in areas.items():
        if level < READ:
            continue
        if area not in table:
            if area not in IGNORED_AREAS:
                result.unmapped.add(f"{module}/{area}")
            continue
        read, full, sensitive = table[area]
        result.add(kind, read, sensitive=sensitive)
        if level >= FULL:
            result.add(kind, full, sensitive=sensitive)


def all_permission_names():
    names = set()
    for table in (PERSON_AREAS, EXERCISE_AREAS):
        for read, full, _ in table.values():
            names.update(read)
            names.update(full)
    for perms in (*EQUIPMENT_PERMISSIONS.values(), *CATALOG_PERMISSIONS.values()):
        names.update(perms)
    names.add("members.export_member")
    return names
