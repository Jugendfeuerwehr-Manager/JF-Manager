"""Fahrzeug- und Gesamtbericht: Vorlage wählen, speichern, absenden, Text vorschlagen."""

import re
from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.db.models import F
from django.utils import timezone
from rest_framework.exceptions import APIException, ValidationError

from equipment.models import Asset, VehicleLogEntry
from equipment.workshops import report_defect, report_missing
from operations import crew, report_defaults, report_schema
from operations.access import is_respiratory
from operations.models import (
    Operation,
    OperationEquipment,
    OperationPerson,
    OperationReport,
    ReportKind,
    ReportTemplate,
    ReportTemplateVersion,
    ReportTextBlock,
)

TIMES = ("departed_at", "arrived_at", "left_at", "returned_at")
TIME_LABELS = {
    "departed_at": "Ausgerückt",
    "arrived_at": "An Einsatzstelle",
    "left_at": "Von Einsatzstelle",
    "returned_at": "Eingerückt",
}
PRESSURE_MAX = 400


class StaleReport(APIException):
    status_code = 409
    default_code = "stale_report"
    default_detail = "Der Bericht wurde inzwischen auf einem anderen Gerät geändert. Bitte neu laden."


# --- Vorlage ---------------------------------------------------------------------------------------------


def _normalize(keyword):
    """„B 3 Zimmerbrand“ und „b3 zimmerbrand“ gleich behandeln."""
    return re.sub(r"(?<=[^\W\d_])\s+(?=\d)", "", " ".join((keyword or "").split())).casefold()


def _match_length(keyword, template):
    """Länge des passenden Stichworts; das längste gewinnt („B Wald“ vor „B“)."""
    lengths = [0]
    for entry in template.keywords or []:
        key = _normalize(entry)
        rest = keyword[len(key) :]
        if key and keyword.startswith(key) and not (rest and rest[0].isalnum()):
            lengths.append(len(key))
    return max(lengths)


def templates_for(department_id, kind):
    """Benutzbare Vorlagen, die der Abteilung zuerst; je Einsatzart gewinnt die der Abteilung."""
    rows = ReportTemplate.objects.filter(kind=kind, archived=False, versions__isnull=False).distinct()
    rows = [t for t in rows if t.department_id in (None, department_id)]
    rows.sort(key=lambda t: (t.department_id is None, t.name.casefold(), t.pk))
    seen, result = set(), []
    for template in rows:
        if template.name.casefold() not in seen:
            seen.add(template.name.casefold())
            result.append(template)
    return result


def choose_template(operation, kind):
    """Stichwort, dann Einsatzart, dann „Allgemein“; ``None`` = mitgelieferte allgemeine Fragen."""
    templates = templates_for(operation.department_id, kind)
    keyword = _normalize(operation.keyword)
    best = max(templates, key=lambda t: _match_length(keyword, t), default=None)
    if best is not None and _match_length(keyword, best):
        return best
    by_kind = [t for t in templates if operation.kind and t.name.casefold() == operation.kind.casefold()]
    return next(iter([*by_kind, *(t for t in templates if t.is_default)]), None)


def schema_of(report):
    return report.template_version.schema if report.template_version_id else report_defaults.BUILTIN[report.kind]


def _answers_key(report):
    return str(report.template_version.template_id) if report.template_version_id else "builtin"


def answers_of(report):
    return (report.answers or {}).get(_answers_key(report), {})


def current_report(operation, kind, user, vehicle=None):
    """Bericht mit passender Vorlage. Noch nicht angelegte Berichte sind ungespeichert: Lesen verändert nichts."""
    existing = OperationReport.objects.filter(operation=operation, kind=kind, vehicle=vehicle)
    report = existing.select_related("template_version__template", "author").first()
    if report is not None:
        return report
    template = choose_template(operation, kind)
    if kind == ReportKind.TOTAL and template and not template.is_default and not operation.kind:
        operation.kind = template.name[:30]  # gespeichert wird die Einsatzart mit dem Bericht
    return OperationReport(
        operation=operation,
        kind=kind,
        vehicle=vehicle,
        template_version=template.current_version if template else None,
        author=user,
    )


