"""Werkstatt: Frist und Termin getrennt, ein Auftrag je Prüfart, einsatzbereit nur mit Nachweis."""

from datetime import date, timedelta
from importlib import import_module

from django.apps import apps
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.test import TestCase
from rest_framework.test import APIClient

from departments.models import Department, UserDepartmentRole
from equipment.models import Asset, AssetInspection, EquipmentGroup, GroupAccess, InspectionType, WorkOrder, Workshop
from equipment.services import recompute
from equipment.workshops import after_inspection, open_order, sync_due

User = get_user_model()
URL = "/api/v1/equipment/"
TODAY = date.today()


def in_days(days):
    return TODAY + timedelta(days=days)


class ReleaseTests(TestCase):
    def setUp(self):
        self.department = Department.objects.create(name="Einsatz", code="einsatz")
        self.gas = EquipmentGroup.objects.get(code="GAS")
        self.shop = Workshop.objects.get(name="Atemschutzwerkstatt")
        self.done = self.shop.stations.get(is_done=True)
        self.mask = Asset.objects.create(group=self.gas, department=self.department, name="Vollmaske", number="M1")
        self.half = self._type("HJ", "Halbjahresprüfung")
        self.two = self._type("2J", "Zweijahresprüfung")
        self.client = APIClient(SERVER_NAME="localhost")
        self.client.force_authenticate(User.objects.create_superuser("root", "r@example.org", "x"))

    def _type(self, code, name):
        return InspectionType.objects.create(
            group=self.gas, code=code, name=name, interval_value=6, interval_unit="month"
        )

    def _entry(self, kind, day, result="planned", **extra):
        entry = AssetInspection.objects.create(
            asset=self.mask, type=kind, code=kind.code, title=kind.name, date=day, result=result, **extra
        )
        recompute([self.mask.pk])
        return entry

    def _order(self, code=""):
        return WorkOrder.objects.get(asset=self.mask, inspection_code=code, closed_at__isnull=True)

    def _inspect(self, kind, result="passed", **extra):
        payload = {"type": kind.pk, "date": str(TODAY), "result": result, **extra}
        response = self.client.post(f"{URL}assets/{self.mask.pk}/inspect/", payload, format="json")
        self.assertEqual(response.status_code, 201, response.content)

    def _move(self, order, station=None, client=None):
        payload = {"station": (station or self.done).pk}
        return (client or self.client).patch(f"{URL}work-orders/{order.pk}/", payload, format="json")

    def _status(self):
        self.mask.refresh_from_db()
        return self.mask.status

    # --- 1: vorgezogener Termin -----------------------------------------------------------------------
    def test_earlier_appointment_does_not_finish_the_order(self):
        Asset.objects.filter(pk=self.mask.pk).update(status="workshop")
        self._entry(self.two, in_days(20))
        sync_due(self.shop)
        order = self._order("2J")
        response = self.client.patch(
            f"{URL}work-orders/{order.pk}/", {"planned_for": str(in_days(5))}, format="json"
        ).json()
        self.assertEqual((response["planned_for"], response["due_date"]), (str(in_days(5)), str(in_days(20))))
        self.assertEqual(sync_due(self.shop), (0, 0))
        order.refresh_from_db()
        self.assertEqual((order.closed_at, order.planned_for), (None, in_days(5)))
        self.assertEqual(self._status(), "workshop")

    def test_moved_deadline_keeps_the_order_open(self):
        planned = self._entry(self.two, in_days(10))
        sync_due(self.shop)
        for days, appointment, expected in ((20, None, 20), (25, 3, 3)):
            if appointment:
                WorkOrder.objects.filter(asset=self.mask).update(planned_for=in_days(appointment))
            AssetInspection.objects.filter(pk=planned.pk).update(date=in_days(days))
            recompute([self.mask.pk])
            self.assertEqual(sync_due(self.shop), (0, 0))
            order = self._order("2J")
            self.assertEqual((order.due_date, order.planned_for), (in_days(days), in_days(expected)))

    def test_only_a_new_inspection_finishes(self):
        self._entry(self.two, in_days(-180), "passed")
        planned = self._entry(self.two, in_days(3))
        sync_due(self.shop)
        self.assertEqual(sync_due(self.shop), (0, 0))  # die alte bestandene Prüfung zählt nicht
        # In MPF erfasst: kommt ohne ``record`` herein
        AssetInspection.objects.filter(pk=planned.pk).update(result="failed", date=TODAY)
        recompute([self.mask.pk])
        self.assertEqual(sync_due(self.shop), (0, 0))
        AssetInspection.objects.filter(pk=planned.pk).update(result="passed")
        recompute([self.mask.pk])
        self.assertEqual(sync_due(self.shop), (0, 1))
        self.assertTrue(WorkOrder.objects.get(asset=self.mask).station.is_done)

    def test_dropped_deadline_closes_without_release(self):
        Asset.objects.filter(pk=self.mask.pk).update(status="workshop")
        planned = self._entry(self.two, in_days(3))
        sync_due(self.shop)
        planned.delete()
        recompute([self.mask.pk])
        self.assertEqual(sync_due(self.shop), (0, 1))
        order = WorkOrder.objects.get(asset=self.mask)
        self.assertEqual((order.closed_at is not None, order.station.is_done), (True, False))
        self.assertEqual(self._status(), "workshop")

    # --- 3: mehrere Prüfungen am selben Stück ---------------------------------------------------------
    def test_every_due_inspection_gets_its_own_order(self):
        self._entry(self.two, in_days(3))
        self._entry(self.half, in_days(5))
        self.client.post(f"{URL}workshops/intake/", {"assets": [self.mask.pk]}, format="json")
        self.assertEqual(sync_due(self.shop), (2, 0))
        self.assertEqual(sync_due(self.shop), (0, 0))
        self._inspect(self.two)
        self.assertEqual(self._order("HJ").due_date, in_days(5))  # die andere Prüfung bleibt offen
        self.assertFalse(WorkOrder.objects.filter(inspection_code__in=["", "2J"], closed_at__isnull=True).exists())
        self.assertEqual(self._status(), "ready")

    def test_defect_report_is_not_swallowed_by_a_planned_inspection(self):
        self._entry(self.two, in_days(3))
        sync_due(self.shop)
        for title in ("Bebänderung gerissen", "Scheibe zerkratzt", "Scheibe zerkratzt"):
            data = {"asset": self.mask.pk, "source": "defect", "title": title}
            self.assertEqual(self.client.post(f"{URL}work-orders/", data, format="json").json()["title"], title)
        self.assertEqual(WorkOrder.objects.filter(asset=self.mask).count(), 3)

    # --- 4: einsatzbereit nur mit Nachweis ------------------------------------------------------------
    def test_inspection_order_cannot_be_finished_by_hand(self):
        self._entry(self.two, in_days(3))
        sync_due(self.shop)
        response = self._move(self._order("2J"))
        self.assertEqual(response.status_code, 400)
        self.assertIn("Zweijahresprüfung", str(response.json()["station"]))
        self.assertIsNone(self._order("2J").closed_at)

    def test_defective_asset_stays_defective_until_repaired(self):
        Asset.objects.filter(pk=self.mask.pk).update(status="defect")
        self.mask.refresh_from_db()
        order = open_order(self.mask, source="return")
        for station in self.shop.stations.filter(is_done=False):
            self.assertEqual(self._move(order, station).status_code, 200)
            self.assertEqual(self._status(), "defect")
        self.assertEqual(self._move(order).status_code, 400)
        self.assertEqual(self._status(), "defect")
        self.client.post(
            f"{URL}assets/{self.mask.pk}/repair/", {"title": "Ventil getauscht", "date": str(TODAY)}, format="json"
        )
        self.assertEqual(self._status(), "ready")
        order.refresh_from_db()
        self.assertTrue(order.station.is_done)

    def test_defect_order_and_failed_inspection_block_the_last_station(self):
        order = open_order(self.mask, source="defect", title="Scheibe zerkratzt")
        self.assertEqual(self._move(order).status_code, 400)
        order.delete()
        self._inspect(self.two, "failed")
        order = open_order(self.mask, source="return")
        self.assertEqual(self._move(order).status_code, 400)
        Asset.objects.filter(pk=self.mask.pk).update(status="workshop")
        self._inspect(self.half)  # eine andere bestandene Prüfung hebt die nicht bestandene nicht auf
        self.assertEqual(self._status(), "workshop")
        order = open_order(self.mask, source="return")
        self._inspect(self.two)
        self.assertEqual(self._status(), "ready")
        self.assertEqual(WorkOrder.objects.filter(closed_at__isnull=True).count(), 0)

    def test_cleaning_does_not_repair_a_defect(self):
        Asset.objects.filter(pk=self.mask.pk).update(status="defect")
        self.mask.refresh_from_db()
        order = open_order(self.mask, source="defect", title="Scheibe zerkratzt")
        cleaning = AssetInspection.objects.create(
            asset=self.mask, kind="cleaning", code="REIN", date=TODAY, result="passed"
        )
        self.assertEqual(after_inspection(cleaning), 0)
        order.refresh_from_db()
        self.assertEqual((order.closed_at, self._status()), (None, "defect"))

    def test_new_order_cannot_start_in_the_last_station(self):
        data = {"asset": self.mask.pk, "station": self.done.pk}
        self.assertEqual(self.client.post(f"{URL}work-orders/", data, format="json").status_code, 400)
        self.assertFalse(WorkOrder.objects.exists())

    # --- „Nach Einsatz prüfen“: Vermerk ohne eigene Prüfart ---------------------------------------------
    def _after_use(self, asset, day=TODAY):
        AssetInspection.objects.create(
            asset=asset, code="EINSATZ", title="Nach Einsatz prüfen", date=day, result="planned"
        )
        recompute([asset.pk])
        sync_due(self.shop)
        return WorkOrder.objects.get(asset=asset, inspection_code="EINSATZ", closed_at__isnull=True)

    def test_any_passed_inspection_completes_the_check_after_use(self):
        order = self._after_use(self.mask)
        self.assertEqual(self._move(order).status_code, 400)  # es gibt Prüfarten: Prüfung erfassen
        self._inspect(self.two, "failed")
        self.assertTrue(self.mask.schedules.filter(code="EINSATZ").exists())
        self._inspect(self.two)
        order.refresh_from_db()
        self.assertTrue(order.station.is_done)
        self.assertFalse(self.mask.schedules.filter(code="EINSATZ").exists())
        self.assertEqual(sync_due(self.shop), (0, 0))

    def test_later_inspection_from_mpf_completes_the_check_after_use(self):
        self._after_use(self.mask, in_days(-2))
        self._entry(self.two, in_days(-2), "passed")  # gleicher Tag: Reihenfolge unbekannt, bleibt offen
        self.assertEqual(sync_due(self.shop), (0, 0))
        self._entry(self.two, in_days(-1), "passed")
        self.assertEqual(sync_due(self.shop), (0, 1))
        self.assertFalse(self.mask.schedules.filter(code="EINSATZ").exists())

    def test_check_after_use_without_any_inspection_type_is_confirmed_by_hand(self):
        InspectionType.objects.filter(group=self.gas).delete()
        order = self._after_use(self.mask)
        self.assertEqual(self._move(order).status_code, 200)
        self.assertFalse(self.mask.schedules.exists())
        self.assertEqual(sync_due(self.shop), (0, 0))
        self.assertEqual(self.mask.inspections.get(code="EINSATZ").result, "passed")

    # --- Rechte und Altdaten --------------------------------------------------------------------------
    def test_moving_needs_the_right_for_the_asset(self):
        order = open_order(self.mask, source="return")
        role = Group.objects.create(name="agw")
        role.permissions.set(
            Permission.objects.filter(
                content_type__app_label="equipment",
                codename__in=["view_asset", "view_assetinspection", "add_assetinspection"],
            )
        )
        access = GroupAccess.objects.create(role=role, group=self.gas, level=GroupAccess.Level.VIEW)
        other = Department.objects.create(name="Nachbarwehr", code="nachbar")
        own, foreign = User.objects.create_user("agw"), User.objects.create_user("fremd")
        UserDepartmentRole.objects.create(user=own, department=self.department).groups.add(role)
        UserDepartmentRole.objects.create(user=foreign, department=other).groups.add(role)

        def status_for(user):
            client = APIClient(SERVER_NAME="localhost")
            if user:
                client.force_authenticate(User.objects.get(pk=user.pk))  # Rechte werden je Objekt gemerkt
            return self._move(order, client=client).status_code

        self.assertIn(status_for(None), (401, 403))
        self.assertEqual(status_for(own), 403)  # nur ansehen
        access.level = GroupAccess.Level.INSPECT
        access.save()
        self.assertEqual(status_for(foreign), 404)
        self.assertEqual(status_for(own), 200)

    def test_backfill_keeps_open_orders_open(self):
        self._entry(self.two, in_days(-180), "passed")
        self._entry(self.two, in_days(3))
        sync_due(self.shop)
        WorkOrder.objects.update(due_date=None, last_passed_on=None, planned_for=in_days(1))
        import_module("equipment.migrations.0023_backfill_workorder_due_date").backfill(apps, None)
        self.assertEqual(sync_due(self.shop), (0, 0))
        order = self._order("2J")
        self.assertEqual((order.due_date, order.planned_for), (in_days(3), in_days(1)))
