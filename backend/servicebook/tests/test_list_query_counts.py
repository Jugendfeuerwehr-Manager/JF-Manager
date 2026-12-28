"""Lists must not ask the database once per row; answers have to stay the same."""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from dynamic_preferences.registries import global_preferences_registry
from rest_framework.test import APIClient

from members.models import Member, MemberList, MemberListEntry
from servicebook.models import Attendance, Service
from servicebook.selectors import attendance_alert_member_ids, get_attandance_alert_by_member
from training.models import TrainingSession


class ListQueryCountTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_superuser("chef", "chef@example.com", "x")
        cls.now = timezone.now()
        cls.services = [
            Service.objects.create(start=cls.now - timedelta(days=day), end=cls.now - timedelta(days=day - 1))
            for day in range(1, 16)
        ]

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def member(self, name, states, services=None):
        """``states`` from the newest service to the oldest."""
        member = Member.objects.create(name=name, lastname="Test")
        for service, state in zip(services or self.services, states, strict=False):
            Attendance.objects.create(person=member, service=service, state=state)
        return member

    def queries(self, url):
        self.client.get(url)  # fills the preference cache
        with CaptureQueriesContext(connection) as context:
            response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        return len(context), response.data["results"]

    def test_alert_matches_the_single_check(self):
        preferences = global_preferences_registry.manager()
        preferences["members__alert_threshold"] = 5
        preferences["members__alert_threshold_last_entries"] = 10
        hidden = [
            Service.objects.create(start=self.now, end=self.now + timedelta(hours=1), restricted=True) for _ in range(6)
        ]
        members = [
            self.member("Oft", "FFEFEAAAAA"),
            self.member("Selten", "FFEFAAAAAA"),
            # Older absences than the last ten entries do not count.
            self.member("Früher", "AAAAAAFFFFFF"),
            self.member("Vertraulich", "FFFFFF", hidden),
            self.member("Neu", ""),
        ]
        expected = {member.pk for member in members if get_attandance_alert_by_member(member)}
        self.assertEqual(expected, {members[0].pk})
        self.assertEqual(attendance_alert_member_ids([member.pk for member in members]), expected)

        _, rows = self.queries("/api/v1/members/?limit=100")
        self.assertEqual({row["id"] for row in rows if row["has_alert"]}, expected)

    def test_member_list_shows_alerts(self):
        alerted = self.member("Oft", "FFFFFF")
        other = self.member("Da", "AAAAAA")
        member_list = MemberList.objects.create(name="Zeltlager")
        for member in (alerted, other):
            MemberListEntry.objects.create(member_list=member_list, member=member)
        response = self.client.get(f"/api/v1/member-lists/{member_list.pk}/")
        self.assertEqual(response.status_code, 200)
        alerts = {entry["member"]["id"]: entry["member"]["has_alert"] for entry in response.data["entries"]}
        self.assertEqual(alerts, {alerted.pk: True, other.pk: False})

    def test_members_need_the_same_queries_for_more_rows(self):
        self.member("Eins", "AF")
        few, _ = self.queries("/api/v1/members/?limit=100")
        for number in range(5):
            self.member(f"Weiteres {number}", "AF")
        many, rows = self.queries("/api/v1/members/?limit=100")
        self.assertEqual(len(rows), 6)
        self.assertEqual(many, few)

    def test_services_need_the_same_queries_for_more_rows(self):
        self.member("Eins", "AEF")
        few, _ = self.queries("/api/v1/servicebook/services/?limit=2&ordering=-start")
        many, rows = self.queries("/api/v1/servicebook/services/?limit=15&ordering=-start")
        self.assertEqual(len(rows), 15)
        self.assertEqual(many, few)
        self.assertEqual(
            [dict(row["attendance_summary"]) for row in rows[:4]],
            [
                {"present": 1, "excused": 0, "absent": 0, "total": 1},
                {"present": 0, "excused": 1, "absent": 0, "total": 1},
                {"present": 0, "excused": 0, "absent": 1, "total": 1},
                {"present": 0, "excused": 0, "absent": 0, "total": 0},
            ],
        )

    def test_past_sessions_need_the_same_queries_for_more_rows(self):
        def session(service):
            planned = TrainingSession.objects.create(
                title="Übung", date=service.start.date(), start_time="18:00", end_time="20:00"
            )
            Service.objects.filter(pk=service.pk).update(training_session=planned)

        session(self.services[0])
        few, _ = self.queries("/api/v1/training/sessions/?limit=100")
        for service in self.services[1:6]:
            session(service)
        many, rows = self.queries("/api/v1/training/sessions/?limit=100")
        self.assertEqual(len(rows), 6)
        self.assertTrue(all(row["requires_service_confirmation"] for row in rows))
        self.assertEqual(many, few)
