"""Lagerplätze = Lagerorte der Inventarverwaltung: einlagern, nachziehen beim Umbenennen, Text aus MPF, filtern."""

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase
from rest_framework.test import APIClient

from equipment import locations
from equipment.models import Asset, EquipmentGroup
from inventory.models import StorageLocation
from members.models import Member

User = get_user_model()
URL = "/api/v1/equipment/rooms/"


class StorageLocationTests(TestCase):
    def setUp(self):
        locations.invalidate()
        self.gso = EquipmentGroup.objects.get(code="GSO")
        self.fzg = EquipmentGroup.objects.get(code="FZG")
        self.hlf = Asset.objects.create(group=self.fzg, name="HLF 20")
        self.member = Member.objects.create(name="Erika", lastname="Muster")
        self.ladder = Asset.objects.create(group=self.gso, name="Leiter", vehicle=self.hlf, compartment="G4")
        self.lamp = Asset.objects.create(group=self.gso, name="Lampe", member=self.member)
        self.saw = Asset.objects.create(group=self.gso, name="Säge", location="Keller")  # Text aus MPF
        self.house = StorageLocation.objects.create(name="Gerätehaus")
        self.shelf = StorageLocation.objects.create(name="Regal 3", parent=self.house)
        self.admin = User.objects.create_superuser("root", "r@example.org", "x")
        self.client = APIClient(SERVER_NAME="localhost")
        self.client.force_authenticate(self.admin)

    def test_lists_inventory_locations_and_text_only_places(self):
        listing = self.client.get(URL).json()
        self.assertEqual([r["name"] for r in listing["rooms"]], ["Gerätehaus", "Gerätehaus / Regal 3"])
        self.assertEqual(listing["unlisted"], [{"name": "Keller", "count": 1}])
        self.assertTrue(listing["may_manage"])

    def test_store_rename_in_inventory_and_filter(self):
        result = self.client.post(
            f"{URL}{self.shelf.pk}/store/", {"assets": [self.ladder.pk, self.lamp.pk, self.hlf.pk]}, format="json"
        ).json()
        self.assertEqual([r["status"] for r in result["results"]], ["done", "done", "error"])  # Fahrzeug nicht
        self.ladder.refresh_from_db()
        self.lamp.refresh_from_db()
        self.assertEqual(
            (self.ladder.location, self.ladder.storage_location, self.ladder.vehicle, self.ladder.compartment),
            ("Gerätehaus / Regal 3", self.shelf, None, ""),
        )
        self.assertIsNone(self.lamp.member)

        facets = self.client.get("/api/v1/equipment/assets/facets/").json()
        self.assertEqual({f["value"]: f["count"] for f in facets["room"]}, {"Gerätehaus / Regal 3": 2, "Keller": 1})
        found = self.client.get("/api/v1/equipment/assets/", {"room": "Gerätehaus / Regal 3"}).json()
        self.assertEqual(found["count"], 2)

        # Umbenennen in der Inventarverwaltung (auch des übergeordneten Orts) zieht die Stücke nach
        self.house.name = "Wache"
        self.house.save()
        self.ladder.refresh_from_db()
        self.assertEqual((self.ladder.location, self.ladder.storage_location), ("Wache / Regal 3", self.shelf))

    def test_text_from_mpf_links_to_matching_location(self):
        Asset.objects.filter(pk=self.saw.pk).update(location="")
        self.saw.refresh_from_db()
        self.saw.location = "gerätehaus / regal 3"  # Groß-/Kleinschreibung egal
        self.saw.save()
        self.assertEqual(self.saw.storage_location, self.shelf)

    def test_adopt_text_places_creates_inventory_locations(self):
        self.assertEqual(
            self.client.post(f"{URL}adopt/", {"names": ["Keller", "Keller"]}, format="json").json()["created"], 1
        )
        keller = StorageLocation.objects.get(name="Keller")
        self.saw.refresh_from_db()
        self.assertEqual((self.saw.location, self.saw.storage_location), ("Keller", keller))
        self.assertEqual(self.client.get(URL).json()["unlisted"], [])

    def test_long_paths_fall_back_to_the_name_and_stay_unique(self):
        deep = StorageLocation.objects.create(name="Atemschutzwerkstatt hinten links", parent=self.house)
        twin = StorageLocation.objects.create(name="Atemschutzwerkstatt hinten links")
        labels = locations.labels()
        self.assertEqual(labels[deep.pk], "Atemschutzwerkstatt hinten lin")
        self.assertEqual(labels[twin.pk], "Atemschutzwerkstatt hinten (2)")
        self.assertTrue(all(len(label) <= 30 for label in labels.values()))

    def test_viewing_needs_equipment_rights(self):
        viewer = User.objects.create_user("viewer")
        client = APIClient(SERVER_NAME="localhost")
        client.force_authenticate(viewer)
        self.assertEqual(client.get(URL).status_code, 403)
        viewer.user_permissions.add(Permission.objects.get(codename="view_asset", content_type__app_label="equipment"))
        client.force_authenticate(User.objects.get(pk=viewer.pk))
        response = client.get(URL)
        if response.status_code == 200:
            self.assertFalse(response.json()["may_manage"])
            self.assertEqual(client.post(f"{URL}adopt/", {"names": ["X"]}, format="json").status_code, 403)
