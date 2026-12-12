"""Changing and deleting committee meetings.

Decisions taken in a meeting are sealed together with the meeting's date and protocol
reference, so those stay fixed once the meeting has decisions. Deleting such a meeting
lifts its decisions: each decision is removed, its application returns to the state before
it, and a revocation seal in the application's chain records what was lifted and by whom.
"""

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from admissions.models import AdmissionDecision, Application, CommitteeMeeting, Seal
from admissions.services import seal as seal_service
from admissions.services.decisions import STATUS_FOR_OUTCOME, decision_content
from admissions.services.submission import SUBJECT

# Part of every decision seal of the meeting (see decision_content), or of its department.
SEALED_FIELDS = ("department", "date", "protocol_ref")


def check_update(meeting, changes):
    """Refuse changes to fields that the meeting's sealed decisions rely on."""
    if not meeting.decisions.exists():
        return
    locked = [name for name in SEALED_FIELDS if name in changes and changes[name] != getattr(meeting, name)]
    if not locked:
        return
    raise ValidationError(
        {
            name: "Steht in versiegelten Beschlüssen dieser Sitzung und kann nicht mehr geändert werden."
            for name in locked
        }
    )


def _status_before(decision):
    """The application's status before ``decision``: the earlier decision's outcome, else submitted."""
    earlier = decision.application.decisions.filter(pk__lt=decision.pk).order_by("-pk").first()
    if earlier is None:
        return Application.Status.SUBMITTED
    return STATUS_FOR_OUTCOME[earlier.outcome]


def _blocker(decision):
    """Why the decision cannot be lifted any more, or an empty string."""
    application = decision.application
    if application.status == Application.Status.TAKEN_OVER:
        return "Der Antrag ist bereits als Mitglied übernommen."
    later = application.decisions.filter(pk__gt=decision.pk)
    if later.exclude(meeting_id=decision.meeting_id).exists():
        return "Über den Antrag wurde danach erneut beschlossen."
    # A later decision of the same meeting is lifted first and judged on its own.
    if later.exists():
        return ""
    if application.status != STATUS_FOR_OUTCOME[decision.outcome]:
        return f"Der Antrag hat inzwischen einen anderen Stand ({application.get_status_display()})."
    return ""


def deletion_impact(meeting):
    """What deleting the meeting changes, for the confirmation dialog."""
    entries = []
    for decision in meeting.decisions.select_related("application").order_by("pk"):
        application = decision.application
        restores_to = _status_before(decision)
        entries.append(
            {
                "application": application.pk,
                "applicant_name": application.applicant_name,
                "outcome": decision.outcome,
                "outcome_label": decision.get_outcome_display(),
                "restores_to": restores_to,
                "restores_to_label": Application.Status(restores_to).label,
                "blocker": _blocker(decision),
            }
        )
    return {"decisions": entries, "can_delete": not any(entry["blocker"] for entry in entries)}


def _revoke(decision, by):
    """Lift one decision: remove it, reopen its application and seal the revocation."""
    content = decision_content(decision)
    decision_seal = (
        seal_service.chain(SUBJECT, decision.application_id)
        .filter(kind=Seal.Kind.DECISION, content_hash=seal_service.sha256(seal_service.canonical(content)))
        .last()
    )
    application = decision.application
    application.status = _status_before(decision)
    decision.delete()
    application.save(update_fields=["status"])
    seal_service.seal(
        subject_type=SUBJECT,
        subject_id=application.pk,
        kind=Seal.Kind.DECISION_REVOKED,
        content={
            "decision": content,
            "revokes": decision_seal.seal_hash if decision_seal else None,
            "reason": "meeting_deleted",
            "revoked_by": getattr(by, "pk", None),
            "revoked_at": timezone.now().isoformat(),
        },
        revokes=decision_seal,
    )
    return application


def delete_meeting(meeting, *, by=None):
    """Delete the meeting and lift its decisions; all or nothing."""
    with transaction.atomic():
        meeting = CommitteeMeeting.objects.select_for_update().get(pk=meeting.pk)
        application_ids = meeting.decisions.values_list("application_id", flat=True)
        list(Application.objects.select_for_update().filter(pk__in=application_ids))
        impact = deletion_impact(meeting)
        blocked = [entry for entry in impact["decisions"] if entry["blocker"]]
        if blocked:
            raise ValidationError(
                {
                    "detail": "Die Sitzung kann nicht gelöscht werden: "
                    + " ".join(f"{entry['applicant_name']}: {entry['blocker']}" for entry in blocked)
                }
            )
        decisions = AdmissionDecision.objects.filter(meeting=meeting).select_related("application", "meeting")
        reopened = [_revoke(decision, by) for decision in decisions.order_by("-pk")]
        meeting.delete()
    transaction.on_commit(lambda: _reopen_tasks(reopened))
    return reopened


def _reopen_tasks(applications):
    """The decision had closed the inbox task; an application open again needs one."""
    from notifications import inbox
    from notifications.models import InboxItem

    for application in applications:
        inbox.notify(
            kind="admission_submitted",
            category=InboxItem.Category.REQUESTS,
            item_type=InboxItem.ItemType.TASK,
            title=f"Aufnahmeantrag von {application.applicant_name} (Beschluss aufgehoben)",
            department=application.department_id,
            obj=application,
            permission="admissions.view_application",
            link=f"/aufnahme/antraege/{application.pk}",
        )
