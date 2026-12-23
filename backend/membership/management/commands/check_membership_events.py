"""Show (and on request repair) movements that department changes logged wrongly in older versions."""

from django.core.management.base import BaseCommand

from membership.services import event_check


class Command(BaseCommand):
    help = "Prüft den Mitgliedschaftsverlauf auf falsche Zu- und Abgänge; korrigiert nur mit --fix."

    def add_arguments(self, parser):
        parser.add_argument("--fix", action="store_true", help="Die angezeigten Einträge korrigieren.")

    def handle(self, *args, fix=False, **options):
        findings = event_check.check()
        for finding in findings:
            event = finding.event
            self.stdout.write(
                f"Mitglied #{event.member_id} · {event.department or 'ohne Abteilung'} · {event} · {finding.message}"
            )
        if not findings:
            self.stdout.write("Keine falschen Einträge gefunden.")
            return
        if not fix:
            self.stdout.write(f"{len(findings)} Einträge zu korrigieren. Nichts geändert; mit --fix korrigieren.")
            return
        event_check.repair(findings)
        self.stdout.write(f"{len(findings)} Einträge korrigiert.")
