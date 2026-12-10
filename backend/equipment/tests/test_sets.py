"""Sets (Bundles): zusammen ausgeben, zurücknehmen und prüfen; jedes Stück bleibt einzeln."""

from datetime import date

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from equipment.models import Asset, AssetInspection, AssetSet, EquipmentGroup, InspectionType, WorkOrder
from members.models import Member

User = get_user_model()
URL = "/api/v1/equipment/"


class SetTests(TestCase):
    def setUp(self):
        self.gso = EquipmentGroup.objects.get(code="GSO")
        self.loop = Asset.objects.create(group=self.gso, name="Rettungsschlaufe Loop System", number="L1")
        self.hms = Asset.objects.create(group=self.gso, name="HMS-Karabiner", number="K1")
        self.bsk = Asset.objects.create(group=self.gso, name="BSK-Karabiner", number="K2")
        self.other = Asset.objects.create(group=self.gso, name="Leiter", number="X1")
        InspectionType.objects.create(
            group=self.gso, code="HJ", name="Halbjahresprüfung", interval_value=6, interval_unit="month"
        )
        self.member = Member.objects.create(name="Erika", lastname="Muster")
        self.admin = User.objects.create_superuser("root", "r@example.org", "x")
        self.client = APIClient(SERVER_NAME="localhost")
        self.client.force_authenticate(self.admin)

    def _create(self):
        response = self.client.post(
            f"{URL}sets/",
            {"name": "Loop-System", "barcode": "SET-1", "assets": [self.loop.pk, self.hms.pk, self.bsk.pk]},
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.json())
        return response.json()

    def test_create_lookup_and_members(self):
        data = self._create()
        self.assertEqual(len(data["members"]), 3)
        self.assertEqual(self.client.get(f"{URL}sets/lookup/", {"code": "set-1"}).json()["id"], data["id"])
        detail = self.client.get(f"{URL}assets/{self.hms.pk}/").json()
        self.assertEqual(detail["bundle"], {"id": data["id"], "name": "Loop-System", "count": 3})
        self.assertEqual(
            self.client.post(f"{URL}sets/", {"name": "Zu klein", "assets": [self.other.pk]}, format="json").status_code,
            400,
        )

    def test_issuing_one_piece_issues_the_whole_set_and_release_returns_all(self):
        self._create()
        self.client.post(f"{URL}assets/{self.hms.pk}/assign/", {"member": self.member.pk}, format="json")
        self.assertEqual(Asset.objects.filter(member=self.member).count(), 3)
        self.client.post(f"{URL}assets/{self.loop.pk}/release/", {}, format="json")
        self.assertEqual(Asset.objects.filter(member__isnull=False).count(), 0)
        # Ausdrücklich nur ein Stück
        self.client.post(
            f"{URL}assets/{self.hms.pk}/assign/", {"member": self.member.pk, "single": True}, format="json"
        )
        self.assertEqual(list(Asset.objects.filter(member=self.member)), [self.hms])

    def test_lookup_understands_the_displayed_group_number(self):
        Asset.objects.create(group=EquipmentGroup.objects.get(code="KLD"), name="Jacke", number="K1")
        self.assertEqual(self.client.get(f"{URL}assets/lookup/", {"code": "K1"}).status_code, 404)  # mehrdeutig
        self.assertEqual(self.client.get(f"{URL}assets/lookup/", {"code": "gso-k1"}).json()["id"], self.hms.pk)

    def test_one_inspection_for_all_pieces(self):
        data = self._create()
        result = self.client.post(
            f"{URL}sets/{data['id']}/inspect/",
            {"code": "hj", "date": str(date.today()), "result": "passed"},
            format="json",
        ).json()
        self.assertEqual(result["recorded"], 3)
        self.assertEqual(AssetInspection.objects.filter(code__iexact="HJ").count(), 3)
        self.assertFalse(AssetInspection.objects.filter(asset=self.other).exists())

    def test_swap_one_component_keeps_the_wearer(self):
        data = self._create()
        self.client.post(f"{URL}assets/{self.hms.pk}/assign/", {"member": self.member.pk}, format="json")
        spare = Asset.objects.create(group=self.gso, name="HMS-Karabiner", number="K9", location="Regal 2")
        response = self.client.post(
            f"{URL}sets/{data['id']}/swap/",
            {"out": self.hms.pk, "in": spare.pk, "status": "workshop", "location": "Werkstatt"},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.json())
        self.assertEqual({m["id"] for m in response.json()["members"]}, {self.loop.pk, self.bsk.pk, spare.pk})
        spare.refresh_from_db()
        self.hms.refresh_from_db()
        self.assertEqual((spare.member, spare.location), (self.member, ""))
        self.assertEqual((self.hms.member, self.hms.bundle), (None, None))
        self.assertNotEqual(self.hms.status, "ready")  # Zustand der Annahme-Station der zuständigen Werkstatt
        self.assertEqual(self.hms.location, "Werkstatt")
        self.assertTrue(WorkOrder.objects.filter(asset=self.hms, closed_at__isnull=True).exists())
        # Ein Stück aus einem anderen Set geht nicht
        other_set = AssetSet.objects.create(name="Anderes")
        self.other.bundle = other_set
        self.other.save()
        self.assertEqual(
            self.client.post(
                f"{URL}sets/{data['id']}/swap/", {"out": spare.pk, "in": self.other.pk}, format="json"
            ).status_code,
            400,
        )

    def test_edit_and_dissolve_keeps_pieces(self):
        data = self._create()
        updated = self.client.patch(
            f"{URL}sets/{data['id']}/",
            {"remove": [self.bsk.pk], "add": [self.other.pk], "name": "Loop neu"},
            format="json",
        ).json()
        self.assertEqual({m["id"] for m in updated["members"]}, {self.loop.pk, self.hms.pk, self.other.pk})
        self.assertEqual(self.client.delete(f"{URL}sets/{data['id']}/").status_code, 204)
        self.assertFalse(AssetSet.objects.exists())
        self.assertEqual(Asset.objects.count(), 4)
