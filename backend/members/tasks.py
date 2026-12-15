import django_rq

from members.models import EmailMessage
from members.services.email_service import MemberEmailService


@django_rq.job("default")
def send_email_message_job(message_id: int) -> dict | None:
    """RQ task: send the pending recipients of one member e-mail (UX-07.2)."""
    message = EmailMessage.objects.filter(pk=message_id).first()
    if message is None:
        return None
    return MemberEmailService.send_email_message(message)


@django_rq.job("default")
def reroute_event_notes_job() -> int:
    """RQ task (issue #58): store internal entry texts as the encryption setting asks."""
    from members.services.parent_notes import reroute_internal_notes

    return reroute_internal_notes()
