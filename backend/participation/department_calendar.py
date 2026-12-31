"""The services of one department as an iCalendar file for other systems, e.g. a station monitor.

Uses the address handling of ``calendar_feed`` (random address, only its hash stored, shown once, organisation
switch, expiry without use). What differs:

* The address belongs to the department. It stays when the person who created it leaves; everybody with
  the right sees and revokes all addresses of the department.
* It says what is planned, never who comes: title, time, place and description, no answers, names,
  groups, internal notes or plan.
* Drafts, services for selected people and services without the tick ``in_calendar_feed`` are left out.
"""

import logging
import re

from django.db import transaction

from departments.models import Department
from training.models import TrainingSession

from . import calendar_feed
from .models import DepartmentCalendar
from .service import ParticipationError

security_log = logging.getLogger("security.calendar")
RIGHT = "participation.manage_department_calendar"
MAX_PER_DEPARTMENT = 10
MAX_DESCRIPTION = 2000


def addresses(department):
    return calendar_feed.usable(model=DepartmentCalendar).filter(department=department)


def create_address(department, user, name):
    """``(address, token)``; the token is not stored and cannot be shown again."""
    calendar_feed.require_enabled()
    token, token_hash = calendar_feed.new_token()
    with transaction.atomic():
        Department.objects.select_for_update().get(pk=department.pk)  # serialises the limit
        calendar_feed.expired(model=DepartmentCalendar).filter(department=department).delete()
        if DepartmentCalendar.objects.filter(department=department).count() >= MAX_PER_DEPARTMENT:
            raise ParticipationError(
                "limit",
                f"Mehr als {MAX_PER_DEPARTMENT} Kalender-Links je Abteilung sind nicht möglich. "
                "Bitte widerrufe einen alten.",
            )
        address = DepartmentCalendar.objects.create(
            department=department, created_by=user, name=name, token_hash=token_hash
        )
    security_log.info(
        "department calendar created user=%s department=%s address=%s", user.pk, department.pk, address.pk
    )
    return address, token


def revoke_address(department, user, address_id):
    """Only addresses of ``department``; returns whether there was one."""
    deleted, _ = DepartmentCalendar.objects.filter(department=department, pk=address_id).delete()
    if deleted:
        security_log.info(
            "department calendar revoked user=%s department=%s address=%s", user.pk, department.pk, address_id
        )
    return bool(deleted)


def address_for(token):
    """The address behind ``token``, or None for anything that must not be answered."""
    return (
        calendar_feed.with_token(token, DepartmentCalendar)
        .select_related("department")
        .filter(department__is_active=True)
        .first()
    )


def _text(value):
    """Several lines without other control characters; the library escapes the rest."""
    lines = re.sub(r"\r\n?|[\u2028\u2029]", "\n", value or "")
    text = re.sub(r"[\x00-\x09\x0b-\x1f\x7f]+", " ", lines).strip()
    return text if len(text) <= MAX_DESCRIPTION else f"{text[: MAX_DESCRIPTION - 1]}…"


def _event(session, host):
    cancelled = session.status == TrainingSession.Status.CANCELLED
    title = calendar_feed.line(session.title)
    event = calendar_feed.base_event(session, host)
    event.add("summary", f"Abgesagt: {title}" if cancelled else title)
    event.add("status", "CANCELLED" if cancelled else "CONFIRMED")
    event.add("transp", "TRANSPARENT" if cancelled else "OPAQUE")
    if session.location:
        event.add("location", calendar_feed.line(session.location))
    description = _text(session.description)
    if description:
        event.add("description", description)
    return event


def render_department_calendar(department, now=None):
    """The iCalendar file as bytes."""
    sessions = (
        calendar_feed.window(now)
        .filter(department=department, restricted=False, in_calendar_feed=True)
        .order_by("date", "start_time", "pk")[: calendar_feed.MAX_EVENTS]
    )
    host = calendar_feed.calendar_host()
    calendar = calendar_feed.new_calendar("Abteilungskalender", calendar_feed.line(department.name))
    for session in sessions:
        calendar.add_component(_event(session, host))
    return calendar.to_ical()
