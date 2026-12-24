"""Arbeitspakete, Sammeltermine, Ersatz, Rückruf, Fehlendes und Füllprotokoll."""

from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.test import TestCase
from rest_framework.test import APIClient

from departments.models import Department, UserDepartmentRole
from equipment.models import (
    Article,
    Asset,
    AssetInspection,
    CylinderFill,
    EquipmentGroup,
    InspectionType,
    MissingItem,
    WorkOrder,
    Workshop,
)
from equipment.services import recompute
from equipment.workshops import open_order

User = get_user_model()
URL = "/api/v1/equipment/"
KEEPER = ("view_asset", "change_asset", "view_assetinspection", "add_assetinspection")


class PackageBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.gas = EquipmentGroup.objects.get(code="GAS")
        cls.fzg = EquipmentGroup.objects.get(code="FZG")
        cls.north = Department.objects.create(name="Nord", code="nord")
        cls.south = Department.objects.create(name="Süd", code="sued")
        cls.article = Article.objects.create(group=cls.gas, name="Vollmaske")
        cls.vehicle = Asset.objects.create(group=cls.fzg, name="LF 10", department=cls.north)
        cls.masks = [
            Asset.objects.create(
                group=cls.gas,
                article=cls.article,
                name="Vollmaske",
                number=str(100 + i),
                department=cls.north,
                vehicle=cls.vehicle if i < 2 else None,
                compartment="G4" if i < 2 else "",
            )
            for i in range(3)
        ]
        cls.shop = Workshop.objects.get(name="Atemschutzwerkstatt")
        cls.type = InspectionType.objects.create(
            group=cls.gas,
            code="HALBJ",
            name="Halbjahresprüfung",
            interval_value=6,
            interval_unit="month",
            checklist=[{"position": 1, "label": "Dichtprüfung", "kind": "numeric", "unit": "mbar", "max": "1"}],
        )
        cls.keeper = cls.user("wart", cls.north, KEEPER)
        cls.reader = cls.user("leser", cls.north, ("view_asset",))
        cls.stranger = cls.user("fremd", cls.south, KEEPER)
        cls.nobody = User.objects.create_user("ohne", password="x")

    @staticmethod
    def user(name, department, permissions):
        user = User.objects.create_user(name, password="x")
        group = Group.objects.create(name=f"Rolle {name}")
        group.permissions.set(Permission.objects.filter(content_type__app_label="equipment", codename__in=permissions))
        role = UserDepartmentRole.objects.create(user=user, department=department)
        role.groups.add(group)
        return user

    def api(self, user=None):
        client = APIClient(SERVER_NAME="localhost")
        if user:
            client.force_authenticate(user)
        return client

    def plan_checks(self):
        for mask in self.masks:
            AssetInspection.objects.create(
                asset=mask, type=self.type, code="HALBJ", date=date.today() + timedelta(days=5), result="planned"
            )
        recompute([mask.pk for mask in self.masks])


