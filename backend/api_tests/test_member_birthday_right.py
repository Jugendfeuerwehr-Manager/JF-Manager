"""Only holders of ``view_member_birthday`` see the date; everyone else gets the age. Fictional data."""

from datetime import date, timedelta
from importlib import import_module
from io import BytesIO, StringIO

import openpyxl
from django.apps import apps
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.core.management import call_command
from django.test import RequestFactory, TestCase
from django.utils import timezone
from rest_framework.test import APITestCase

from departments.delegation import approval_digest, delegation_approved
from departments.models import Department, RoleTemplate, UserDepartmentRole
from departments.role_catalog import ROLE_SPECS
from members.models import ExportAudit, Member, MemberList, MemberListEntry, Parent
from portal.models import AccountLink, ChangeLog
from portal.people import eighteen_years_before

User = get_user_model()
URL = "/api/v1/members/"
BIRTHDAY = "members.view_member_birthday"


def grant(user, department, *names):
    group = Group.objects.create(name=f"{user.username}-{department.code}")
    for name in names:
        app, code = name.split(".")
        group.permissions.add(Permission.objects.get(content_type__app_label=app, codename=code))
    UserDepartmentRole.objects.create(user=user, department=department).groups.add(group)


class BirthdayCase(APITestCase):
    def setUp(self):
        self.mitte = Department.objects.create(name="Mitte", code="bd-mitte")
        self.nord = Department.objects.create(name="Nord", code="bd-nord")
        self.mia = self.member("Mia", date(2012, 5, 3), self.mitte)
        self.ben = self.member("Ben", date(2011, 8, 20), self.mitte)
        self.url = f"{URL}{self.mia.pk}/"

    def member(self, name, birthday, department):
        member = Member.objects.create(name=name, lastname=f"Muster{name}", birthday=birthday)
        member.departments.add(department)
        return member

    def login(self, name, *rights, department=None):
        user = User.objects.create_user(name, password="x")
        grant(user, department or self.mitte, *rights)
        self.client.force_authenticate(user)
        return user


