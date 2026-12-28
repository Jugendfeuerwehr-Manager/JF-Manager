"""Fragen einer Berichtsvorlage: Aufbau, Sichtbarkeit und Antworten.

Anders als ein Aufnahmeformular (``admissions/schema.py``) hat ein Bericht nur eine Liste von Elementen. Ein Element ist
``{"id", "type", "key", "label", "required", "options", "unit", "target", "visible_if": {"field", "equals"}}``.
``target`` nennt ein Feld des Einsatzes, das MPF als eigene Spalte kennt; alles andere steht als Satz im Bericht.
"""

import re
from dataclasses import dataclass

CHOICE_TYPES = {"choice", "multi"}
INPUT_TYPES = CHOICE_TYPES | {"yesno", "number", "text"}
CONTENT_TYPES = {"heading", "hint"}
TYPES = INPUT_TYPES | CONTENT_TYPES
KEY_PATTERN = re.compile(r"^[a-z][a-z0-9_]{0,39}$")
MAX_ELEMENTS = 60
MAX_OPTIONS = 20
MAX_TEXT = 2000
YES, NO = "Ja", "Nein"


@dataclass(frozen=True)
class Target:
    label: str
    numeric: bool = False
    max_length: int = 30


# Felder am Einsatz, die eine Antwort füllen darf (MPF ``EIN_STAMM``)
TARGETS = {
    "situation": Target("Lage"),
    "cause": Target("Ursache"),
    "course": Target("Verlauf"),
    "weather": Target("Wettereinfluss"),
    "alarmed_by": Target("Alarmierung durch"),
    "rescued_people": Target("Gerettete Personen", numeric=True),
    "injured_people": Target("Verletzte", numeric=True),
    "dead_people": Target("Tote", numeric=True),
    "rescued_animals": Target("Gerettete Tiere", numeric=True),
}


def elements(schema):
    return schema.get("elements") or [] if isinstance(schema, dict) else []


def inputs(schema):
    return [element for element in elements(schema) if element.get("type") in INPUT_TYPES]


def _choice_values(element):
    return [YES, NO] if element["type"] == "yesno" else element.get("options") or []


def _check_choice(element):
    options = element.get("options")
    if not isinstance(options, list) or not options:
        return "Eine Auswahl braucht mindestens eine Antwort."
    if len(options) > MAX_OPTIONS:
        return f"Höchstens {MAX_OPTIONS} Antworten."
    if any(not isinstance(option, str) or not option.strip() or len(option) > 60 for option in options):
        return "Jede Antwort braucht einen Text mit höchstens 60 Zeichen."
    if len(set(options)) != len(options):
        return "Jede Antwort darf nur einmal vorkommen."
    return ""


def _check_target(element, kind, used):
    name = element.get("target")
    if not name:
        return ""
    target = TARGETS.get(name)
    if target is None or kind != "total":
        return "Dieses Feld am Einsatz gibt es nicht."
    if target.numeric != (element["type"] == "number") or element["type"] == "multi":
        return f"„{target.label}“ passt nicht zu dieser Art von Frage."
    if name in used:
        return f"„{target.label}“ füllt schon eine andere Frage."
    used.add(name)
    return ""


def _check_visibility(element, earlier):
    rule = element.get("visible_if")
    if rule is None:
        return ""
    if not isinstance(rule, dict) or rule.get("field") not in earlier:
        return "Die Sichtbarkeit darf nur von einer Frage davor abhängen."
    source = earlier[rule["field"]]
    if source["type"] not in CHOICE_TYPES | {"yesno"}:
        return "Die Sichtbarkeit braucht eine Auswahl oder eine Ja/Nein-Frage."
    if rule.get("equals") not in _choice_values(source):
        return "Diese Antwort gibt es in der Frage davor nicht."
    return ""


