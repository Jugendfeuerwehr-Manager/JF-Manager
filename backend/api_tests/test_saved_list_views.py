"""Issue #70: named table views per account and department. Fictional data."""

from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from departments.models import Department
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