@transaction.atomic
def ensure_report(operation, kind, user, vehicle=None):
    """Wie ``current_report``, aber gespeichert. Der Einsatz wird gesperrt, damit kein zweiter Bericht entsteht."""
    Operation.objects.select_for_update().get(pk=operation.pk)
    report = current_report(operation, kind, user, vehicle)
    if report.pk is None:
        report.save()
        if kind == ReportKind.TOTAL:
            operation.save(update_fields=["kind", "updated_at"])
    return report


@transaction.atomic
def publish(template, user):
    problems = report_schema.check(template.draft, template.kind, for_publish=True)
    if problems:
        raise ValidationError({"draft": problems})
    current = ReportTemplate.objects.select_for_update().get(pk=template.pk).current_version
    if current is not None and current.schema == template.draft:
        raise ValidationError({"detail": "Seit der letzten Veröffentlichung hat sich nichts geändert."})
    return ReportTemplateVersion.objects.create(
        template=template, number=(current.number if current else 0) + 1, schema=template.draft, published_by=user
    )


@transaction.atomic
def install_defaults(department_id, user):
    """Mitgelieferte Vorlagen und Bausteine als eigene anlegen; vorhandene Einsatzarten bleiben unberührt."""
    created = 0
    for kind, name, keywords, elements, is_default in report_defaults.TEMPLATES:
        if ReportTemplate.objects.filter(department_id=department_id, kind=kind, name__iexact=name).exists():
            continue
        template = ReportTemplate.objects.create(
            department_id=department_id,
            kind=kind,
            name=name,
            keywords=keywords,
            is_default=is_default,
            draft={"elements": elements},
        )
        publish(template, user)
        created += 1
    if not ReportTextBlock.objects.filter(department_id=department_id).exists():
        for index, (title, text, kinds, suggested) in enumerate(report_defaults.TEXT_BLOCKS):
            ReportTextBlock.objects.create(
                department_id=department_id,
                title=title,
                text=text,
                kinds=kinds,
                in_suggestion=suggested,
                sort_order=(index + 1) * 10,
            )
    return created


# --- Speichern -------------------------------------------------------------------------------------------


def _lock(report, revision):
    """Bericht sperren und prüfen, dass niemand dazwischen gespeichert hat."""
    locked = OperationReport.objects.select_for_update().get(pk=report.pk)
    if revision is not None and revision != locked.revision:
        raise StaleReport()
    return locked


def _store_answers(report, answers):
    cleaned, errors = report_schema.clean_answers(schema_of(report), answers)
    if errors:
        raise ValidationError({"answers": errors})
    report.answers = {**(report.answers or {}), _answers_key(report): cleaned}
    return cleaned


def _touch(report, user):
    report.revision = F("revision") + 1
    report.author = user
    report.save()
    report.refresh_from_db()
    return report


def _save_times(line, data):
    for field in (*TIMES, "kilometres"):
        if field in data:
            setattr(line, field, data[field])
    previous = None
    for field in TIMES:
        value = getattr(line, field)
        if value is None:
            continue
        if previous is not None and value < getattr(line, previous):
            raise ValidationError({field: f"„{TIME_LABELS[field]}“ liegt vor „{TIME_LABELS[previous]}“."})
        previous = field
    line.save()


def _apply_respiratory(person, entry, assets):
    apparatus, mask = (assets.get(entry.get(key)) for key in ("breathing_apparatus", "mask"))
    start, end = entry.get("pressure_start"), entry.get("pressure_end")
    if start is not None and end is not None and end > start:
        raise ValidationError({"respiratory": "Der Druck nachher liegt über dem Druck vorher."})
    person.respiratory = True
    person.breathing_apparatus, person.mask = apparatus, mask
    person.pressure_start, person.pressure_end = start, end
    person.respiratory_minutes = entry.get("respiratory_minutes")
    person.save()


