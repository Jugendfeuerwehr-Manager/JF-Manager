"""Sitzpläne: Vorlagen je Fahrzeugtyp, Prüfung und welcher Plan für ein Fahrzeug gilt.

Ein Platz ist ``{"key", "label", "row", "respiratory"}``. ``driver`` und ``leader`` gibt es in jedem Plan: An ihnen hängen
Führerscheinhinweis, Fahrtenbuch und die Erinnerung an fehlende Berichte. Alle anderen Plätze sind frei wählbar.
"""

import re

from rest_framework.exceptions import ValidationError

DRIVER, LEADER = "driver", "leader"
MAX_SEATS, MAX_ROWS, MAX_LABEL = 20, 6, 30
_KEY = re.compile(r"[a-z][a-z0-9_]{0,19}")


def _seat(key, label, row, respiratory=False):
    return {"key": key, "label": label, "row": row, "respiratory": respiratory}


_FRONT = [_seat(DRIVER, "Maschinist", 1), _seat(LEADER, "Einheitsführung", 1)]
_ATTACK = [_seat("attack_1", "Angriff, Führung", 2, True), _seat("attack_2", "Angriff, Mitglied", 2, True)]
TRUPP = [*_FRONT, _seat("attack_1", "Angriff, Führung", 1, True)]
STAFFEL = [
    *_FRONT,
    *_ATTACK,
    _seat("water_1", "Wasser, Führung", 2, True),
    _seat("water_2", "Wasser, Mitglied", 2, True),
]
GRUPPE = [
    *_FRONT,
    _ATTACK[0],
    _seat("messenger", "Melder", 2),
    _ATTACK[1],
    _seat("water_1", "Wasser, Führung", 3, True),
    _seat("water_2", "Wasser, Mitglied", 3, True),
    _seat("hose_1", "Schlauch, Führung", 3),
    _seat("hose_2", "Schlauch, Mitglied", 3),
]
MTW = [*_FRONT, *[_seat(f"place_{n}", f"Platz {n}", 2 if n < 6 else 3) for n in range(3, 9)]]

PRESETS = [
    {"key": "gruppe", "name": "Löschgruppenfahrzeug (Gruppe, 1/8)", "seats": GRUPPE},
    {"key": "staffel", "name": "Staffellöschfahrzeug (Staffel, 1/5)", "seats": STAFFEL},
    {"key": "trupp", "name": "Truppfahrzeug, z. B. Drehleiter (Trupp, 1/2)", "seats": TRUPP},
    {"key": "mtw", "name": "Mannschaftstransportwagen (1/7)", "seats": MTW},
]
STANDARD_LABELS = {seat["key"]: seat["label"] for preset in PRESETS for seat in preset["seats"]}


def seats_for(vehicle):
    """Plätze des zugeordneten Sitzplans, sonst nach der Besatzung am Fahrzeug (Stammdaten); ohne Angabe eine Gruppe."""
    assignment = getattr(vehicle, "seat_plan_assignment", None)
    if assignment is not None:
        return assignment.plan.seats
    try:
        crew = int((vehicle.details or {}).get("crew") or 9)
    except (TypeError, ValueError):
        crew = 9
    if crew <= len(TRUPP):
        return TRUPP
    return STAFFEL if crew <= len(STAFFEL) else GRUPPE


def _check_seat(seat):
    if not isinstance(seat, dict):
        raise ValidationError("Ein Platz ist ungültig.")
    label = str(seat.get("label") or "").strip()
    if not label:
        raise ValidationError("Jeder Platz braucht eine Bezeichnung.")
    if len(label) > MAX_LABEL:
        raise ValidationError(f"„{label[:MAX_LABEL]}…“ ist zu lang, höchstens {MAX_LABEL} Zeichen.")
    row = seat.get("row")
    if isinstance(row, bool) or not isinstance(row, int) or not 1 <= row <= MAX_ROWS:
        raise ValidationError(f"Ein Fahrzeug hat höchstens {MAX_ROWS} Sitzreihen.")
    key = seat.get("key") or ""
    if key and (not isinstance(key, str) or not _KEY.fullmatch(key)):
        raise ValidationError("Ein Platz ist ungültig.")
    return _seat(key, label, row, seat.get("respiratory") is True)


def clean_seats(value):
    """Plan prüfen und ordnen; neue Plätze bekommen einen Schlüssel, vorhandene behalten ihren."""
    if not isinstance(value, list) or len(value) > MAX_SEATS:
        raise ValidationError(f"Ein Sitzplan hat höchstens {MAX_SEATS} Plätze.")
    seats = [_check_seat(seat) for seat in value]
    keys = [seat["key"] for seat in seats if seat["key"]]
    labels = [seat["label"].casefold() for seat in seats]
    if len(set(keys)) != len(keys) or len(set(labels)) != len(labels):
        raise ValidationError("Jede Bezeichnung darf nur einmal vorkommen.")
    if not {DRIVER, LEADER} <= set(keys):
        raise ValidationError("Maschinist und Einheitsführung gehören in jeden Sitzplan.")
    number = 1
    for seat in seats:
        if seat["key"]:
            continue
        while f"seat_{number}" in keys:
            number += 1
        seat["key"] = f"seat_{number}"
        keys.append(seat["key"])
    rows = {row: index for index, row in enumerate(sorted({seat["row"] for seat in seats}), start=1)}
    return sorted(({**seat, "row": rows[seat["row"]]} for seat in seats), key=lambda seat: seat["row"])
