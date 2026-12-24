"""Group policy per department (issue #76): service and API. Fictional data."""

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase
from rest_framework.test import APITestCase

from departments.models import Department
from members.models import Group, GroupPolicy, Member
from members.services import group_policies as service
from membership.tests.test_lifecycle import role

User = get_user_model()
URL = "/api/v1/group-policies/"


def member(name, *departments, groups=()):
    row = Member.objects.create(name=name, lastname="Muster")
    row.departments.add(*departments)
    row.groups.add(*groups)
    return row


class GroupPolicyServiceTests(TestCase):
    def setUp(self):
        self.mitte = Department.objects.create(name="Mitte", code="ps-mitte")
        self.nord = Department.objects.create(name="Nord", code="ps-nord")
        self.dienst = Group.objects.create(name="Dienstbetrieb", department=self.mitte)
        self.spange = Group.objects.create(name="Leistungsspange", department=self.mitte)

    def test_creates_the_row_and_counts_versions(self):
        service.set_policy(department=self.mitte, allow_multiple=True, version=0, user=None)
        row = GroupPolicy.objects.get(department=self.mitte)
        self.assertTrue(row.allow_multiple_groups)
        service.set_policy(department=self.mitte, allow_multiple=False, version=row.version, user=None)
        row.refresh_from_db()
        self.assertEqual((row.allow_multiple_groups, row.version), (False, 2))

    def test_stale_version_is_refused(self):
        GroupPolicy.objects.create(department=self.mitte, allow_multiple_groups=True, version=3)
        with self.assertRaises(service.StalePolicy):
            service.set_policy(department=self.mitte, allow_multiple=False, version=2, user=None)

    def test_switching_off_with_members_in_several_groups_is_refused(self):
        GroupPolicy.objects.create(department=self.mitte, allow_multiple_groups=True)
        mia = member("Mia", self.mitte, groups=[self.dienst, self.spange])
        with self.assertRaises(service.MultipleGroupsInUse) as caught:
            service.set_policy(department=self.mitte, allow_multiple=False, version=1, user=None)
        self.assertEqual(list(caught.exception.members), [mia])
        self.assertTrue(GroupPolicy.objects.get(department=self.mitte).allow_multiple_groups)

    def test_back_to_organisation_checks_the_inherited_value(self):
        GroupPolicy.objects.create(department=self.mitte, allow_multiple_groups=True)
        member("Mia", self.mitte, groups=[self.dienst, self.spange])
        with self.assertRaises(service.MultipleGroupsInUse):
            service.set_policy(department=self.mitte, allow_multiple=None, version=1, user=None)
        GroupPolicy.objects.create(department=None, allow_multiple_groups=True)
        service.set_policy(department=self.mitte, allow_multiple=None, version=1, user=None)
        self.assertFalse(GroupPolicy.objects.filter(department=self.mitte).exists())

    def test_organisation_off_checks_inheriting_departments_only(self):
        GroupPolicy.objects.create(department=None, allow_multiple_groups=True)
        member("Mia", self.mitte, groups=[self.dienst, self.spange])
        with self.assertRaises(service.MultipleGroupsInUse):
            service.set_policy(department=None, allow_multiple=False, version=1, user=None)
        GroupPolicy.objects.create(department=self.mitte, allow_multiple_groups=True)
        service.set_policy(department=None, allow_multiple=False, version=1, user=None)
        self.assertFalse(GroupPolicy.objects.get(department__isnull=True).allow_multiple_groups)


