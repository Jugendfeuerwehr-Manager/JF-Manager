"""Lagerplätze: pflegen, einlagern, umbenennen, filtern."""

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase
from rest_framework.test import APIClient

from equipment.models import Asset, EquipmentGroup, StorageRoom
from members.models import Member

User = get_user_model()
URL = "/api/v1/equipment/rooms/"


class StorageRoomTests(TestCase):
    def setUp(self):
        self.gso = EquipmentGroup.objects.get(code="GSO")
        self.fzg = EquipmentGroup.objects.get(code="FZG")
        self.hlf = Asset.objects.create(group=self.fzg, name="HLF 20")
        self.member = Member.objects.create(name="Erika", lastname="Muster")
        self.ladder = Asset.objects.create(group=self.gso, name="Leiter", vehicle=self.hlf, compartment="G4")
        self.lamp = Asset.objects.create(group=self.gso, name="Lampe", member=self.member)
        self.saw = Asset.objects.create(group=self.gso, name="Säge", location="Keller")  # Text aus MPF
        self.admin = User.objects.create_superuser("root", "r@example.org", "x")
        self.client = APIClient(SERVER_NAME="localhost")
        self.client.force_authenticate(self.admin)

    def test_create_store_rename_and_filter(self):
        room = self.client.post(URL, {"name": "  Atemschutz   Werkstatt "}, format="json").json()
        self.assertEqual(room["name"], "Atemschutz Werkstatt")
        self.assertEqual(self.client.post(URL, {"name": "atemschutz werkstatt"}, format="json").status_code, 400)

        result = self.client.post(
            f"{URL}{room['id']}/store/", {"assets": [self.ladder.pk, self.lamp.pk, self.hlf.pk]}, format="json"
        ).json()
        self.assertEqual(result["done"], 2)
        self.assertEqual([r["status"] for r in result["results"]], ["done", "done", "error"])  # Fahrzeug nicht
        self.ladder.refresh_from_db()
        self.lamp.refresh_from_db()
        self.assertEqual(
            (self.ladder.location, self.ladder.vehicle, self.ladder.compartment), ("Atemschutz Werkstatt", None, "")
        )
        self.assertIsNone(self.lamp.member)

        listing = self.client.get(URL).json()
        self.assertEqual(listing["rooms"][0]["count"], 2)
        self.assertEqual(listing["unlisted"], [{"name": "Keller", "count": 1}])

        facets = self.client.get("/api/v1/equipment/assets/facets/").json()
        self.assertEqual({f["value"]: f["count"] for f in facets["room"]}, {"Atemschutz Werkstatt": 2, "Keller": 1})
        found = self.client.get("/api/v1/equipment/assets/", {"room": "Atemschutz Werkstatt"}).json()
        self.assertEqual(found["count"], 2)

        self.client.patch(f"{URL}{room['id']}/", {"name": "AS-Werkstatt"}, format="json")
        self.ladder.refresh_from_db()
        self.assertEqual(self.ladder.location, "AS-Werkstatt")

    def test_delete_needs_release_when_pieces_are_inside(self):
        room = StorageRoom.objects.create(name="Lager")
        Asset.objects.filter(pk=self.ladder.pk).update(location="Lager", vehicle=None)
        self.assertEqual(self.client.delete(f"{URL}{room.pk}/").status_code, 400)
        self.assertEqual(self.client.delete(f"{URL}{room.pk}/?release=1").status_code, 204)
        self.ladder.refresh_from_db()
        self.assertEqual(self.ladder.location, "")

    def test_adopt_text_locations_as_rooms(self):
        self.assertEqual(
            self.client.post(f"{URL}adopt/", {"names": ["Keller", "Keller"]}, format="json").json()["created"], 1
        )
        self.assertTrue(StorageRoom.objects.filter(name="Keller").exists())

    def test_inventory_locations_are_suggested_linked_and_followed(self):
        from inventory.models import StorageLocation

        house = StorageLocation.objects.create(name="Gerätehaus")
        shelf = StorageLocation.objects.create(name="Regal 3", parent=house)
        listing = self.client.get(URL).json()
        self.assertEqual([i["name"] for i in listing["inventory"]], ["Gerätehaus", "Gerätehaus / Regal 3"])
        self.assertEqual(
            self.client.post(f"{URL}adopt/", {"locations": [shelf.pk]}, format="json").json()["created"], 1
        )
        room = StorageRoom.objects.get(inventory_location=shelf)
        self.assertEqual(room.name, "Gerätehaus / Regal 3")
        self.assertEqual([i["name"] for i in self.client.get(URL).json()["inventory"]], ["Gerätehaus"])
        self.client.post(f"{URL}{room.pk}/store/", {"assets": [self.saw.pk]}, format="json")
        # Umbenennen in der Inventarverwaltung zieht Lagerplatz und Stücke nach (auch über den übergeordneten Ort)
        house.name = "Wache"
        house.save()
        room.refresh_from_db()
        self.saw.refresh_from_db()
        self.assertEqual((room.name, self.saw.location), ("Wache / Regal 3", "Wache / Regal 3"))
        # Im JF Manager umbenennen geht nicht, Beschreibung schon
        self.assertEqual(self.client.patch(f"{URL}{room.pk}/", {"name": "Anders"}, format="json").status_code, 400)
        self.assertEqual(
            self.client.patch(f"{URL}{room.pk}/", {"description": "oben links"}, format="json").status_code, 200
        )

    def test_viewing_needs_equipment_rights_and_editing_master_data_rights(self):
        viewer = User.objects.create_user("viewer")
        client = APIClient(SERVER_NAME="localhost")
        client.force_authenticate(viewer)
        self.assertEqual(client.get(URL).status_code, 403)
        viewer.user_permissions.add(Permission.objects.get(codename="view_asset", content_type__app_label="equipment"))
        client.force_authenticate(User.objects.get(pk=viewer.pk))
        if client.get(URL).status_code == 200:
            self.assertFalse(client.get(URL).json()["may_manage"])
            self.assertEqual(client.post(URL, {"name": "X"}, format="json").status_code, 403)
