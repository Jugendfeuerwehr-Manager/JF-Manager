from django.core.management.base import BaseCommand

from external_sync.models import SyncJob
from external_sync.mpf.enrollment import create_enrollment_token


class Command(BaseCommand):
    help = "Legt (falls nötig) einen MPF-Sync-Job an und gibt einen Einmal-Kopplungscode für den Connector aus."

    def add_arguments(self, parser):
        parser.add_argument("--name", default="MPF", help="Name des Sync-Jobs")

    def handle(self, *args, **options):
        job, created = SyncJob.objects.get_or_create(
            provider=SyncJob.Provider.MPF,
            name=options["name"],
            defaults={"scope": SyncJob.Scope.ORGANIZATION, "run_mode": SyncJob.RunMode.MANUAL},
        )
        token, record = create_enrollment_token(job)
        self.stdout.write(f"Job {job.pk} ({'neu angelegt' if created else 'vorhanden'})")
        self.stdout.write(f"Kopplungscode (gültig bis {record.expires_at:%d.%m.%Y %H:%M}): {token}")