def _check_element(element, kind, state):
    if not isinstance(element, dict) or element.get("type") not in TYPES:
        return "Unbekannter Baustein."
    if not isinstance(element.get("id"), str) or element["id"] in state["ids"]:
        return "Jeder Baustein braucht eine eindeutige Kennung."
    state["ids"].add(element["id"])
    if not isinstance(element.get("label"), str) or not element["label"].strip():
        return "Bitte eine Beschriftung eingeben."
    if len(element["label"]) > 200:
        return "Die Beschriftung ist zu lang."
    step = element.get("step", 1)
    if isinstance(step, bool) or not isinstance(step, int) or not 1 <= step <= 1000:
        return "Die Schrittweite muss zwischen 1 und 1000 liegen."
    if not isinstance(element.get("unit", ""), str) or len(element.get("unit", "")) > 20:
        return "Die Einheit darf höchstens 20 Zeichen haben."
    if element["type"] in CONTENT_TYPES:
        return _check_visibility(element, state["earlier"])
    key = element.get("key")
    if not isinstance(key, str) or not KEY_PATTERN.match(key) or key in state["earlier"]:
        return "Jede Frage braucht einen eindeutigen Schlüssel."
    problem = _check_choice(element) if element["type"] in CHOICE_TYPES else ""
    problem = problem or _check_target(element, kind, state["targets"]) or _check_visibility(element, state["earlier"])
    state["earlier"][key] = element
    return problem


def check(schema, kind, *, for_publish=False):
    """``[{"path", "message"}]``; leer, wenn die Vorlage gültig ist."""
    if not isinstance(schema, dict) or not isinstance(schema.get("elements"), list):
        return [{"path": "", "message": "Die Vorlage braucht eine Liste von Bausteinen."}]
    if len(schema["elements"]) > MAX_ELEMENTS:
        return [{"path": "", "message": f"Höchstens {MAX_ELEMENTS} Bausteine."}]
    if for_publish and not schema["elements"]:
        return [{"path": "", "message": "Eine leere Vorlage kann nicht veröffentlicht werden."}]
    state = {"ids": set(), "earlier": {}, "targets": set()}
    problems = []
    for index, element in enumerate(schema["elements"]):
        message = _check_element(element, kind, state)
        if message:
            problems.append({"path": f"elements.{index}", "message": message})
    return problems


def visible_elements(schema, answers):
    """Sichtbare Elemente. Hängt eine Frage an einer ausgeblendeten, ist sie ebenfalls ausgeblendet."""
    shown, result = set(), []
    for element in elements(schema):
        rule = element.get("visible_if")
        if rule:
            value = answers.get(rule["field"]) if rule["field"] in shown else None
            if value != rule["equals"] and not (isinstance(value, list) and rule["equals"] in value):
                continue
        if element.get("key"):
            shown.add(element["key"])
        result.append(element)
    return result


def _clean_value(element, value):
    """Gültiger Wert oder ``None``; ``ValueError`` bei unpassender Angabe."""
    if value in (None, "", []):
        return None
    kind = element["type"]
    if kind == "number":
        if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 32767:
            raise ValueError("Bitte eine ganze Zahl ab 0 eingeben.")
        return value
    if kind == "multi":
        if not isinstance(value, list) or any(item not in element["options"] for item in value):
            raise ValueError("Diese Auswahl gibt es nicht.")
        return [option for option in element["options"] if option in value]
    if not isinstance(value, str):
        raise ValueError("Ungültige Angabe.")
    if kind in {"choice", "yesno"} and value not in _choice_values(element):
        raise ValueError("Diese Auswahl gibt es nicht.")
    return value.strip()[:MAX_TEXT] or None


def clean_answers(schema, answers):
    """``(Antworten, Fehler je Frage)``. Unbekannte Schlüssel fallen weg."""
    if not isinstance(answers, dict):
        return {}, {"answers": "Ungültige Antworten."}
    cleaned, errors = {}, {}
    for element in inputs(schema):
        try:
            value = _clean_value(element, answers.get(element["key"]))
        except ValueError as exc:
            errors[element["key"]] = str(exc)
            continue
        if value is not None:
            cleaned[element["key"]] = value
    return cleaned, errors


def missing_required(schema, answers):
    """Beschriftungen sichtbarer Pflichtfragen ohne Antwort."""
    return [
        element["label"]
        for element in visible_elements(schema, answers)
        if element.get("required") and element["type"] in INPUT_TYPES and answers.get(element["key"]) is None
    ]


def answer_text(element, value):
    if value is None:
        return ""
    if isinstance(value, list):
        return ", ".join(value)
    return f"{value} {element.get('unit') or ''}".strip()


def visible_answers(schema, answers):
    """``[(Element, Antwort als Text)]`` der beantworteten, sichtbaren Fragen."""
    return [
        (element, answer_text(element, answers[element["key"]]))
        for element in visible_elements(schema, answers)
        if element["type"] in INPUT_TYPES and answers.get(element["key"]) is not None
    ]