class GroupPolicyApiTests(APITestCase):
    def setUp(self):
        self.mitte = Department.objects.create(name="Mitte", code="pa-mitte")
        self.nord = Department.objects.create(name="Nord", code="pa-nord")
        self.dienst = Group.objects.create(name="Dienstbetrieb", department=self.mitte)
        self.spange = Group.objects.create(name="Leistungsspange", department=self.mitte)

    def user(self, name, department, *codenames):
        user = User.objects.create_user(name, password="x")
        role(user, department, *codenames)
        return user

    def group_editor(self, department=None, *extra):
        department = department or self.mitte
        return self.user(f"gruppen-{department.code}", department, "view_group", "change_group", *extra)

    def org_admin(self):
        user = User.objects.create_user("org", password="x")
        user.user_permissions.add(
            *Permission.objects.filter(
                codename__in=["can_access_all_departments", "view_group", "change_group", "view_member"]
            )
        )
        return user

    def put(self, target, value, version=0):
        return self.client.put(f"{URL}{target}/", {"allow_multiple_groups": value, "version": version}, format="json")

    def test_anonymous_is_rejected(self):
        self.assertIn(self.client.get(URL).status_code, (401, 403))
        self.assertIn(self.put(self.mitte.pk, True).status_code, (401, 403))

    def test_without_group_rights_nothing_is_shown_or_changed(self):
        self.client.force_authenticate(self.user("leser", self.mitte, "view_member"))
        self.assertEqual(self.client.get(URL).status_code, 403)
        self.assertEqual(self.put(self.mitte.pk, True).status_code, 403)
        self.assertFalse(GroupPolicy.objects.exists())

    def test_viewer_sees_rows_read_only(self):
        self.client.force_authenticate(self.user("sicht", self.mitte, "view_group"))
        data = self.client.get(URL).json()
        self.assertEqual([row["id"] for row in data["departments"]], [self.mitte.pk])
        self.assertFalse(data["departments"][0]["editable"])
        self.assertFalse(data["organization"]["editable"])
        self.assertEqual(self.put(self.mitte.pk, True).status_code, 403)

    def test_foreign_department_is_refused(self):
        self.client.force_authenticate(self.group_editor(self.nord))
        self.assertEqual(self.put(self.mitte.pk, True).status_code, 403)
        self.assertFalse(GroupPolicy.objects.exists())

    def test_department_editor_changes_own_department_but_not_the_organisation(self):
        self.client.force_authenticate(self.group_editor())
        self.assertEqual(self.put(self.mitte.pk, True).status_code, 204)
        self.assertTrue(GroupPolicy.objects.get(department=self.mitte).allow_multiple_groups)
        self.assertEqual(self.put("org", True).status_code, 403)
        row = self.client.get(URL).json()["departments"][0]
        self.assertEqual((row["value"], row["effective"], row["editable"], row["version"]), (True, True, True, 1))

    def test_organisation_row_needs_organisation_scope_and_a_value(self):
        self.client.force_authenticate(self.org_admin())
        self.assertEqual(self.put("org", None).status_code, 400)
        self.assertEqual(self.put("org", True).status_code, 204)
        data = self.client.get(URL).json()
        self.assertTrue(data["organization"]["effective"])
        self.assertEqual({row["effective"] for row in data["departments"]}, {True})
        self.assertEqual({row["value"] for row in data["departments"]}, {None})

    def test_stale_version_answers_409(self):
        GroupPolicy.objects.create(department=self.mitte, allow_multiple_groups=True, version=4)
        self.client.force_authenticate(self.group_editor())
        response = self.put(self.mitte.pk, False, version=3)
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["code"], "stale")

    def test_conflict_lists_members_with_their_groups(self):
        GroupPolicy.objects.create(department=self.mitte, allow_multiple_groups=True)
        mia = member("Mia", self.mitte, groups=[self.dienst, self.spange])
        self.client.force_authenticate(self.group_editor(self.mitte, "view_member"))
        self.assertEqual(self.client.get(URL).json()["departments"][0]["members_in_several_groups"], 1)
        response = self.put(self.mitte.pk, False, version=1)
        self.assertEqual(response.status_code, 409)
        body = response.json()
        self.assertEqual(body["code"], "multiple_groups_in_use")
        self.assertEqual(body["count"], 1)
        self.assertEqual(
            body["members"], [{"id": mia.pk, "full_name": "Mia Muster", "groups": ["Dienstbetrieb", "Leistungsspange"]}]
        )

    def test_conflict_without_member_right_shows_only_the_count(self):
        GroupPolicy.objects.create(department=self.mitte, allow_multiple_groups=True)
        member("Mia", self.mitte, groups=[self.dienst, self.spange])
        self.client.force_authenticate(self.group_editor())
        body = self.put(self.mitte.pk, False, version=1).json()
        self.assertEqual((body["count"], body["members"], body["hidden_count"]), (1, [], 1))

    def test_groups_report_whether_several_are_allowed(self):
        GroupPolicy.objects.create(department=self.mitte, allow_multiple_groups=True)
        nord_group = Group.objects.create(name="Gruppe Nord", department=self.nord)
        self.client.force_authenticate(self.org_admin())
        rows = {row["id"]: row["allows_multiple"] for row in self.client.get("/api/v1/groups/").json()["results"]}
        self.assertTrue(rows[self.dienst.pk])
        self.assertFalse(rows[nord_group.pk])
