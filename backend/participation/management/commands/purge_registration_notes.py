from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from notifications.models import ReminderDispatch
from participation.calendar_feed import expired
from participation.models import DepartmentCalendar, Registration, StaffResponse

RETENTION_DAYS = 90


class Command(BaseCommand):
    help = (
        "Kurztexte zu Ab- und Absagen sowie Versandvermerke von Erinnerungen 90 Tage nach dem Dienst löschen "
        "(PART-01.4, D4, #57), dazu abgelaufene Kalender-Abos; täglich."
    )

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="Nur zählen, nichts löschen.")

    def handle(self, *args, dry_run=False, **options):
        cutoff = timezone.localdate() - timedelta(days=RETENTION_DAYS)
        notes = [
            model.objects.exclude(reason_note="").filter(session__date__lt=cutoff)
            for model in (Registration, StaffResponse)
        ]
        reminders = ReminderDispatch.objects.filter(session__date__lt=cutoff)
        subscriptions = [expired(), expired(model=DepartmentCalendar)]
        if dry_run:
            counts = (
                sum(queryset.count() for queryset in notes),
                reminders.count(),
                sum(queryset.count() for queryset in subscriptions),
            )
        else:
            counts = (
                sum(queryset.update(reason_note="") for queryset in notes),
                reminders.delete()[0],
                sum(queryset.delete()[0] for queryset in subscriptions),
            )
        verb = "Würden gelöscht" if dry_run else "Gelöscht"
        self.stdout.write(
            f"{verb}: {counts[0]} Kurztexte und {counts[1]} Erinnerungsvermerke (Dienste vor dem {cutoff:%d.%m.%Y}), "
            f"{counts[2]} abgelaufene Kalender-Abos."
        )
