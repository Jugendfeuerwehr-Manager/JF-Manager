"""Einsatzbestätigung für den Arbeitgeber: wer von wann bis wann im Einsatz war und bis wann nicht arbeitsfähig.

Die Zeiten kommen aus dem Einsatz und lassen sich beim Erstellen berichtigen. Word gibt es sofort zum Unterschreiben und
Stempeln. Der Versand läuft im Hintergrund: Jede Person bekommt nur ihr eigenes Blatt als PDF. Gespeichert wird, wann
welche Bestätigung herausging, nicht das Dokument.
"""

import logging
from dataclasses import dataclass
from datetime import datetime, timedelta

from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.mail import EmailMessage
from django.core.validators import validate_email
from django.db import transaction
from django.utils import timezone
from dynamic_preferences.registries import global_preferences_registry
from rest_framework.exceptions import ValidationError

from documents.models import DocumentTemplate
from documents.services import pdf
from documents.services.checking import TemplateProblem, check_operation_template
from documents.services.generation import generate
from documents.services.samples import build_sample
from jf_manager_backend.email_backend import default_from_email
from members.models import Member
from operations.models import Operation, OperationConfirmation

logger = logging.getLogger(__name__)

EXTRA_SETTING = "service__confirmation_extra_minutes"
MAX_EXTRA_MINUTES = 1440
MAX_PEOPLE = 200
# Danach gilt ein Versand als abgebrochen (z. B. Neustart des Workers) und lässt sich wiederholen
STALE = timedelta(minutes=30)
INTERRUPTED = "Der Versand wurde unterbrochen. Bitte noch einmal senden."
Status = OperationConfirmation.Status


@dataclass
class Participation:
    member: Member
    started_at: datetime
    ended_at: datetime | None


def extra_minutes():
    value = global_preferences_registry.manager()[EXTRA_SETTING]
    return value if isinstance(value, int) and 0 <= value <= MAX_EXTRA_MINUTES else 60


def participations(operation):
    """Je Mitglied eine Zeitspanne über alle Abschnitte; Ehemalige haben kein Mitglied mehr und fehlen hier.

    Ohne eigene Zeit gilt der Alarm als Beginn, als Ende das Einrücken des Fahrzeugs, sonst das Einsatzende.
    """
    returned = dict(operation.vehicles.values_list("vehicle_id", "returned_at"))
    found = {}
    people = operation.people.filter(member__isnull=False).select_related("member__account_link__user")
    for person in people.order_by("member__lastname", "member__name", "member_id", "pk"):
        start = person.started_at or operation.alarm_at
        end = person.ended_at or returned.get(person.vehicle_id) or operation.ended_at
        known = found.get(person.member_id)
        if known is None:
            found[person.member_id] = Participation(person.member, start, end)
            continue
        known.started_at = min(known.started_at, start)
        known.ended_at = max(known.ended_at, end) if known.ended_at and end else None
    return list(found.values())


def address_of(member):
    """E-Mail-Adresse des Mitglieds, sonst die seines bestätigten Kontos. Eltern bekommen keine Bestätigung."""
    link = getattr(member, "account_link", None)
    confirmed = link is not None and link.status == link.Status.CONFIRMED and link.user.is_active
    for address in ((member.email or "").strip(), link.user.email if confirmed else ""):
        try:
            validate_email(address)
        except DjangoValidationError:
            continue
        return address
    return ""


def templates_for(operation):
    """Aktive Vorlagen der Abteilung und der Organisation; die eigene Abteilung zuerst."""
    templates = DocumentTemplate.objects.filter(kind=DocumentTemplate.Kind.OPERATION, is_active=True)
    own = list(templates.filter(department_id=operation.department_id))
    return own + list(templates.filter(department__isnull=True))


def latest(operation):
    """``{Mitglied: letzte Bestätigung}``"""
    return {entry.member_id: entry for entry in operation.confirmations.order_by("created_at", "pk")}


def is_running(confirmation):
    return confirmation.status in (Status.PENDING, Status.SENDING) and confirmation.created_at > timezone.now() - STALE


# --- Dokument ---------------------------------------------------------------------------------------------


def _moment(value):
    return f"{timezone.localtime(value):%d.%m.%Y, %H:%M} Uhr"


def _duration(start, end):
    hours, minutes = divmod(round((end - start).total_seconds() / 60), 60)
    return f"{hours} Std. {minutes} Min." if hours else f"{minutes} Min."


def context(operation, member, start, end, extra):
    place = " ".join(filter(None, [operation.postal_code, operation.city]))
    return {
        "name": f"{member.name} {member.lastname}".strip(),
        "vorname": member.name,
        "nachname": member.lastname,
        "teilnahme_von": _moment(start),
        "teilnahme_bis": _moment(end),
        "nicht_arbeitsfaehig_bis": _moment(end + timedelta(minutes=extra)),
        "aufschlag": str(extra),
        "dauer": _duration(start, end),
        "einsatz_datum": f"{timezone.localtime(operation.alarm_at):%d.%m.%Y}",
        "einsatz_nummer": operation.number,
        "stichwort": operation.keyword or operation.kind,
        "einsatzort": ", ".join(filter(None, [operation.street, place])),
        "abteilung": operation.department.name,
        "datum": f"{timezone.localdate():%d.%m.%Y}",
    }


