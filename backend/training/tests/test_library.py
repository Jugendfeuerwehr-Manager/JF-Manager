from datetime import date, time, timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from departments.models import Department
from inventory.models import Item
from training.models import LibraryBlock, LibraryBlockCategory, LibraryBlockTag, TrainingBlock, TrainingSession

URL = "/api/v1/training/library/"


def librarian(username="bibliothek"):
    user = get_user_model().objects.create_user(username=username)
    user.user_permissions.add(Permission.objects.get(codename="can_manage_library"))
    return get_user_model().objects.get(pk=user.pk)


def client_for(user=None):
    client = APIClient()
    if user is not None:
        client.force_authenticate(user)
    return client


class LibraryMaterialTests(TestCase):
    def setUp(self):
        self.department = Department.objects.create(name="Abteilung Nord")
        self.central = Item.objects.create(name="Feuerwehrleine")
        self.local = Item.objects.create(name="Stoppuhr Nord", department=self.department)
        self.client = client_for(librarian())

    def create(self, **extra):
        payload = {"title": "Mastwurf", "learning_objective": "Knoten sicher legen", "safety_notes": "Handschuhe"}
        payload.update(extra)
        return self.client.post(URL, payload, format="json")

    def test_anonymous_and_unprivileged_users_cannot_write_or_look_up_items(self):
        self.assertIn(client_for().post(URL, {"title": "x"}, format="json").status_code, (401, 403))
        self.assertIn(client_for().get(f"{URL}material_options/").status_code, (401, 403))
        reader = client_for(get_user_model().objects.create_user(username="leser"))
        self.assertEqual(reader.post(URL, {"title": "x"}, format="json").status_code, 403)
        self.assertEqual(reader.get(f"{URL}material_options/").status_code, 403)
        self.assertEqual(reader.get(URL).status_code, 200, "the shared library stays readable")

    def test_material_is_saved_with_planning_fields(self):
        response = self.create(
            materials=[
                {"item": self.central.pk, "quantity": 12},
                {"label": "Rundholz", "quantity": 2},
            ]
        )
        self.assertEqual(response.status_code, 201, response.data)
        block = LibraryBlock.objects.get(pk=response.data["id"])
        self.assertEqual((block.learning_objective, block.safety_notes), ("Knoten sicher legen", "Handschuhe"))
        rows = list(block.materials.values_list("item_id", "quantity", "label"))
        self.assertEqual(rows, [(self.central.pk, 12, "Feuerwehrleine"), (None, 2, "Rundholz")])

        response = self.client.patch(f"{URL}{block.pk}/", {"materials": [{"label": "Stoppuhr"}]}, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual([m["label"] for m in response.data["materials"]], ["Stoppuhr"])

    def test_department_items_are_kept_as_free_text_only(self):
        response = self.create(materials=[{"item": self.local.pk, "quantity": 1}])
        self.assertEqual(response.status_code, 201, response.data)
        row = LibraryBlock.objects.get(pk=response.data["id"]).materials.get()
        self.assertEqual((row.item_id, row.label), (None, "Stoppuhr Nord"))

    def test_material_options_list_central_items_only(self):
        response = self.client.get(f"{URL}material_options/", {"search": "e"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual([row["id"] for row in response.data], [self.central.pk])

    def test_material_list_is_limited(self):
        response = self.create(materials=[{"label": f"Teil {n}"} for n in range(51)])
        self.assertEqual(response.status_code, 400)
        self.assertIn("materials", response.data)

    def test_plan_adoption_copies_material_and_planning_fields(self):
        library = LibraryBlock.objects.create(title="Leinen", learning_objective="Ziel", safety_notes="Vorsicht")
        library.materials.create(item=self.central, quantity=3, label="Feuerwehrleine")
        session = TrainingSession.objects.create(
            title="Übung", date=date(2099, 3, 1), start_time=time(18), end_time=time(20)
        )
        admin = client_for(get_user_model().objects.create_superuser(username="planer"))
        response = admin.put(
            f"/api/v1/training/sessions/{session.pk}/plan/",
            {
                "expected_revision": 1,
                "session": {"title": "Übung", "date": "2099-03-01", "start_time": "18:00", "end_time": "20:00"},
                "blocks": [{"title": "Leinen", "library_block": library.pk, "duration_minutes": 30}],
            },
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.data)
        block = session.blocks.get()
        self.assertEqual((block.learning_objective, block.safety_notes), ("Ziel", "Vorsicht"))
        self.assertEqual(list(block.materials.values_list("item_id", "quantity")), [(self.central.pk, 3)])

    def test_export_and_import_carry_material_as_free_text(self):
        block = LibraryBlock.objects.create(title="Leinen", learning_objective="Ziel")
        block.materials.create(item=self.central, quantity=3, label="Feuerwehrleine")
        package = self.client.post(f"{URL}export_blocks/", {"ids": [block.pk]}, format="json").data
        self.assertEqual(package["blocks"][0]["materials"], [{"label": "Feuerwehrleine", "quantity": 3}])
        package["blocks"][0]["export_uuid"] = "00000000-0000-4000-8000-000000000001"
        response = self.client.post(f"{URL}import_blocks/", package, format="json")
        self.assertEqual(response.data["created"], 1, response.data)
        imported = LibraryBlock.objects.get(export_uuid="00000000-0000-4000-8000-000000000001")
        self.assertEqual(imported.learning_objective, "Ziel")
        self.assertEqual(list(imported.materials.values_list("item_id", "label")), [(None, "Feuerwehrleine")])


class LibrarySearchTests(TestCase):
    def setUp(self):
        self.client = client_for(get_user_model().objects.create_user(username="suche"))
        self.knoten = LibraryBlockCategory.objects.create(name="Knoten & Leinen")
        self.spiel = LibraryBlockCategory.objects.create(name="Spiel & Sport")
        self.flamme = LibraryBlockTag.objects.create(name="Jugendflamme 1")
        self.draussen = LibraryBlockTag.objects.create(name="Draußen")
        self.mastwurf = LibraryBlock.objects.create(
            title="Mastwurf", content="<p>Rundholz und Leine</p>", default_duration_minutes=30, category=self.knoten
        )
        self.mastwurf.tags.add(self.flamme)
        self.kegeln = LibraryBlock.objects.create(
            title="Schlauchkegeln", default_duration_minutes=20, category=self.spiel
        )
        self.kegeln.tags.add(self.draussen)
        self.kim = LibraryBlock.objects.create(
            title="Kim-Spiel", default_duration_minutes=10, source_instance_url="https://jf.example/"
        )
        self.kim.materials.create(label="Strahlrohr")
        old = TrainingSession.objects.create(
            title="Alt", date=timezone.localdate() - timedelta(days=400), start_time=time(18), end_time=time(20)
        )
        TrainingBlock.objects.create(session=old, title="Mastwurf", library_block=self.mastwurf)
        recent = TrainingSession.objects.create(
            title="Neu", date=timezone.localdate(), start_time=time(18), end_time=time(20)
        )
        TrainingBlock.objects.create(session=recent, title="Kegeln", library_block=self.kegeln)

    def titles(self, **params):
        response = self.client.get(URL, params)
        self.assertEqual(response.status_code, 200, response.data)
        return sorted(row["title"] for row in response.data["results"])

    def test_search_covers_content_tags_category_and_material(self):
        self.assertEqual(self.titles(search="rundholz"), ["Mastwurf"])
        self.assertEqual(self.titles(search="jugendflamme"), ["Mastwurf"])
        self.assertEqual(self.titles(search="sport"), ["Schlauchkegeln"])
        self.assertEqual(self.titles(search="strahlrohr"), ["Kim-Spiel"])

    def test_facet_values_are_combined_with_or_and_facets_with_and(self):
        self.assertEqual(self.titles(tag=[self.flamme.pk, self.draussen.pk]), ["Mastwurf", "Schlauchkegeln"])
        self.assertEqual(self.titles(duration=["short", "long"]), ["Kim-Spiel"])
        self.assertEqual(self.titles(duration="medium"), ["Mastwurf", "Schlauchkegeln"])
        self.assertEqual(self.titles(duration="medium", tag=self.draussen.pk), ["Schlauchkegeln"])
        self.assertEqual(self.titles(usage="unused"), ["Kim-Spiel"])
        self.assertEqual(self.titles(usage="stale"), ["Mastwurf"])
        self.assertEqual(self.titles(origin="imported"), ["Kim-Spiel"])

    def test_list_reports_usage_media_and_material_counts(self):
        rows = {row["title"]: row for row in self.client.get(URL).data["results"]}
        self.assertEqual(rows["Kim-Spiel"]["material_count"], 1)
        self.assertEqual(rows["Mastwurf"]["usage_count"], 1)
        self.assertEqual(rows["Mastwurf"]["media_count"], 0)

    def test_ordering_by_last_use(self):
        response = self.client.get(URL, {"ordering": "-last_used_date"})
        self.assertEqual(
            [row["title"] for row in response.data["results"]], ["Schlauchkegeln", "Mastwurf", "Kim-Spiel"]
        )

    def test_never_used_blocks_stay_last_in_both_directions(self):
        response = self.client.get(URL, {"ordering": "last_used_date"})
        self.assertEqual(
            [row["title"] for row in response.data["results"]], ["Mastwurf", "Schlauchkegeln", "Kim-Spiel"]
        )

    def test_facets_count_each_group_without_its_own_filter(self):
        response = self.client.get(f"{URL}facets/", {"category": self.knoten.pk})
        self.assertEqual(response.status_code, 200)
        data = response.data
        self.assertEqual(data["total"], 1)
        self.assertEqual(data["categories"], {self.knoten.pk: 1, self.spiel.pk: 1})
        self.assertEqual(data["tags"], {self.flamme.pk: 1})
        self.assertEqual(data["duration"], {"short": 0, "medium": 1, "long": 0, "xlong": 0})
        self.assertEqual(data["usage"], {"unused": 0, "stale": 1})

    def test_anonymous_users_get_no_facets(self):
        self.assertIn(client_for().get(f"{URL}facets/").status_code, (401, 403))


class LibraryDepartmentContributorTests(TestCase):
    """Department roles with the library right contribute (PR #35); the page offers what they may do."""

    def setUp(self):
        from django.contrib.auth.models import Group as AuthGroup

        from departments.models import UserDepartmentRole

        self.department = Department.objects.create(name="A", code="a")
        group = AuthGroup.objects.create(name="Bibliothek in Abteilung")
        group.permissions.add(Permission.objects.get(codename="can_manage_library"))
        self.contributor = get_user_model().objects.create_user(username="ajw")
        UserDepartmentRole.objects.create(user=self.contributor, department=self.department).groups.add(group)
        self.central = Item.objects.create(name="Feuerwehrleine")
        self.foreign = LibraryBlock.objects.create(title="Fremd")

    def test_contributor_adds_material_and_edits_only_own_blocks(self):
        client = client_for(self.contributor)
        self.assertEqual(client.get(f"{URL}material_options/").status_code, 200)
        response = client.post(URL, {"title": "Eigen", "materials": [{"item": self.central.pk}]}, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertTrue(client.get(f"{URL}{response.data['id']}/").data["can_edit"])
        self.assertFalse(client.get(f"{URL}{self.foreign.pk}/").data["can_edit"])
        self.assertEqual(client.patch(f"{URL}{self.foreign.pk}/", {"title": "x"}, format="json").status_code, 403)

    def test_facets_report_what_the_page_may_offer(self):
        rights = client_for(self.contributor).get(f"{URL}facets/").data["rights"]
        self.assertEqual(rights, {"create": True, "manage": False, "delete": False})
        reader = client_for(get_user_model().objects.create_user(username="leser2"))
        self.assertEqual(
            reader.get(f"{URL}facets/").data["rights"], {"create": False, "manage": False, "delete": False}
        )
        admin = client_for(get_user_model().objects.create_superuser(username="root"))
        self.assertEqual(admin.get(f"{URL}facets/").data["rights"], {"create": True, "manage": True, "delete": True})