def _clear_respiratory(person):
    if not person.respiratory:
        return
    person.respiratory = False
    person.breathing_apparatus = person.mask = None
    person.pressure_start = person.pressure_end = person.respiratory_minutes = None
    person.save()


def _check_assets(ids, usable, *, field, respiratory=False):
    ids = {pk for pk in ids if pk}
    found = {asset.pk: asset for asset in usable.filter(pk__in=ids).select_related("group")}
    if set(found) != ids or (respiratory and not all(is_respiratory(asset) for asset in found.values())):
        raise ValidationError({field: "Dieses Gerät ist hier nicht bekannt."})
    return found


def _save_respiratory(line, entries, usable):
    """Atemschutz je Person: Der erste Eintrag gehört zum Sitzplatz, jeder weitere ist ein eigener Abschnitt.

    Bestätigte Abschnitte ändert der Fahrzeugbericht nicht mehr.
    """
    ids = [entry.get(key) for entry in entries for key in ("breathing_apparatus", "mask")]
    assets = _check_assets(ids, usable, field="respiratory", respiratory=True)
    sections = {}
    for person in line.operation.people.filter(vehicle_id=line.vehicle_id).order_by("pk"):
        sections.setdefault(person.member_id, []).append(person)
    wanted = {}
    for entry in entries:
        wanted.setdefault(entry["member"], []).append(entry)
    if set(wanted) - set(sections):
        raise ValidationError({"respiratory": "Atemschutz geht nur für Personen, die auf dem Fahrzeug sitzen."})
    for member_id, people in sections.items():
        rows = wanted.get(member_id, [])
        for index, person in enumerate(people):
            if person.confirmed_at:
                continue
            if index < len(rows):
                _apply_respiratory(person, rows[index], assets)
            elif index == 0:
                _clear_respiratory(person)
            else:
                person.delete()
        for entry in rows[len(people) :]:
            first = people[0]
            extra = OperationPerson(
                operation=line.operation, member_id=member_id, vehicle_id=line.vehicle_id, task=first.task
            )
            _apply_respiratory(extra, entry, assets)


def _save_equipment(line, asset_ids, usable):
    assets = _check_assets(asset_ids, usable, field="equipment")
    line.equipment.exclude(asset_id__in=assets).delete()
    for asset_id in assets:
        OperationEquipment.objects.get_or_create(
            operation=line.operation, asset_id=asset_id, defaults={"vehicle": line}
        )


def _save_problems(report, problems, usable):
    """Schon weitergegebene Meldungen (``done``) bleiben, offene ersetzt die neue Liste."""
    _check_assets([problem.get("asset") for problem in problems], usable, field="problems")
    done = [problem for problem in report.problems or [] if problem.get("done")]
    fresh = [
        {"asset": p.get("asset"), "missing": bool(p.get("missing")), "text": (p.get("text") or "").strip()[:120]}
        for p in problems
        if not p.get("done")
    ]
    if any(problem["asset"] is None and not problem["text"] for problem in fresh):
        raise ValidationError({"problems": "Bitte den Mangel kurz beschreiben oder ein Gerät wählen."})
    report.problems = done + fresh


@transaction.atomic
def save_vehicle_report(report, data, user, *, members, usable):
    """Alles, was das Tablet geändert hat, in einem Schritt. Nur gesendete Teile werden angefasst."""
    report = _lock(report, data.get("revision"))
    line = report.vehicle
    if "times" in data:
        _save_times(line, data["times"])
    if "crew" in data:
        crew.save_plan(report.operation, line, data["crew"], members)
    if "respiratory" in data:
        _save_respiratory(line, data["respiratory"], usable)
    if "equipment" in data:
        _save_equipment(line, data["equipment"], usable)
    if "problems" in data:
        _save_problems(report, data["problems"], usable)
    if "answers" in data:
        _store_answers(report, data["answers"])
    if "text" in data:
        report.text = data["text"]
    return _touch(report, user)