def template_content(template):
    """Datei der Vorlage, noch einmal geprüft; ohne Auswahl die mitgelieferte."""
    if template is None:
        return build_sample("confirmation")
    with template.file.open("rb") as stream:
        content = stream.read()
    check_operation_template(content)
    return content


def word_file(operation, people, extra, template):
    """Eine Word-Datei mit einer Seite je Person."""
    try:
        content = template_content(template)
    except TemplateProblem as problem:
        raise ValidationError({"template": problem.messages}) from problem
    return generate(content, [context(operation, p.member, p.started_at, p.ended_at, extra) for p in people])


# --- Versand ----------------------------------------------------------------------------------------------


def request_sending(operation, people, extra, template, user):
    """Versand vormerken und starten; ein laufender Versand an dieselbe Person wird nicht verdoppelt."""
    if not pdf.is_available():
        raise ValidationError(
            "Der Versand als PDF ist auf diesem Server nicht eingerichtet. Die Word-Datei kannst du herunterladen."
        )
    missing = [f"{p.member.name} {p.member.lastname}" for p in people if not address_of(p.member)]
    if missing:
        raise ValidationError({"people": f"Ohne E-Mail-Adresse: {', '.join(missing)}."})
    with transaction.atomic():
        Operation.objects.select_for_update().get(pk=operation.pk)
        known = latest(operation)
        if any(p.member.pk in known and is_running(known[p.member.pk]) for p in people):
            raise ValidationError({"people": "An mindestens eine Person wird gerade schon gesendet."})
        created = [
            OperationConfirmation.objects.create(
                operation=operation,
                member=p.member,
                template=template,
                template_name=template.name if template else "",
                started_at=p.started_at,
                ended_at=p.ended_at,
                extra_minutes=extra,
                created_by=user,
            ).pk
            for p in people
        ]
        transaction.on_commit(lambda: _start(created))
    return created


def _start(ids):
    if not getattr(settings, "RQ_QUEUES", None):  # ohne Worker, z. B. in der Demo
        send_confirmations(ids)
        return
    try:
        from operations.tasks import send_confirmations_job

        send_confirmations_job.delay(ids)
    except Exception:  # Redis nicht erreichbar: sagen statt still liegen lassen
        logger.exception("Einsatzbestätigungen konnten nicht eingereiht werden")
        _fail(OperationConfirmation.objects.filter(pk__in=ids), "Der Versand konnte nicht gestartet werden.")


def _fail(entries, message):
    entries.update(status=Status.FAILED, error=message[:200])


def send_confirmations(ids):
    """Im Worker: Blätter füllen, in einem Lauf umwandeln, einzeln verschicken."""
    waiting = OperationConfirmation.objects.filter(pk__in=ids, status=Status.PENDING)
    claimed = [pk for pk in waiting.values_list("pk", flat=True) if waiting.filter(pk=pk).update(status=Status.SENDING)]
    entries = list(
        OperationConfirmation.objects.filter(pk__in=claimed)
        .select_related("operation__department", "member__account_link__user", "template")
        .order_by("pk")
    )
    try:
        files = pdf.to_pdf([_document(entry) for entry in entries])
    except (pdf.PdfUnavailable, TemplateProblem) as problem:
        _fail(OperationConfirmation.objects.filter(pk__in=claimed), str(problem))
        return
    except Exception:
        logger.exception("Einsatzbestätigungen konnten nicht erstellt werden")
        _fail(OperationConfirmation.objects.filter(pk__in=claimed), "Das Dokument konnte nicht erstellt werden.")
        return
    for entry, content in zip(entries, files, strict=True):
        _send(entry, content)


def _document(entry):
    if entry.template is None and entry.template_name:
        raise TemplateProblem(["Die Vorlage wurde inzwischen gelöscht."])
    values = context(entry.operation, entry.member, entry.started_at, entry.ended_at, entry.extra_minutes)
    return generate(template_content(entry.template), [values])


def _send(entry, content):
    day = timezone.localtime(entry.operation.alarm_at)
    mail = EmailMessage(
        subject=f"Einsatzbestätigung vom {day:%d.%m.%Y}",
        body=(
            f"Hallo {entry.member.name},\n\n"
            f"im Anhang ist die Bestätigung über deine Teilnahme am Einsatz vom {day:%d.%m.%Y}, zum Beispiel für deinen "
            "Arbeitgeber.\n\n"
            "Stimmt eine Zeit nicht? Dann melde dich bei der Einsatzleitung.\n\n"
            f"{entry.operation.department.name}\n"
        ),
        from_email=default_from_email(),
        to=[address_of(entry.member)],
        attachments=[(f"Einsatzbestaetigung_{day:%Y-%m-%d}.pdf", content, "application/pdf")],
    )
    found = OperationConfirmation.objects.filter(pk=entry.pk)
    try:
        mail.send(fail_silently=False)
    except Exception as exc:
        logger.error("Einsatzbestätigung %s nicht gesendet: %s", entry.pk, type(exc).__name__)
        _fail(found, "Der Mailserver hat die Nachricht nicht angenommen.")
        return
    found.update(status=Status.SENT, sent_at=timezone.now(), error="")
