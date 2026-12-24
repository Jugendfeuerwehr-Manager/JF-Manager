"""Access and erasure for people who took part in operations."""

from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from members.models import Member
from operations.models import Briefing, BriefingParticipant, OperationPerson
from operations.tests.base import OperationTestCase
from privacy.services.erasure import anonymize_member
from privacy.services.subject_access import member_data


class OperationPrivacyTests(OperationTestCase):
    def setUp(self):
        super().setUp()
        self.person = OperationPerson.objects.create(operation=self.operation, member=self.anna, respiratory_minutes=20)

    def test_subject_access_names_operations_and_briefings(self):
        briefing = Briefing.objects.create(department=self.mitte, title="Drehleiter", starts_at=self.operation.alarm_at)
        BriefingParticipant.objects.create(briefing=briefing, member=self.anna, answer="yes")
        data = member_data(self.anna)
        self.assertEqual([row["respiratory_minutes"] for row in data["einsaetze"]], [20])
        self.assertEqual([row["answer"] for row in data["einweisungen"]], ["yes"])

    def test_a_person_in_an_operation_is_anonymized_instead_of_deleted(self):
        client = APIClient()
        client.force_authenticate(get_user_model().objects.create_superuser("synthetic-erase", password="x"))
        for response in (
            client.delete(f"/api/v1/members/{self.anna.pk}/"),
            client.post(f"/api/v1/members/{self.anna.pk}/delete-with-strategy/", {"strategy": "unlink"}, format="json"),
        ):
            self.assertEqual(response.status_code, 409, response.content)
            self.assertIn("Einsatzberichten", response.json()["detail"])
        self.assertTrue(Member.objects.filter(pk=self.anna.pk).exists())
        anonymize_member(self.anna)
        self.person.refresh_from_db()
        self.assertNotIn("Anna", str(self.person.member))
