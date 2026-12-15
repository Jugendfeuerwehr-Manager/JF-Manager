"""
#66: members statistics and the dashboard member tile count current members only.

Former members stay in the list (marked as left), but neither a past leave date, a left or
transferred stage without a date, nor an anonymized row may count. Fictional data only.
"""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group as AuthGroup
from django.contrib.auth.models import Permission
from django.utils import timezone
from rest_framework.test import APITestCase

from departments.models import Department, UserDepartmentRole
from members.models import Member, Status

STATISTICS_URL = "/api/v1/members/statistics/"
DASHBOARD_URL = "/api/v1/dashboard/summary/"


class CurrentMemberCountTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        today = timezone.localdate()
        cls.department_a = Department.objects.create(name="A", code="stats-a")
        cls.department_b = Department.objects.create(name="B", code="stats-b")
        active = Status.objects.create(name="Aktiv", category=Status.Category.ACTIVE)
        gone = Status.objects.create(name="Ehemalig", category=Status.Category.LEFT)
        transferred = Status.objects.create(name="Übergetreten", category=Status.Category.TRANSFERRED)

        def member(name, department=None, **fields):
            created = Member.objects.create(name=name, lastname="Stats", **fields)
            created.departments.add(department or cls.department_a)
            return created

        # Counted: no leave, no status, leaving later, leaving today (still a member today).
        member("Aktiv", status=active, gender="female", canSwimm=True)
        member("Ohne Status", gender="male")
        member("Geht später", status=active, gender="male", left_at=today + timedelta(days=30))
        member("Geht heute", status=active, gender="male", left_at=today)
        # Not counted: left in the past, left/transferred stage without date, anonymized.
        member("Ausgetreten", status=gone, gender="female", canSwimm=True, left_at=today - timedelta(days=1))
        member("Austritt ohne Status", gender="female", left_at=today - timedelta(days=400))
        member("Ehemalig ohne Datum", status=gone, gender="female")
        member("Übergetreten", status=transferred, gender="diverse")
        member("Anonym", gender="female", left_at=today - timedelta(days=800), anonymized_at=timezone.now())
        # Other department: never counted for a department A reader.
        member("Fremd", department=cls.department_b, status=active, gender="female")

        cls.reader = get_user_model().objects.create_user(username="stats-reader", password="test-only-password")
        reader_group = AuthGroup.objects.create(name="Stats reader A")
        reader_group.permissions.add(Permission.objects.get(content_type__app_label="members", codename="view_member"))
        UserDepartmentRole.objects.create(user=cls.reader, department=cls.department_a).groups.add(reader_group)

        cls.no_right = get_user_model().objects.create_user(username="stats-none", password="test-only-password")
        UserDepartmentRole.objects.create(user=cls.no_right, department=cls.department_a)

    def test_statistics_require_login(self):
        self.assertIn(self.client.get(STATISTICS_URL).status_code, (401, 403))

    def test_statistics_require_view_right(self):
        self.client.force_authenticate(self.no_right)
        self.assertEqual(self.client.get(STATISTICS_URL).status_code, 403)

    def test_statistics_count_current_members_of_own_department_only(self):
        self.client.force_authenticate(self.reader)
        response = self.client.get(STATISTICS_URL)

        self.assertEqual(response.status_code, 200)
        data = response.data
        self.assertEqual(data["total"], 4)
        self.assertEqual(data["gender"], {"male": 3, "female": 1, "diverse": 0, "unknown": 0})
        self.assertEqual(data["can_swim"], 1)
        by_status = {entry["name"]: entry["count"] for entry in data["by_status"]}
        self.assertEqual(by_status, {"Aktiv": 3, "Kein Status": 1})

    def test_statistics_refuse_foreign_department(self):
        self.client.force_authenticate(self.reader)
        response = self.client.get(STATISTICS_URL, {"department": self.department_b.pk})
        self.assertEqual(response.status_code, 403)

    def test_dashboard_tile_counts_current_members_like_statistics(self):
        self.client.force_authenticate(self.reader)
        self.assertEqual(self.client.get(DASHBOARD_URL).data["members"], {"total": 4})

    def test_list_still_shows_former_members(self):
        self.client.force_authenticate(self.reader)
        names = {row["name"] for row in self.client.get("/api/v1/members/", {"limit": 50}).data["results"]}
        self.assertIn("Ausgetreten", names)
        self.assertNotIn("Anonym", names)