class MemberApiTests(BirthdayCase):
    def names(self, query):
        response = self.client.get(URL + query)
        self.assertEqual(response.status_code, 200, response.content)
        return [row["name"] for row in response.json()["results"]]

    def test_anonymous_is_rejected(self):
        self.assertIn(self.client.get(self.url).status_code, (401, 403))

    def test_without_the_right_only_the_age_is_sent(self):
        self.login("betreuer", "members.view_member")
        for data in (self.client.get(self.url).json(), self.client.get(URL).json()["results"][0]):
            self.assertNotIn("birthday", data)
            self.assertGreater(data["age"], 0)
        self.assertNotIn("2012-05-03", self.client.get(self.url).content.decode())

    def test_with_the_right_the_date_is_sent(self):
        self.login("leitung", "members.view_member", BIRTHDAY)
        self.assertEqual(self.client.get(self.url).json()["birthday"], "2012-05-03")

    def test_the_right_counts_only_in_its_department(self):
        user = self.login("gemischt", "members.view_member", BIRTHDAY)
        grant(user, self.nord, "members.view_member")
        self.member("Nora", date(2010, 1, 1), self.nord)
        rows = {row["name"]: row for row in self.client.get(URL).json()["results"]}
        self.assertIn("birthday", rows["Mia"])
        self.assertNotIn("birthday", rows["Nora"])
        # The filter must not confirm the date, the order must not reveal it.
        self.assertEqual(self.names("?birthday=2010-01-01"), [])
        self.assertEqual(self.names("?birthday=2012-05-03"), ["Mia"])
        self.assertEqual(self.names("?ordering=birthday"), ["Ben", "Mia", "Nora"])
        self.assertEqual(self.names(f"?ordering=-birthday&department={self.mitte.pk}"), ["Mia", "Ben"])

    def test_other_department_stays_out_of_reach(self):
        self.login("nord", "members.view_member", BIRTHDAY, department=self.nord)
        self.assertEqual(self.client.get(self.url).status_code, 404)

    def test_filter_and_order_do_not_leak_without_the_right(self):
        self.login("betreuer", "members.view_member")
        self.assertEqual(self.names("?birthday=2012-05-03"), [])
        self.assertEqual(self.names("?ordering=-birthday"), self.names(""))

    def test_organisation_wide_reader_without_the_right_sees_ages_only(self):
        user = User.objects.create_user("org", password="x")
        user.user_permissions.add(
            Permission.objects.get(codename="can_access_all_departments"),
            Permission.objects.get(codename="view_member"),
        )
        self.client.force_authenticate(user)
        self.assertNotIn("birthday", self.client.get(self.url).json())
        self.assertEqual(self.names("?birthday=2012-05-03"), [])

    def test_editing_without_the_right_keeps_the_date(self):
        self.login("schreiber", "members.view_member", "members.change_member")
        response = self.client.patch(self.url, {"name": "Mia-Sophie", "birthday": "2000-01-01"}, format="json")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertNotIn("birthday", response.json())
        self.mia.refresh_from_db()
        self.assertEqual((self.mia.name, self.mia.birthday), ("Mia-Sophie", date(2012, 5, 3)))

    def test_a_new_member_can_get_a_birthday_but_it_is_not_shown_again(self):
        self.login("schreiber", "members.view_member", "members.add_member")
        payload = {"name": "Neu", "lastname": "Muster", "birthday": "2013-02-01", "departments": [self.mitte.pk]}
        response = self.client.post(URL, payload, format="json")
        self.assertEqual(response.status_code, 201, response.content)
        self.assertNotIn("birthday", response.json())
        self.assertEqual(Member.objects.get(name="Neu").birthday, date(2013, 2, 1))

    def test_change_log_hides_the_values(self):
        ChangeLog.objects.create(
            target_kind="member", target_id=self.mia.pk, field="birthday", old="2012-05-02", new="2012-05-03"
        )
        self.login("betreuer", "members.view_member")
        body = self.client.get(f"{self.url}change-log/")
        self.assertEqual(body.json()["results"][0]["label"], "Geburtsdatum")
        self.assertNotIn("2012", str([(row["old"], row["new"]) for row in body.json()["results"]]))
        self.login("leitung", "members.view_member", BIRTHDAY)
        self.assertEqual(self.client.get(f"{self.url}change-log/").json()["results"][0]["new"], "2012-05-03")


class ExportTests(BirthdayCase):
    def cells(self, url):
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        sheet = openpyxl.load_workbook(BytesIO(response.content)).active
        return list(sheet.iter_rows(min_row=2, values_only=True))

    def test_member_export(self):
        url = f"{URL}export-excel/?columns=name,birthday,age&ordering=name"
        self.login("ohne", "members.view_member", "members.export_member")
        for _name, birthday, age in self.cells(url):
            self.assertIn(birthday, (None, ""))
            self.assertGreater(age, 0)
        self.login("mit", "members.view_member", "members.export_member", BIRTHDAY)
        self.assertTrue(all(row[1] for row in self.cells(url)))
        self.assertEqual(ExportAudit.objects.count(), 2)

    def test_list_export_follows_all_field_rights(self):
        Member.objects.filter(pk=self.mia.pk).update(phone="0123", notes="Vertraulich")
        member_list = MemberList.objects.create(name="Zeltlager", department=self.mitte)
        MemberListEntry.objects.create(member_list=member_list, member=self.mia)
        url = f"/api/v1/member-lists/{member_list.pk}/export-excel/?columns=name,birthday,age,phone,notes"
        rights = ("members.view_member", "members.view_memberlist", "members.export_memberlist")
        self.login("ohne", *rights)
        row = self.cells(url)[0]
        self.assertEqual(row[0], "Mia")
        self.assertGreater(row[2], 0)
        self.assertFalse(any((row[1], row[3], row[4])))
        self.login("mit", *rights, BIRTHDAY)
        self.assertTrue(self.cells(url)[0][1])


