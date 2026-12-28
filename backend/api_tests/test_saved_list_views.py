"""Issue #70: named table views per account and department. Fictional data."""

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from rest_framework.test import APITestCase

from departments.models import Department, UserDepartmentRole
from members.models import MemberFieldDefinition
from users.models import SavedListView

URL = "/api/v1/saved-list-views/"
User = get_user_model()
DATA = {
    "columns": ["group", "age", "qualification.3"],
    "filters": {"status": "1,2", "age.min": "10", "qualification.3": "missing"},
    "sortField": "age",
    "sortOrder": -1,
}


class SavedListViewTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user("leitung", password="x")
        self.dept = Department.objects.create(name="Mitte", code="sv-mitte")
        self.client.force_authenticate(self.user)

    def create(self, name="Übungsplanung", data=DATA, department=None):
        body = {"view": "members", "department": department, "name": name, "data": data}
        return self.client.post(URL, body, format="json")

    def names(self, **params):
        return [row["name"] for row in self.client.get(URL, {"view": "members", **params}).json()["results"]]

    def test_create_rename_change_and_delete(self):
        created = self.create()
        self.assertEqual(created.status_code, 201, created.data)
        self.assertEqual(created.json()["data"], DATA)
        url = f"{URL}{created.json()['id']}/"
        self.assertEqual(self.client.patch(url, {"name": "Planung"}, format="json").status_code, 200)
        self.assertEqual(self.client.patch(url, {"data": {"columns": ["age"]}}, format="json").status_code, 200)
        row = SavedListView.objects.get()
        self.assertEqual((row.name, row.data), ("Planung", {"columns": ["age"]}))
        self.assertEqual(self.client.delete(url).status_code, 204)
        self.assertFalse(SavedListView.objects.exists())

    def test_views_belong_to_one_department_context(self):
        self.create("Alle")
        self.create("Mitte", department=self.dept.pk)
        self.assertEqual(self.names(), ["Alle"])
        self.assertEqual(self.names(department=self.dept.pk), ["Mitte"])

    def test_names_are_unique_per_context(self):
        self.create()
        self.assertEqual(self.create("übungsplanung".replace("ü", "Ü")).status_code, 400)
        self.assertEqual(self.create(department=self.dept.pk).status_code, 201)

    def test_search_texts_are_never_stored(self):
        MemberFieldDefinition.objects.create(key="schule", label="Schule", field_type="text")
        MemberFieldDefinition.objects.create(key="shirt", label="Shirt", field_type="select", options=["M"])
        for filters in ({"search": "Mia"}, {"city": "Muster"}, {"extra.schule": "Mia"}, {"extra.unbekannt": "Mia"}):
            self.assertEqual(self.create(data={"filters": filters}).status_code, 400, filters)
        allowed = {"extra.shirt": '["M"]', "extra.schule.set": "true", "city.set": "false"}
        self.assertEqual(self.create(data={"filters": allowed}).status_code, 201)

    def test_invalid_columns_and_filters_are_rejected(self):
        bad = (
            {"columns": "age"},
            {"columns": ["age", "age"]},
            {"columns": ["<b>"]},
            {"filters": {"age.min": 10}},
            {"filters": {"a b": "1"}},
            {"unknown": 1},
        )
        for data in bad:
            self.assertEqual(self.create(data=data).status_code, 400, data)

    def test_number_of_views_is_limited(self):
        SavedListView.objects.bulk_create(
            SavedListView(user=self.user, view="members", name=f"Ansicht {n}") for n in range(30)
        )
        self.assertEqual(self.create().status_code, 400)

    def test_other_accounts_cannot_see_or_change_a_view(self):
        pk = self.create().json()["id"]
        self.client.force_authenticate(User.objects.create_user("andere", password="x"))
        self.assertEqual(self.names(), [])
        self.assertEqual(self.client.patch(f"{URL}{pk}/", {"name": "X"}, format="json").status_code, 404)
        self.assertEqual(self.client.delete(f"{URL}{pk}/").status_code, 404)

    def test_requires_login_and_a_staff_account(self):
        self.client.force_authenticate(None)
        self.assertIn(self.client.get(URL, {"view": "members"}).status_code, (401, 403))
        portal = User.objects.create_user("eltern", password="x", account_kind=User.AccountKind.PORTAL)
        self.client.force_authenticate(portal)
        self.assertEqual(self.client.get(URL, {"view": "members"}).status_code, 403)
        self.assertEqual(self.create().status_code, 403)


