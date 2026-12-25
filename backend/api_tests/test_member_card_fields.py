"""Issue #70: fields on the phone cards per organisation and department. Fictional data."""

from importlib import import_module
from io import StringIO

from django.apps import apps
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APITestCase

from departments.models import Department, RoleTemplate, UserDepartmentRole
from departments.role_catalog import ROLE_SPECS
from members.models import MemberCardFields, MemberFieldDefinition
from qualifications.models import QualificationType

URL = "/api/v1/member-card-fields/"
READ, MANAGE = "view_member", "manage_member_table"
User = get_user_model()


class MemberCardFieldsTests(APITestCase):
    def setUp(self):
        self.mitte = Department.objects.create(name="Mitte", code="cf-mitte")
        self.nord = Department.objects.create(name="Nord", code="cf-nord")
        self.admin = User.objects.create_superuser("org", password="x")
        self.client.force_authenticate(self.admin)

    def login(self, name, *rights):
        user = User.objects.create_user(name, password="x")
        group = Group.objects.create(name=name)
        group.permissions.set(Permission.objects.filter(content_type__app_label="members", codename__in=rights))
        UserDepartmentRole.objects.create(user=user, department=self.mitte).groups.add(group)
        self.client.force_authenticate(user)

    def put(self, target, fields, version=0):
        target = target if target == "org" else target.pk
        return self.client.put(f"{URL}{target}/", {"fields": fields, "version": version}, format="json")

    def effective(self):
        data = self.client.get(URL).json()
        rows = {row["name"]: row["effective"] for row in data["departments"]}
        return data["organization"]["effective"], rows

    def test_departments_follow_the_organisation_until_they_choose(self):
        self.assertEqual(self.effective(), (["age", "group"], {"Mitte": ["age", "group"], "Nord": ["age", "group"]}))
        self.assertEqual(self.put("org", ["group"]).status_code, 204)
        self.assertEqual(self.put(self.nord, ["age", "mobile"]).status_code, 204)
        self.assertEqual(self.effective(), (["group"], {"Mitte": ["group"], "Nord": ["age", "mobile"]}))
        self.assertEqual(self.put(self.nord, None, version=1).status_code, 204)
        self.assertEqual(self.effective()[1]["Nord"], ["group"])

    def test_only_existing_fields_and_at_most_two(self):
        kind = QualificationType.objects.create(name="Erste Hilfe")
        MemberFieldDefinition.objects.create(key="shirt", label="Shirt", field_type="text", department=self.mitte)
        for fields in ([], ["age", "group", "city"], ["age", "age"], ["notes"], ["qualification.999"], ["extra.x"]):
            self.assertEqual(self.put("org", fields).status_code, 400, fields)
        self.assertEqual(self.put("org", None).status_code, 400)
        self.assertEqual(self.put("org", ["extra.shirt"]).status_code, 400)
        self.assertEqual(self.put(self.nord, ["extra.shirt"]).status_code, 400)
        self.assertEqual(self.put(self.mitte, ["extra.shirt", f"qualification.{kind.pk}"]).status_code, 204)

    def test_a_stale_version_is_refused(self):
        self.put(self.mitte, ["age"])
        self.assertEqual(self.put(self.mitte, ["group"]).status_code, 409)
        self.assertEqual(self.put(self.mitte, ["group"], version=1).status_code, 204)

    def test_rights_per_department(self):
        self.login("jugendwart", READ, MANAGE)
        data = self.client.get(URL).json()
        self.assertEqual([(row["name"], row["editable"]) for row in data["departments"]], [("Mitte", True)])
        self.assertFalse(data["organization"]["editable"])
        self.assertEqual(self.put(self.mitte, ["age"]).status_code, 204)
        self.assertEqual(self.put(self.nord, ["age"]).status_code, 403)
        self.assertEqual(self.put("org", ["age"]).status_code, 403)

    def test_readers_see_but_do_not_change(self):
        self.login("betreuer", READ)
        self.assertEqual(self.client.get(URL).status_code, 200)
        self.assertEqual(self.put(self.mitte, ["age"]).status_code, 403)
        self.login("ohne")
        self.assertEqual(self.client.get(URL).status_code, 403)
        self.client.force_authenticate(None)
        self.assertIn(self.client.get(URL).status_code, (401, 403))
        self.assertIn(self.put(self.mitte, ["age"]).status_code, (401, 403))
        self.assertFalse(MemberCardFields.objects.exists())


class MemberTableRightTests(TestCase):
    def test_standard_roles_start_with_the_department_youth_director(self):
        holders = {spec.key for spec in ROLE_SPECS if "members.manage_member_table" in spec.permissions}
        self.assertEqual(holders, {"youth_director", "department_youth_director"})

    def test_update_grants_the_right_to_the_youth_directors_only(self):
        call_command("seed_role_templates", stdout=StringIO())
        right = Permission.objects.get(codename=MANAGE)
        right.group_set.clear()
        RoleTemplate.objects.filter(key="department_youth_director").update(template_version=14)
        RoleTemplate.objects.filter(key="youth_director").update(template_version=9)

        import_module("members.migrations.0050_grant_member_table_right").let_youth_directors_share_views(apps, None)

        versions = dict(RoleTemplate.objects.values_list("key", "template_version"))
        self.assertEqual((versions["department_youth_director"], versions["youth_director"]), (15, 9))
        names = set(right.group_set.values_list("role_template__key", flat=True))
        self.assertEqual(names, {"youth_director", "department_youth_director"})
