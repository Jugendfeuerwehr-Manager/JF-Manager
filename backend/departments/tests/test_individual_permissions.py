from io import StringIO

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.core.management import call_command
from rest_framework.test import APITestCase

from departments.mixins import DepartmentScopeViewSetMixin
from departments.models import Department, PersonalPermissionSet, RoleGrant, RoleTemplate, UserDepartmentRole

URL = "/api/v1/role-assignments/individual/"


def perm(name):
    app_label, codename = name.split(".")
    return Permission.objects.get(content_type__app_label=app_label, codename=codename)


def right_in(user, name, department):
    user = get_user_model().objects.get(pk=user.pk)
    return DepartmentScopeViewSetMixin()._has_right_in_department(user, name, department.pk)


class IndividualPermissionTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_role_templates", stdout=StringIO())
        User = get_user_model()
        cls.admin = User.objects.create_superuser(username="ind-admin", password="test-only")
        cls.role_admin = User.objects.create_user(username="ind-role-admin")
        cls.role_admin.user_permissions.add(perm("departments.can_assign_roles"), perm("members.view_member"))
        cls.leader = User.objects.create_user(username="ind-leader")
        cls.person = User.objects.create_user(username="ind-person")
        cls.north = Department.objects.create(name="Nord", code="ind-north")
        cls.south = Department.objects.create(name="Süd", code="ind-south")
        UserDepartmentRole.objects.create(user=cls.leader, department=cls.north).groups.add(
            RoleTemplate.objects.get(key="department_youth_director").group
        )
        UserDepartmentRole.objects.create(user=cls.person, department=cls.north)
        UserDepartmentRole.objects.create(user=cls.person, department=cls.south)

    def post(self, permissions, department=None, user=None):
        return self.client.post(
            URL,
            {
                "user_id": (user or self.person).pk,
                "department_id": department.pk if department else None,
                "permissions": permissions,
            },
            format="json",
        )

    def test_anonymous_is_refused(self):
        self.assertIn(self.client.get(URL, {"user": self.person.pk}).status_code, (401, 403))
        self.assertIn(self.post(["members.view_member"], self.north).status_code, (401, 403))

    def test_department_leader_without_role_administration_is_refused(self):
        self.client.force_authenticate(self.leader)
        self.assertEqual(self.client.get(URL, {"user": self.person.pk}).status_code, 403)
        self.assertEqual(self.post(["members.view_member"], self.north).status_code, 403)
        self.assertFalse(PersonalPermissionSet.objects.exists())

    def test_options_explain_what_each_role_allows(self):
        self.client.force_authenticate(self.admin)
        response = self.client.get("/api/v1/role-assignments/options/")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["individual_allowed"])
        supervisor = next(role for role in response.data["roles"] if role["name"] == "Betreuer")
        self.assertIn("servicebook.change_attendance", supervisor["permissions"])

    def test_department_right_applies_only_in_that_department(self):
        self.client.force_authenticate(self.admin)
        response = self.post(["members.view_member", "members.view_member_health"], self.north)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.data["departments"][str(self.north.pk)], ["members.view_member", "members.view_member_health"]
        )
        self.assertTrue(right_in(self.person, "members.view_member_health", self.north))
        self.assertFalse(right_in(self.person, "members.view_member_health", self.south))
        self.assertFalse(get_user_model().objects.get(pk=self.person.pk).has_perm("members.view_member_health"))

    def test_removing_all_department_rights_drops_the_private_group(self):
        self.client.force_authenticate(self.admin)
        self.post(["members.view_member"], self.north)
        group_id = PersonalPermissionSet.objects.get().group_id
        self.assertEqual(self.post([], self.north).status_code, 200)
        self.assertFalse(PersonalPermissionSet.objects.exists())
        self.assertFalse(Group.objects.filter(pk=group_id).exists())
        self.assertFalse(right_in(self.person, "members.view_member", self.north))
        self.assertTrue(UserDepartmentRole.objects.filter(user=self.person, department=self.north).exists())

    def test_organization_rights_use_user_permissions(self):
        self.client.force_authenticate(self.admin)
        response = self.post(["inventory.view_item"])
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["organization"], ["inventory.view_item"])
        self.assertTrue(get_user_model().objects.get(pk=self.person.pk).has_perm("inventory.view_item"))

    def test_organization_scope_cannot_be_given_per_department(self):
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.post(["departments.can_access_all_departments"], self.north).status_code, 400)

    def test_role_assignment_keeps_individual_rights(self):
        self.client.force_authenticate(self.admin)
        self.post(["members.view_member_health"], self.north)
        role = RoleTemplate.objects.get(key="supervisor")
        data = {"user_id": self.person.pk, "department_id": self.north.pk, "template_id": role.pk, "operation": "add"}
        preview = self.client.post("/api/v1/role-assignments/preview/", data, format="json")
        applied = self.client.post(
            "/api/v1/role-assignments/apply/", {**data, "fingerprint": preview.data["fingerprint"]}, format="json"
        )
        self.assertEqual(applied.status_code, 200)
        self.assertTrue(right_in(self.person, "members.view_member_health", self.north))
        self.assertFalse(RoleGrant.objects.filter(group=PersonalPermissionSet.objects.get().group).exists())
        kinds = {(row["kind"], row["role"]) for row in applied.data["roles"] if row["department_id"] == self.north.pk}
        self.assertIn(("individual", "Einzelrechte"), kinds)
        self.assertIn(("role", role.name), kinds)

    def test_role_administrator_passes_on_only_own_non_administrative_rights(self):
        self.client.force_authenticate(self.role_admin)
        self.assertEqual(self.post(["members.view_member"], self.north).status_code, 200)
        self.assertEqual(self.post(["members.view_member", "inventory.view_item"], self.north).status_code, 403)
        self.assertEqual(self.post(["departments.can_assign_roles"]).status_code, 403)

    def test_own_account_and_unknown_rights_are_refused(self):
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.post(["members.view_member"], self.north, user=self.admin).status_code, 403)
        self.assertEqual(self.post(["members.does_not_exist"], self.north).status_code, 400)

    def test_inactive_department_is_refused(self):
        self.client.force_authenticate(self.admin)
        closed = Department.objects.create(name="Alt", code="ind-closed", is_active=False)
        self.assertEqual(self.post(["members.view_member"], closed).status_code, 400)

    def test_removing_the_account_removes_the_private_group(self):
        self.client.force_authenticate(self.admin)
        self.post(["members.view_member"], self.north)
        group_id = PersonalPermissionSet.objects.get().group_id
        get_user_model().objects.get(pk=self.person.pk).delete()
        self.assertFalse(Group.objects.filter(pk=group_id).exists())