class PackageTests(PackageBase):
    def test_equal_checks_form_one_package_and_can_be_planned_together(self):
        self.plan_checks()
        response = self.api(self.keeper).get(f"{URL}work-orders/packages/")
        self.assertEqual(response.status_code, 200, response.content)
        package = next(p for p in response.json()["packages"] if p["inspection_code"] == "HALBJ")
        self.assertEqual((len(package["orders"]), package["workshop"]["id"]), (3, self.shop.pk))
        ids = [order["id"] for order in package["orders"]]
        day = date.today() + timedelta(days=2)
        response = self.api(self.keeper).post(
            f"{URL}work-orders/plan/", {"orders": ids, "planned_for": day.isoformat()}, format="json"
        )
        self.assertEqual(response.json()["changed"], 3)
        order = WorkOrder.objects.get(pk=ids[0])
        self.assertEqual((order.planned_for, order.due_date), (day, date.today() + timedelta(days=5)))

    def test_planning_needs_rights_in_the_own_department(self):
        order = open_order(self.masks[0], title="Rücklauf")
        body = {"orders": [order.pk], "planned_for": "2027-01-05"}
        for user, expected in ((None, 403), (self.nobody, 400), (self.reader, 403), (self.stranger, 400)):
            response = self.api(user).post(f"{URL}work-orders/plan/", body, format="json")
            self.assertIn(response.status_code, (expected, 401) if user is None else (expected,), user)
        order.refresh_from_db()
        self.assertIsNone(order.planned_for)
        self.assertEqual(self.api(self.nobody).get(f"{URL}work-orders/packages/").status_code, 403)
        foreign = self.api(self.stranger).get(f"{URL}work-orders/packages/").json()["packages"]
        self.assertEqual(foreign, [])

    def test_moving_a_package_is_all_or_nothing(self):
        free = open_order(self.masks[0], title="Rücklauf")
        defect = open_order(self.masks[1], source=WorkOrder.Source.DEFECT, title="Kopfspinne gerissen")
        done = self.shop.stations.get(is_done=True)
        response = self.api(self.keeper).post(
            f"{URL}work-orders/move/", {"orders": [free.pk, defect.pk], "station": done.pk}, format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("Mangel", response.json()["detail"])
        free.refresh_from_db()
        self.assertIsNone(free.closed_at)

    def test_series_with_values_blocks_a_failed_piece_and_opens_a_repair(self):
        items = [
            {"asset": self.masks[0].pk, "type": self.type.pk, "result": "passed", "values": {"1": "0,4"}},
            {"asset": self.masks[1].pk, "type": self.type.pk, "result": "failed", "values": {"1": "1,6"}},
            {"asset": self.masks[2].pk, "type": self.type.pk, "result": "passed", "values": {"1": "1,6"}},
        ]
        response = self.api(self.keeper).post(
            f"{URL}assets/inspect-batch/", {"date": date.today().isoformat(), "items": items}, format="json"
        )
        self.assertEqual([r["status"] for r in response.json()["results"]], ["recorded", "recorded", "error"])
        self.masks[1].refresh_from_db()
        self.assertEqual(self.masks[1].status, Asset.Status.DEFECT)
        order = WorkOrder.objects.get(asset=self.masks[1], source=WorkOrder.Source.DEFECT)
        self.assertEqual(order.title, "Nicht bestanden: Halbjahresprüfung")
        self.assertEqual(self.masks[0].inspections.get(result="passed").measurements[0]["value"], "0.4")


class ReplacementTests(PackageBase):
    def setUp(self):
        self.order = open_order(self.masks[0], source=WorkOrder.Source.DEFECT, title="Kopfspinne gerissen")
        self.url = f"{URL}work-orders/{self.order.pk}/"

    def test_replacement_takes_the_place_until_it_is_swapped_back(self):
        client = self.api(self.keeper)
        candidates = client.get(f"{self.url}replacement-candidates/").json()
        self.assertEqual([c["id"] for c in candidates], [self.masks[2].pk])
        response = client.post(f"{self.url}replacement/", {"asset": self.masks[2].pk}, format="json")
        self.assertEqual(response.status_code, 200, response.content)
        self.masks[2].refresh_from_db()
        self.assertEqual((self.masks[2].vehicle, self.masks[2].compartment), (self.vehicle, "G4"))
        Asset.objects.filter(pk=self.masks[0].pk).update(status=Asset.Status.WORKSHOP)
        self.assertEqual(client.post(f"{self.url}swap-back/").status_code, 400)
        Asset.objects.filter(pk=self.masks[0].pk).update(status=Asset.Status.READY)
        self.assertEqual([o["id"] for o in client.get(f"{URL}work-orders/swap-backs/").json()], [self.order.pk])
        self.assertEqual(client.post(f"{self.url}swap-back/").status_code, 200)
        self.masks[0].refresh_from_db()
        self.masks[2].refresh_from_db()
        self.assertEqual((self.masks[0].vehicle, self.masks[0].compartment), (self.vehicle, "G4"))
        self.assertIsNone(self.masks[2].vehicle)

    def test_replacement_needs_change_right_in_the_department(self):
        for user, expected in ((None, 403), (self.nobody, 404), (self.reader, 403), (self.stranger, 404)):
            response = self.api(user).post(f"{self.url}replacement/", {"asset": self.masks[2].pk}, format="json")
            self.assertIn(response.status_code, (expected, 401) if user is None else (expected,), user)
        self.masks[2].refresh_from_db()
        self.assertIsNone(self.masks[2].vehicle)

    def test_recall_blocks_pieces_as_one_package(self):
        body = {"assets": [m.pk for m in self.masks[1:]], "title": "Rückruf Ausatemventil"}
        for user, expected in ((self.reader, 403), (self.stranger, 400), (self.nobody, 400), (self.keeper, 201)):
            response = self.api(user).post(f"{URL}work-orders/recall/", body, format="json")
            self.assertEqual(response.status_code, expected, user)
        self.assertEqual(Asset.objects.filter(status=Asset.Status.DEFECT, pk__in=body["assets"]).count(), 2)
        packages = self.api(self.keeper).get(f"{URL}work-orders/packages/").json()["packages"]
        package = next(p for p in packages if p["source"] == "recall")
        self.assertEqual((package["title"], len(package["orders"])), ("Rückruf Ausatemventil", 2))


class MissingAndFillTests(PackageBase):
    def test_missing_piece_makes_the_vehicle_incomplete_until_it_is_found(self):
        client = self.api(self.keeper)
        url = f"{URL}assets/{self.vehicle.pk}/load-check/"
        for _ in range(2):  # zweite Kontrolle meldet nichts doppelt
            self.assertEqual(client.post(url, {"missing": [self.masks[0].pk]}, format="json").status_code, 201)
        self.assertEqual(MissingItem.objects.count(), 1)
        order = WorkOrder.objects.get(asset=self.masks[0], source=WorkOrder.Source.MISSING)
        row = client.get(f"{URL}vehicles/").json()[0]
        self.assertEqual([m["id"] for m in row["missing"]], [self.masks[0].pk])
        client.post(url, {"missing": []}, format="json")
        order.refresh_from_db()
        self.assertIsNotNone(order.closed_at)
        self.assertEqual(client.get(f"{URL}vehicles/").json()[0]["missing"], [])

    def test_fills_are_logged_and_a_bad_cylinder_is_blocked(self):
        client = self.api(self.keeper)
        ids = [self.masks[0].pk, self.masks[2].pk]
        response = client.post(f"{URL}fills/", {"assets": ids, "pressure": 300}, format="json")
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(client.get(f"{URL}fills/?asset={ids[0]}").json()["count"], 1)
        body = {"assets": [ids[0]], "pressure": 200, "visual_ok": False, "notes": "Rost am Ventil"}
        self.assertEqual(client.post(f"{URL}fills/", body, format="json").status_code, 201)
        self.masks[0].refresh_from_db()
        self.assertEqual(self.masks[0].status, Asset.Status.DEFECT)
        self.assertEqual(client.post(f"{URL}fills/", body, format="json").status_code, 400)

    def test_fills_need_inspection_right_in_the_department(self):
        body = {"assets": [self.masks[0].pk], "pressure": 300}
        for user, expected in ((None, 403), (self.nobody, 400), (self.reader, 403), (self.stranger, 400)):
            response = self.api(user).post(f"{URL}fills/", body, format="json")
            self.assertIn(response.status_code, (expected, 401) if user is None else (expected,), user)
        self.assertFalse(CylinderFill.objects.exists())
        self.assertEqual(self.api(self.nobody).get(f"{URL}fills/").status_code, 403)
        self.assertEqual(self.api(self.stranger).get(f"{URL}fills/").json()["count"], 0)