class SharedListViewTests(APITestCase):
    READ, SHARE = "view_member", "manage_member_table"

    def setUp(self):
        self.mitte = Department.objects.create(name="Mitte", code="sh-mitte")
        self.nord = Department.objects.create(name="Nord", code="sh-nord")
        self.director = self.account("jugendwart", self.READ, self.SHARE)
        self.leader = self.account("leiter", self.READ)
        self.other = self.account("nord", self.READ, self.SHARE, department=self.nord)

    def account(self, name, *rights, department=None):
        user = User.objects.create_user(name, password="x")
        group = Group.objects.create(name=name)
        group.permissions.set(Permission.objects.filter(content_type__app_label="members", codename__in=rights))
        UserDepartmentRole.objects.create(user=user, department=department or self.mitte).groups.add(group)
        return user

    def share(self, user, name="Planung", department="mitte", shared=True):
        self.client.force_authenticate(user)
        department = getattr(self, department).pk if department else None
        body = {"view": "members", "department": department, "name": name, "data": DATA, "shared": shared}
        return self.client.post(URL, body, format="json")

    def names(self, user, department=None):
        self.client.force_authenticate(user)
        params = {"view": "members", "department": (department or self.mitte).pk}
        return [(row["name"], row["shared"]) for row in self.client.get(URL, params).json()["results"]]

    def test_everybody_reading_members_there_sees_a_shared_view(self):
        self.assertEqual(self.share(self.director).status_code, 201)
        self.assertEqual(self.names(self.leader), [("Planung", True)])
        self.assertEqual(self.names(self.other), [])
        self.assertEqual(self.names(self.account("fremd")), [])

    def test_sharing_needs_the_right_in_that_department(self):
        self.assertEqual(self.share(self.leader).status_code, 403)
        self.assertEqual(self.share(self.director, department="nord").status_code, 403)
        # "Alle Abteilungen" belongs to the organisation.
        self.assertEqual(self.share(self.director, department=None).status_code, 403)
        own = self.share(self.leader, shared=False).json()
        self.assertEqual(self.client.patch(f"{URL}{own['id']}/", {"shared": True}, format="json").status_code, 403)
        self.assertFalse(SavedListView.objects.filter(user__isnull=True).exists())
        self.client.force_authenticate(None)
        self.assertIn(self.client.get(URL, {"view": "members"}).status_code, (401, 403))

    def test_only_holders_of_the_right_change_a_shared_view(self):
        url = f"{URL}{self.share(self.director).json()['id']}/"
        for user, expected in ((self.leader, 403), (self.other, 404)):
            self.client.force_authenticate(user)
            self.assertEqual(self.client.patch(url, {"name": "Neu"}, format="json").status_code, expected)
            self.assertEqual(self.client.delete(url).status_code, expected)
        deputy = self.account("vertretung", self.READ, self.SHARE)
        self.client.force_authenticate(deputy)
        self.assertEqual(self.client.patch(url, {"name": "Neu"}, format="json").status_code, 200)
        self.assertEqual(self.names(self.leader), [("Neu", True)])

    def test_a_shared_view_outlives_the_account_and_can_be_taken_back(self):
        own = self.share(self.director, shared=False).json()
        url = f"{URL}{own['id']}/"
        self.assertEqual(self.names(self.leader), [])
        self.client.force_authenticate(self.director)
        self.assertTrue(self.client.patch(url, {"shared": True}, format="json").json()["shared"])
        self.assertFalse(self.client.patch(url, {"shared": False}, format="json").json()["shared"])
        self.client.patch(url, {"shared": True}, format="json")
        self.director.delete()
        self.assertEqual(self.names(self.leader), [("Planung", True)])

    def test_shared_names_are_unique_and_independent_of_own_ones(self):
        self.share(self.director)
        self.assertEqual(self.share(self.director).status_code, 400)
        self.assertEqual(self.share(self.director, shared=False).status_code, 201)
        own = SavedListView.objects.get(user=self.director)
        response = self.client.patch(f"{URL}{own.pk}/", {"shared": True}, format="json")
        self.assertEqual(response.status_code, 400)

    def test_organisation_wide_right_shares_for_all_departments(self):
        user = User.objects.create_user("org", password="x")
        rights = (self.READ, self.SHARE, "can_access_all_departments")
        user.user_permissions.set(Permission.objects.filter(codename__in=rights))
        self.assertEqual(self.share(user, department=None).status_code, 201)
        self.client.force_authenticate(self.leader)
        self.assertEqual(len(self.client.get(URL, {"view": "members"}).json()["results"]), 1)
