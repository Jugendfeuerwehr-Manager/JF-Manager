"""Reporting, changing and reading accident reports."""

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from members.models import ExportAudit
from notifications import inbox
from notifications.models import InboxItem

from .access import VIEW
from .models import AccidentReport

KIND = "accident_report"
Status = AccidentReport.Status


def audit(user, report, action):
    ExportAudit.objects.create(
        actor_id=user.pk,
        action=action,
        object_type="accidents.accidentreport",
        object_id=report.pk,
        department_ids=[report.department_id],
        status_code=200,
    )


@transaction.atomic
def submit(user, data):
    member = data["member"]
    report = AccidentReport.objects.create(
        **data, person_name=f"{member.name} {member.lastname}".strip(), created_by=user
    )
    audit(user, report, "accident_add")
    inbox.notify(  # no name and nothing about the injury: the inbox is not encrypted
        kind=KIND,
        category=InboxItem.Category.REQUESTS,
        item_type=InboxItem.ItemType.TASK,
        title="Neue Unfallmeldung prüfen",
        department=report.department,
        obj=report,
        permission=VIEW,
        link=f"/unfallmeldungen/{report.pk}",
        push_text="Es gibt eine neue Unfallmeldung.",
    )
    return report


@transaction.atomic
def change(user, report, data):
    report = AccidentReport.objects.select_for_update().get(pk=report.pk)
    status = data.get("status", report.status)
    if report.status == Status.CLOSED and status == Status.CLOSED:
        raise ValidationError({"detail": "Die Meldung ist abgeschlossen. Bitte zuerst wieder öffnen."})
    for field, value in data.items():
        setattr(report, field, value)
    if status == Status.REPORTED and report.reported_on is None:
        report.reported_on = timezone.localdate()
    report.save()
    audit(user, report, "accident_change")
    if status == Status.CLOSED:
        inbox.complete_tasks(report, kind=KIND, by=user)
    return report