class PortalAdminTests(BirthdayCase):
    INVITE = "portal.invite_portal_account"

    def setUp(self):
        super().setUp()
        # Turns 18 in ten days: the end of the parent access would name the birthday.
        soon = timezone.localdate() + timedelta(days=10)
        self.child = self.member("Kim", eighteen_years_before(soon), self.mitte)
        self.parent = Parent.objects.create(name="Eva", lastname="Muster")
        self.parent.children.add(self.child)
        account = User.objects.create_user("eva", password="x", account_kind="portal")
        AccountLink.objects.create(user=account, parent=self.parent, status="confirmed")
        self.end = (soon - timedelta(days=1)).isoformat()
        self.extension = {"parent": self.parent.pk, "member": self.child.pk, "reason": "Ausbildung"}

    def test_end_of_parent_access_does_not_reveal_the_date(self):
        self.login("einladung", "members.view_member", self.INVITE)
        for row in (
            self.client.get("/api/v1/portal/access/ending/").json()[0],
            self.client.get(f"/api/v1/portal/access/?parent={self.parent.pk}").json()["children"][0],
        ):
            self.assertIsNone(row["access_ends_on"])
            self.assertTrue(row["end_hidden"] and row["ends_soon"])
        response = self.client.post(
            "/api/v1/portal/access/extensions/", {**self.extension, "until": "2099-01-01"}, format="json"
        )
        self.assertEqual((response.status_code, response.json()["code"]), (403, "birthday_right"))

    def test_with_the_right_the_end_is_shown(self):
        self.login("leitung", "members.view_member", self.INVITE, BIRTHDAY)
        row = self.client.get("/api/v1/portal/access/ending/").json()[0]
        self.assertEqual((row["access_ends_on"], row["end_hidden"]), (self.end, False))


class AdminSiteTests(BirthdayCase):
    def test_django_admin_shows_the_age_without_the_right(self):
        user = User.objects.create_user("staff", password="x", is_staff=True)
        request = RequestFactory().get("/")
        request.user = user
        model_admin = admin.site._registry[Member]
        self.assertNotIn("birthday", model_admin.get_list_display(request))
        self.assertIn("birthday", model_admin.get_exclude(request))
        self.assertFalse(model_admin.lookup_allowed("birthday__gte", "2012-01-01", request))
        user.user_permissions.add(Permission.objects.get(codename="view_member_birthday"))
        request.user = User.objects.get(pk=user.pk)
        self.assertIn("birthday", model_admin.get_list_display(request))
        self.assertNotIn("birthday", model_admin.get_exclude(request))
        self.assertTrue(model_admin.lookup_allowed("birthday__gte", "2012-01-01", request))


class RoleTests(TestCase):
    def test_only_youth_directors_and_leaders_get_the_right(self):
        holders = {spec.key for spec in ROLE_SPECS if BIRTHDAY in spec.permissions}
        self.assertEqual(holders, {"youth_director", "department_youth_director", "youth_leader"})

    def test_update_keeps_the_date_for_the_leadership_and_their_delegation_approval(self):
        call_command("seed_role_templates", stdout=StringIO())
        right = Permission.objects.get(codename="view_member_birthday")
        right.group_set.clear()
        leader = RoleTemplate.objects.get(key="youth_leader")
        director = RoleTemplate.objects.get(key="youth_director")
        RoleTemplate.objects.filter(pk=leader.pk).update(
            template_version=2, delegation_approval=approval_digest(leader)
        )
        RoleTemplate.objects.filter(pk=director.pk).update(template_version=9)
        custom = Group.objects.create(name="Eigene Gruppe")
        custom.permissions.add(Permission.objects.get(codename="view_member"))

        import_module("members.migrations.0048_grant_birthday_right").keep_birthday_for_leadership(apps, None)

        leader = RoleTemplate.objects.get(key="youth_leader")
        director.refresh_from_db()
        self.assertTrue(delegation_approved(leader))
        self.assertEqual((leader.template_version, director.template_version), (3, 9))
        names = set(right.group_set.values_list("role_template__key", flat=True))
        self.assertEqual(names, {"youth_director", "department_youth_director", "youth_leader"})
