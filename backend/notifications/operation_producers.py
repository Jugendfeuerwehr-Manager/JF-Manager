"""Reminders about missing vehicle reports: inbox and push. Push texts name no person and no place."""

from users.models import CustomUser

from .dispatch import queue_push
from .inbox import notify, staff_with_permission
from .models import InboxItem

KIND = "operation_report"


def _leader_accounts(operation, line):
    """Staff account of the vehicle leader according to the seating plan."""
    leaders = operation.people.filter(vehicle_id=line.vehicle_id, seat="leader").values("member_id")
    return CustomUser.objects.filter(
        is_active=True,
        account_kind=CustomUser.AccountKind.STAFF,
        account_link__member__in=leaders,
        account_link__status="confirmed",
    )


def remind_vehicle_report(operation, line, report):
    """Vehicle leader, else whoever started the report, else everyone who may write it. Returns how many."""
    recipients = list(_leader_accounts(operation, line))
    if not recipients and report.author_id and report.revision and report.author.is_active:
        recipients = [report.author]
    if not recipients:
        recipients = list(staff_with_permission("operations.write_vehicle_report", operation.department_id))
    item = notify(
        kind=KIND,
        category=InboxItem.Category.STAFFING,
        title=f"Fahrzeugbericht fehlt: {line.vehicle.name}, {operation.keyword or operation.kind or 'Einsatz'}",
        department=operation.department_id,
        obj=report,
        link=f"/einsaetze/{operation.pk}/fahrzeug/{line.pk}",
        recipients=recipients,
        group_key=f"{KIND}:{report.pk}",
        push_text="Ein Fahrzeugbericht fehlt noch.",
        counted=False,
    )
    for user in recipients:
        queue_push(user, item, "services", explicit=True)
    return len(recipients)
