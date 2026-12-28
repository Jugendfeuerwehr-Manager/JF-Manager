import logging
import time

from django.core.management.base import BaseCommand
from django.db import close_old_connections

from notifications.dispatch import deliver_emails
from notifications.qualification_producers import remind_expiring_evidence
from notifications.reminders import run_due_reminders
from notifications.services import deliver_pending

logger = logging.getLogger("security.notifications")
REMINDER_INTERVAL = 60


class Command(BaseCommand):
    help = (
        "Queue due reminders and send queued Web Push notifications and notification e-mails; "
        "--loop runs a worker every 15 seconds."
    )

    def add_arguments(self, parser):
        parser.add_argument("--loop", action="store_true")

    def remind(self):
        """A failure here must not keep the worker from sending what is already queued."""
        try:
            run_due_reminders()
        except Exception:
            logger.exception("reminders failed")
        try:
            remind_expiring_evidence()
        except Exception:
            logger.exception("evidence reminders failed")

    def handle(self, *args, **options):
        next_reminders = 0.0
        try:
            while True:
                close_old_connections()
                if time.monotonic() >= next_reminders:  # NOTIF-04: once a minute is exact enough
                    next_reminders = time.monotonic() + REMINDER_INTERVAL
                    self.remind()
                count = deliver_pending()
                mails = deliver_emails()  # NOTIF-01.5: the notification e-mail outbox shares this worker
                if count or mails:
                    self.stdout.write(f"{count} Mitteilungen und {mails} E-Mails versendet.")
                if not options["loop"]:
                    return
                time.sleep(15)
        except KeyboardInterrupt:
            return