def _apply_targets(operation, schema, answers):
    """Antworten in die Felder des Einsatzes; eine ausgeblendete oder leere Frage leert ihr Feld."""
    shown = {element["id"] for element in report_schema.visible_elements(schema, answers)}
    for element in report_schema.inputs(schema):
        target = report_schema.TARGETS.get(element.get("target"))
        if target is None:
            continue
        value = answers.get(element["key"]) if element["id"] in shown else None
        setattr(operation, element["target"], value if target.numeric else (value or "")[: target.max_length])


@transaction.atomic
def save_total_report(report, data, user):
    """Einsatzart, Antworten und Berichtstext. Ein Wechsel der Einsatzart tauscht die Vorlage."""
    report = _lock(report, data.get("revision"))
    operation = report.operation
    kind = data.get("kind")
    if kind is not None and kind != operation.kind:
        templates = {t.name: t for t in templates_for(operation.department_id, ReportKind.TOTAL)}
        if kind not in templates:
            raise ValidationError({"kind": "Diese Einsatzart gibt es nicht."})
        operation.kind = kind
        current = report.template_version
        if current is None or current.template_id != templates[kind].pk:
            report.template_version = templates[kind].current_version
    if "answers" in data:
        _apply_targets(operation, schema_of(report), _store_answers(report, data["answers"]))
    if "text" in data:
        operation.report = data["text"]
    operation.save()
    return _touch(report, user)


# --- Absenden --------------------------------------------------------------------------------------------


def _forward_problems(report, user):
    vehicle = report.vehicle.vehicle
    for problem in report.problems:
        if problem.get("done"):
            continue
        asset = Asset.objects.filter(pk=problem["asset"]).first() if problem["asset"] else None
        text = problem["text"] or f"Mangel aus Einsatz {report.operation}"
        if asset is None:
            VehicleLogEntry.objects.create(
                vehicle=vehicle,
                kind=VehicleLogEntry.Kind.DEFECT,
                date=timezone.localdate(),
                purpose=text[:120],
                driver=user.get_full_name()[:80],
                created_by=user,
            )
        elif problem["missing"]:
            report_missing(vehicle, asset, user, problem["text"])
        else:
            report_defect(asset, text, user)
        problem["done"] = True


def _record_trip(line, user):
    """Fahrt ins Fahrtenbuch übernehmen, einmal je Fahrzeug und Einsatz; erneutes Absenden korrigiert sie."""
    if line.departed_at is None and line.kilometres is None:
        return
    operation = line.operation
    trip = line.trip or VehicleLogEntry(vehicle=line.vehicle, kind=VehicleLogEntry.Kind.TRIP, created_by=user)
    start = timezone.localtime(line.departed_at or operation.alarm_at)
    trip.date, trip.time_from = start.date(), start.time().replace(microsecond=0)
    if line.returned_at:
        trip.time_to = timezone.localtime(line.returned_at).time().replace(microsecond=0)
    trip.purpose = f"Einsatz {operation.keyword or operation.kind}".strip()[:120]
    trip.destination = ", ".join(filter(None, [operation.street, operation.city]))[:50]
    driver = operation.people.filter(vehicle_id=line.vehicle_id, seat="driver").select_related("member").first()
    trip.driver = f"{driver.member.name} {driver.member.lastname}".strip()[:80] if driver else ""
    if line.kilometres is not None:
        _set_odometer(trip, line)
    trip.save()
    if line.trip_id != trip.pk:
        line.trip = trip
        line.save(update_fields=["trip"])


def _set_odometer(trip, line):
    """Anfangsstand ist der letzte bekannte Endstand; ohne ihn steht die Strecke in der Bemerkung."""
    trip.notes = f"{line.kilometres.normalize():f} km laut Fahrzeugbericht"
    if trip.km_start is None:
        previous = line.vehicle.vehicle_log.filter(km_end__isnull=False).exclude(pk=trip.pk)
        trip.km_start = previous.order_by("-date", "-pk").values_list("km_end", flat=True).first()
    if trip.km_start is not None:
        trip.km_end = trip.km_start + int(Decimal(line.kilometres).to_integral_value(rounding="ROUND_HALF_UP"))


