"""Access and erasure for people who took part in operations; reports stay complete for ten years."""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APIClient

from members.models import Member
from operations.crew import people_count, person_name
from operations.models import Briefing, BriefingParticipant, OperationPerson, OperationReport
from operations.tests.base import OperationTestCase
from privacy.services.erasure import anonymize_member
from privacy.services.retention import purge_personal_data
from privacy.services.subject_access import member_data


class OperationPrivacyTests(OperationTestCase):
    def setUp(self):
        super().setUp()
        self.person = self.section(self.anna, respiratory_minutes=20)

    def section(self, member, **extra):
        return OperationPerson.objects.create(operation=self.operation, member=member, vehicle=self.hlf, **extra)

    def test_subject_access_names_operations_and_briefings(self):
        briefing = Briefing.objects.create(department=self.mitte, title="Drehleiter", starts_at=self.operation.alarm_at)
        BriefingParticipant.objects.create(briefing=briefing, member=self.anna, answer="yes")
        data = member_data(self.anna)
        self.assertEqual([row["respiratory_minutes"] for row in data["einsaetze"]], [20])
        self.assertEqual([row["answer"] for row in data["einweisungen"]], ["yes"])

    def test_the_name_stays_in_the_report_when_the_member_is_anonymized(self):
        second = self.section(self.anna)
        twin = self.member("Anna", self.mitte)
        other = self.section(twin)
        anonymize_member(self.anna)
        anonymize_member(twin)
        for row in (self.person, second, other):
            row.refresh_from_db()
        self.assertIsNone(self.person.member)
        self.assertEqual([person_name(row) for row in (self.person, second)], ["Anna Test"] * 2)
        self.assertEqual(person_name(other), "Anna Test (2)")
        self.assertEqual(people_count(self.operation), 2)
        names = [row["member_name"] for row in self.leadership().get(self.url).json()["people"]]
        self.assertEqual(sorted(names), ["Anna Test", "Anna Test", "Anna Test (2)"])

    def test_a_deleted_member_leaves_the_name_in_the_report(self):
        client = APIClient()
        client.force_authenticate(get_user_model().objects.create_superuser("synthetic-erase", password="x"))
        self.assertEqual(client.delete(f"/api/v1/members/{self.anna.pk}/").status_code, 204)
        self.assertFalse(Member.objects.filter(pk=self.anna.pk).exists())
        self.person.refresh_from_db()
        self.assertEqual(person_name(self.person), "Anna Test")

    def test_the_tablet_keeps_sections_of_former_members(self):
        anonymize_member(self.anna)
        client = self.client_for("miriam", "view_operation", "write_vehicle_report")
        url = f"{self.url}vehicles/{self.line.pk}/report/"
        response = client.put(
            url, {"crew": [{"seat": "driver", "member": self.ben.pk}], "respiratory": []}, format="json"
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual({row["member_name"] for row in response.json()["people"]}, {"Anna Test", "Ben Test"})
        self.person.refresh_from_db()
        self.assertEqual(self.person.respiratory_minutes, 20)

    def test_names_of_former_members_go_after_ten_years(self):
        self.section(self.ben)
        for member in (self.anna, self.ben):
            anonymize_member(member)
        purge_personal_data()
        self.assertEqual(self.names(), {"Anna Test", "Ben Test"})
        type(self.operation).objects.update(alarm_at=timezone.now() - timedelta(days=3700))
        purge_personal_data()
        self.assertEqual(self.names(), {"Ehemaliges Mitglied 1", "Ehemaliges Mitglied 2"})
        self.assertEqual(people_count(self.operation), 2)
        counts = {result.name: result.count for result in purge_personal_data()}
        self.assertEqual(counts["operation_name_days"], 0)

    def names(self):
        return {person_name(person) for person in self.operation.people.all()}

    def test_members_keep_their_name_in_old_reports(self):
        type(self.operation).objects.update(alarm_at=timezone.now() - timedelta(days=3700))
        purge_personal_data()
        self.assertEqual(self.names(), {"Anna Test"})

    def test_a_documented_operation_is_not_deleted(self):
        client = self.client_for("chef", "view_operation", "delete_operation")
        report = OperationReport.objects.create(
            operation=self.operation, kind="vehicle", vehicle=self.line, status=OperationReport.Status.SUBMITTED
        )
        self.assertEqual(client.delete(self.url).status_code, 400)
        report.delete()
        self.assertEqual(client.delete(self.url).status_code, 204)
