"""Deleting applications and text blocks, with what it changes shown beforehand.

An application goes with its answers, files and decisions. Its seals stay: they are
append-only and contain no personal data, so the public check of an old printout still
answers (signature and chain, without a record to compare). A member already created
from the application stays; the application was the signed evidence of its consents.

A text block is copied into every published form version, so deleting it only touches
drafts that still point to it: they keep its text as fixed text.
"""

import logging

from django.db import transaction
from django.db.models import Q

from admissions.models import AdmissionForm, AdmissionTextBlock, Application
from admissions.schema import iter_elements

logger = logging.getLogger(__name__)

# Deleting an application is part of managing it in its department, like taking it over: the
# standard roles carry no delete_* rights (role-permission-manifest), and the admission editors
# (Jugendwart, Abteilungsjugendwart) hold the take-over right; the committee alone does not.
DELETE_APPLICATION_RIGHT = "admissions.take_over_application"


def application_deletion_impact(application):
    """What deleting the application removes or leaves behind, for the confirmation dialog."""
    member = application.member
    voucher = application.voucher
    return {
        "status": application.status,
        "status_label": application.get_status_display(),
        "decision_count": application.decisions.count(),
        "meetings": sorted(
            {str(decision.meeting) for decision in application.decisions.select_related("meeting") if decision.meeting}
        ),
        "file_count": application.files.count(),
        "member": {"id": member.pk, "name": f"{member.name} {member.lastname}".strip()} if member else None,
        "voucher": (voucher.label or voucher.code_hint) if voucher else None,
    }


def delete_application(application, *, by=None):
    """Delete the application with its files, decisions and inbox entries."""
    from notifications.models import InboxItem

    with transaction.atomic():
        application = Application.objects.select_for_update().get(pk=application.pk)
        for item in application.files.all():
            item.delete()  # one by one, so django_cleanup removes the stored file
        InboxItem.objects.filter(object_type="admissions.application", object_id=application.pk).delete()
        application_id, department_id = application.pk, application.department_id
        application.delete()
    # Ids only: the name of the applicant must not outlive the application in the log.
    logger.info(
        "Aufnahmeantrag %s (Abteilung %s) gelöscht von Benutzer %s",
        application_id,
        department_id,
        getattr(by, "pk", None),
    )


def _forms_using(block):
    """Forms whose draft points to the block (the department's forms, or all for a central block)."""
    forms = AdmissionForm.objects.all()
    if block.department_id is not None:
        forms = forms.filter(Q(department_id=block.department_id) | Q(department__isnull=True))
    return [
        form
        for form in forms.order_by("title")
        if any(element.get("text_block") == block.pk for _, element in iter_elements(form.draft_schema or {}))
    ]


def text_block_deletion_impact(block):
    return {"forms": [{"id": form.pk, "title": form.title} for form in _forms_using(block)]}


def delete_text_block(block):
    """Delete the block; drafts that use it keep its text as fixed text."""
    with transaction.atomic():
        for form in _forms_using(block):
            schema = form.draft_schema
            for _, element in iter_elements(schema):
                if element.get("text_block") != block.pk:
                    continue
                element.pop("text_block")
                element["html"] = block.body
            form.draft_schema = schema
            form.save(update_fields=["draft_schema", "updated_at"])
        AdmissionTextBlock.objects.filter(pk=block.pk).delete()