@transaction.atomic
def submit_vehicle_report(report, user):
    report = _lock(report, None)
    line = report.vehicle
    if not report.operation.people.filter(vehicle_id=line.vehicle_id).exists():
        raise ValidationError({"crew": "Es ist noch niemand auf dem Fahrzeug eingetragen."})
    missing = report_schema.missing_required(schema_of(report), answers_of(report))
    if missing:
        raise ValidationError({"answers": f"Noch offen: {', '.join(missing)}."})
    _forward_problems(report, user)
    _record_trip(line, user)
    report.status = OperationReport.Status.SUBMITTED
    report.submitted_at = timezone.now()
    return _touch(report, user)


# --- Text ------------------------------------------------------------------------------------------------


def _clock(value):
    return f"{timezone.localtime(value):%H:%M}" if value else ""


FIXED_PLACEHOLDERS = {
    "stichwort": "Alarmstichwort",
    "ort": "Einsatzort",
    "alarm": "Alarmzeit",
    "ende": "Ende des Einsatzes",
    "fahrzeuge": "Fahrzeuge im Einsatz",
    "atemschutz": "Zahl der Kräfte unter Atemschutz",
    "einsatzleitung": "Einsatzleitung",
}


def text_values(operation, report):
    """Platzhalter für Textbausteine: feste Angaben und die sichtbaren Antworten."""
    people = [person for person in operation.people.all() if person.respiratory]
    values = {
        "stichwort": operation.keyword or operation.kind,
        "ort": ", ".join(filter(None, [operation.place_object, operation.street, operation.city])),
        "alarm": _clock(operation.alarm_at),
        "ende": _clock(operation.ended_at),
        "fahrzeuge": ", ".join(line.vehicle.name for line in operation.vehicles.all()),
        "atemschutz": str(len({person.member_id for person in people})),
        "einsatzleitung": operation.leader,
    }
    for element, text in report_schema.visible_answers(schema_of(report), answers_of(report)):
        values[element["key"]] = text
    return values


def fill(text, values):
    """Platzhalter einsetzen. Fehlt eine Angabe, steht dort „…“, damit die Lücke beim Lesen auffällt."""
    return re.sub(r"\{([a-z][a-z0-9_]*)\}", lambda match: values.get(match.group(1)) or "…", text)


def text_blocks(operation, report):
    rows = ReportTextBlock.objects.all()
    own = [block for block in rows if block.department_id == operation.department_id]
    blocks = own or [block for block in rows if block.department_id is None]
    values = text_values(operation, report)
    return [
        {"id": block.pk, "title": block.title, "text": fill(block.text, values), "suggested": block.in_suggestion}
        for block in blocks
        if not block.kinds or operation.kind in block.kinds
    ]


def _vehicle_sentences(operation):
    """Was die Fahrzeugberichte melden, als lesbare Sätze (so kommt es auch in MPF an)."""
    for report in operation.reports.all():
        if report.kind != ReportKind.VEHICLE or report.status != OperationReport.Status.SUBMITTED:
            continue
        answers = report_schema.visible_answers(schema_of(report), answers_of(report))
        parts = [f"{element['label'].rstrip('?')}: {text}" for element, text in answers]
        parts += [report.text.strip()] if report.text.strip() else []
        if parts:
            yield f"{report.vehicle.vehicle.name}: {'. '.join(part.rstrip('.') for part in parts)}."


def suggest_text(operation, report):
    blocks = [block["text"] for block in text_blocks(operation, report) if block["suggested"]]
    if not blocks:
        values = text_values(operation, report)
        blocks = [fill(report_defaults.INTRO, values)]
        blocks += [
            f"{e['label'].rstrip('?')}: {t}."
            for e, t in report_schema.visible_answers(schema_of(report), answers_of(report))
        ]
    return "\n\n".join(filter(None, [" ".join(blocks), "\n".join(_vehicle_sentences(operation))]))


# --- Erinnerung ------------------------------------------------------------------------------------------

REMIND_AGAIN_AFTER = timedelta(hours=1)


def may_remind(report):
    return report.reminded_at is None or timezone.now() - report.reminded_at >= REMIND_AGAIN_AFTER