class PermissionCatalogTests(APITestCase):
    URL = "/api/v1/permission-catalog/"

    @classmethod
    def setUpTestData(cls):
        call_command("seed_role_templates", stdout=StringIO())
        User = get_user_model()
        cls.editor = User.objects.create_user(username="cat-editor")
        cls.editor.user_permissions.add(perm("departments.view_roletemplate"))
        cls.plain = User.objects.create_user(username="cat-plain")

    def test_anonymous_is_refused_and_any_signed_in_person_may_read(self):
        self.assertIn(self.client.get(self.URL).status_code, (401, 403))
        self.client.force_authenticate(self.plain)
        response = self.client.get(self.URL)
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("cat-plain", str(response.data))

    def test_catalog_explains_every_permission(self):
        self.client.force_authenticate(self.editor)
        response = self.client.get(self.URL)
        self.assertEqual(response.status_code, 200)
        rights = {
            right["name"]: right
            for area in response.data["areas"]
            for entry in area["objects"]
            for right in entry["rights"]
        }
        self.assertEqual(len(rights), Permission.objects.count())
        health = rights["members.view_member_health"]
        self.assertTrue(health["sensitive"])
        self.assertEqual(health["needs"], ["members.view_member"])
        self.assertTrue(all(right["allows"] for right in rights.values()))
        self.assertEqual(rights["members.change_member"]["needs"], ["members.view_member"])
        areas = {area["key"]: area for area in response.data["areas"]}
        self.assertIn("members.member", [entry["key"] for entry in areas["members"]["objects"]])
        self.assertTrue(areas["technical"]["technical"])
