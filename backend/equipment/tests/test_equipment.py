"""Geräte & PSA: Fälligkeitsregel (wie MP-FEUER), Abgleich aus MP-FEUER, Fälligkeitsliste, Finden und Ausgabe."""

from datetime import date

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group as AuthGroup
from django.contrib.auth.models import Permission
from django.test import TestCase
from rest_framework.test import APIClient

from departments.models import UserDepartmentRole
from equipment.models import Asset, AssetInspection, EquipmentGroup, InspectionSchedule, InspectionType
from equipment.services import add_interval, bucket_for, recompute
from external_sync.models import SyncJob, SyncOutboxEvent
from external_sync.mp_feuer.apply import apply_upsert, ensure_department
from external_sync.mp_feuer.equipment import (
    apply_assets,
    apply_inspection_types,
    apply_inspections,
    delete_equipment,
)

User = get_user_model()
TODAY = date(2026, 12, 5)


class DueRuleTests(TestCase):
    def setUp(self):
        self.group = EquipmentGroup.objects.get(code="KLD")
        self.yearly = InspectionType.objects.create(
            group=self.group, code="T", name="Turnusprüfung", interval_value=1, interval_unit="year"
        )
        self.asset = Asset.objects.create(group=self.group, name="Einsatzjacke", number="0175")

    def _inspection(self, day, result="passed", code="T", **extra):
        return AssetInspection.objects.create(
            asset=self.asset, type=self.yearly if code == "T" else None, code=code, date=day, result=result, **extra
        )

    def test_open_follow_up_entry_is_the_due_date(self):
        self._inspection(date(2026, 1, 24))
        self._inspection(date(2027, 1, 24), result="planned")
        recompute([self.asset.pk])
        schedule = InspectionSchedule.objects.get(asset=self.asset)
        self.assertEqual(schedule.due_date, date(2027, 1, 24))
        self.assertEqual(schedule.last_date, date(2026, 1, 24))

    def test_codes_are_compared_case_insensitively_like_mp_feuer(self):
        self._inspection(date(2015, 5, 5), code="hu")
        self._inspection(date(2024, 5, 5), code="HU")
        self._inspection(date(2026, 5, 5), code="HU", result="planned")
        recompute([self.asset.pk])
        self.assertEqual(list(InspectionSchedule.objects.values_list("due_date", flat=True)), [date(2026, 5, 5)])

    def test_valid_until_then_interval_then_nothing(self):
        self._inspection(date(2025, 3, 1), valid_until=date(2026, 9, 30))
        recompute([self.asset.pk])
        self.assertEqual(InspectionSchedule.objects.get(asset=self.asset).due_date, date(2026, 9, 30))

        AssetInspection.objects.all().delete()
        self._inspection(date(2025, 3, 31))
        recompute([self.asset.pk])
        self.assertEqual(InspectionSchedule.objects.get(asset=self.asset).due_date, date(2026, 3, 31))

        AssetInspection.objects.all().delete()
        self._inspection(date(2025, 3, 31), code="GnG")  # „nach Gebrauch“: kein Intervall
        recompute([self.asset.pk])
        self.assertFalse(InspectionSchedule.objects.exists())

    def test_failed_inspection_is_due_immediately_and_retired_assets_have_no_dates(self):
        self._inspection(date(2026, 11, 2), result="failed")
        recompute([self.asset.pk])
        self.assertEqual(InspectionSchedule.objects.get(asset=self.asset).due_date, date(2026, 11, 2))
        self.asset.status = Asset.Status.RETIRED
        self.asset.save()
        recompute([self.asset.pk])
        self.assertFalse(InspectionSchedule.objects.exists())

    def test_buckets_and_month_end(self):
        self.assertEqual(bucket_for(date(2026, 12, 4), TODAY), "overdue")
        self.assertEqual(bucket_for(date(2026, 12, 12), TODAY), "7")
        self.assertEqual(bucket_for(date(2027, 1, 4), TODAY), "30")
        self.assertEqual(bucket_for(date(2027, 3, 5), TODAY), "90")
        self.assertEqual(bucket_for(date(2027, 3, 6), TODAY), "later")
        self.assertEqual(add_interval(date(2024, 8, 31), 6, "month"), date(2025, 2, 28))


class EquipmentSyncTests(TestCase):
    def setUp(self):
        self.job = SyncJob.objects.create(name="MPF", provider=SyncJob.Provider.MP_FEUER, enabled=True)
        self.department_id = ensure_department(self.job, source_key="PER:a", name="Einsatz", kind="einsatz")[
            "department_id"
        ]
        self.member_id = apply_upsert(
            self.job,
            "member",
            "PER:p1",
            {
                "name": "Lena",
                "lastname": "Hoffmann",
                "birthday": "1995-02-01",
                "gender": "female",
                "joined": "2012-01-01",
            },
            department_id=self.department_id,
        )["jfm_id"]
        apply_inspection_types(
            self.job,
            [
                {
                    "external_id": "PAR_PRUEF:t",
                    "group": "KLD",
                    "code": "T",
                    "name": "Turnusprüfung",
                    "interval_value": 1,
                    "interval_unit": "year",
                },
                {"external_id": "PAR_PRUEF:w", "group": "KLD", "code": "W", "name": "Waschen", "kind": "cleaning"},
            ],
        )

    def _assets(self):
        return apply_assets(
            self.job,
            [
                {
                    "external_id": "FZG_STAMM:v1",
                    "group": "FZG",
                    "department_id": self.department_id,
                    "fields": {"number": "9", "name": "HLF20", "plate": "HD-FL 461"},
                },
                {
                    "external_id": "KLD_STAMM:k1",
                    "group": "KLD",
                    "department_id": self.department_id,
                    "member_external_id": "PER:p1",
                    "fields": {
                        "number": "0175",
                        "name": "Einsatz Jacke",
                        "size": "L-2",
                        "barcode": "25129793",
                        "assigned_since": "2024-03-12",
                    },
                },
                {
                    "external_id": "GSO_STAMM:g1",
                    "group": "GSO",
                    "department_id": self.department_id,
                    "vehicle_external_id": "FZG_STAMM:v1",
                    "fields": {"number": "17", "name": "Hebekissen", "compartment": "G3"},
                },
            ],
        )

    def test_assets_with_person_and_vehicle_assignment(self):
        result = self._assets()
        self.assertEqual(result["applied"], 3)
        jacket = Asset.objects.get(number="0175")
        self.assertEqual(jacket.member_id, self.member_id)
        self.assertEqual(jacket.group.kind, EquipmentGroup.Kind.PSA)
        cushion = Asset.objects.get(number="17")
        self.assertEqual(cushion.vehicle.name, "HLF20")
        self.assertEqual(cushion.place_label, "HLF20 · G3")
        # erneut senden: keine Dubletten, keine Ausgangsereignisse (Echo-Schutz)
        self._assets()
        self.assertEqual(Asset.objects.count(), 3)
        self.assertFalse(SyncOutboxEvent.objects.filter(object_type="asset").exists())

    def test_inspections_build_schedule_and_deletes(self):
        self._assets()
        result = apply_inspections(
            self.job,
            [
                {
                    "external_id": "KLD_PRUEF:1",
                    "asset_external_id": "KLD_STAMM:k1",
                    "type_external_id": "PAR_PRUEF:t",
                    "fields": {
                        "code": "T",
                        "title": "Turnusprüfung",
                        "date": "2026-01-24",
                        "result": "passed",
                        "performed_by": "NH",
                    },
                },
                {
                    "external_id": "KLD_PRUEF:2",
                    "asset_external_id": "KLD_STAMM:k1",
                    "type_external_id": "PAR_PRUEF:t",
                    "fields": {"code": "T", "title": "Turnusprüfung", "date": "2027-01-24", "result": "planned"},
                },
                {
                    "external_id": "KLD_PRUEF:3",
                    "asset_external_id": "KLD_STAMM:unbekannt",
                    "fields": {"code": "T", "date": "2027-01-24"},
                },
            ],
        )
        self.assertEqual(result["applied"], 2)
        self.assertEqual(result["results"][2]["status"], "error")
        schedule = InspectionSchedule.objects.get()
        self.assertEqual(schedule.due_date, date(2027, 1, 24))

        delete_equipment(self.job, "asset_inspection", "KLD_PRUEF:2")
        self.assertEqual(InspectionSchedule.objects.get().due_date, date(2027, 1, 24))  # aus dem Intervall
        self.assertEqual(delete_equipment(self.job, "asset", "KLD_STAMM:k1")["status"], "archived")
        self.assertFalse(InspectionSchedule.objects.exists())

    def test_handing_out_in_jfm_is_reported_to_mp_feuer(self):
        self._assets()
        jacket = Asset.objects.get(number="0175")
        admin = User.objects.create_superuser("admin", "admin@example.org", "pw")
        client = APIClient()
        client.force_authenticate(admin)
        with self.captureOnCommitCallbacks(execute=True):
            response = client.post(f"/api/v1/equipment/assets/{jacket.pk}/release/")
        self.assertEqual(response.status_code, 200, response.content)
        event = SyncOutboxEvent.objects.get(object_type="asset")
        self.assertEqual(event.external_id, "KLD_STAMM:k1")
        self.assertEqual(event.payload["fields"]["member_external_id"], "")
        with self.captureOnCommitCallbacks(execute=True):
            client.post(
                f"/api/v1/equipment/assets/{jacket.pk}/assign/", {"member": self.member_id, "date": "2026-12-05"}
            )
        event = SyncOutboxEvent.objects.filter(object_type="asset").latest("id")
        self.assertEqual(event.payload["fields"]["member_external_id"], "PER:p1")
        self.assertEqual(event.payload["fields"]["assigned_since"], "2026-12-05")


class DueListApiTests(TestCase):
    def setUp(self):
        self.department = ensure_department(
            SyncJob.objects.create(name="MPF", provider=SyncJob.Provider.MP_FEUER),
            source_key="PER:a",
            name="Einsatz",
            kind="einsatz",
        )["department_id"]
        kld = EquipmentGroup.objects.get(code="KLD")
        gas = EquipmentGroup.objects.get(code="GAS")
        self.vehicle = Asset.objects.create(
            group=EquipmentGroup.objects.get(code="FZG"), name="HLF20", department_id=self.department
        )
        rows = [
            (kld, "Einsatzjacke", "0175", "111", date(2026, 11, 1)),  # überfällig
            (kld, "Einsatzhose", "0121", "222", date(2026, 12, 8)),  # 7 Tage
            (gas, "Vollmaske", "M-12", "333", date(2026, 12, 30)),  # 30 Tage
            (gas, "Atemluftflasche", "F-3", "444", date(2027, 5, 1)),  # später
        ]
        for group, name, number, barcode, due in rows:
            asset = Asset.objects.create(
                group=group,
                name=name,
                number=number,
                barcode=barcode,
                department_id=self.department,
                vehicle=self.vehicle if group == gas else None,
                compartment="G1" if group == gas else "",
            )
            AssetInspection.objects.create(asset=asset, code="T", title="Turnusprüfung", date=due, result="planned")
            recompute([asset.pk])
        self.keeper = User.objects.create_user("geraetewart", "gw@example.org", "pw")
        role = AuthGroup.objects.create(name="gw")
        role.permissions.set(
            Permission.objects.filter(
                content_type__app_label="equipment", codename__in=["view_asset", "change_asset", "view_assetinspection"]
            )
        )
        assignment = UserDepartmentRole.objects.create(user=self.keeper, department_id=self.department)
        assignment.groups.add(role)
        self.client = APIClient()
        self.client.force_authenticate(self.keeper)

    def test_summary_kpis_sections_and_facets(self):
        data = self.client.get("/api/v1/equipment/due/summary/", {"today": TODAY.isoformat()}).json()
        kpis = {k["key"]: k["count"] for k in data["kpis"]}
        self.assertEqual(kpis, {"overdue": 1, "7": 1, "30": 2, "90": 2})
        self.assertEqual(data["total"], 4)
        self.assertEqual({f["value"]: f["count"] for f in data["facets"]["group"]}, {"KLD": 2, "GAS": 2})

        by_location = self.client.get(
            "/api/v1/equipment/due/summary/", {"today": TODAY.isoformat(), "group_by": "location"}
        ).json()
        self.assertEqual(
            [(s["label"], s["count"]) for s in by_location["sections"]], [("HLF20 · G1", 2), ("Ohne Standort", 2)]
        )

    def test_list_filters_by_bucket_and_search(self):
        rows = self.client.get("/api/v1/equipment/due/", {"today": TODAY.isoformat(), "bucket": "30"}).json()["results"]
        self.assertEqual([r["asset"]["name"] for r in rows], ["Einsatzhose", "Vollmaske"])
        rows = self.client.get("/api/v1/equipment/due/", {"today": TODAY.isoformat(), "q": "maske"}).json()["results"]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["section"]["key"], "30")
        # Zeilen kommen in Abschnittsreihenfolge (Fahrzeug vor „ohne Standort“), auch bei leeren Werten
        rows = self.client.get("/api/v1/equipment/due/", {"today": TODAY.isoformat(), "group_by": "location"}).json()[
            "results"
        ]
        self.assertEqual(
            [r["section"]["label"] for r in rows], ["HLF20 · G1", "HLF20 · G1", "Ohne Standort", "Ohne Standort"]
        )

    def test_lookup_by_barcode_and_visibility(self):
        response = self.client.get("/api/v1/equipment/assets/lookup/", {"code": "333"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["name"], "Vollmaske")
        self.assertEqual(response.json()["place_label"], "HLF20 · G1")
        self.assertEqual(self.client.get("/api/v1/equipment/assets/lookup/", {"code": "nix"}).status_code, 404)

        outsider = User.objects.create_user("aussen", "a@example.org", "pw")
        client = APIClient()
        client.force_authenticate(outsider)
        self.assertEqual(client.get("/api/v1/equipment/due/").status_code, 403)
        self.assertEqual(client.get("/api/v1/equipment/assets/").json()["count"], 0)

    def test_csv_export_is_sorted_as_walking_route(self):
        response = self.client.get("/api/v1/equipment/due/export/", {"today": TODAY.isoformat()})
        lines = response.content.decode("utf-8-sig").strip().splitlines()
        self.assertTrue(lines[0].startswith("Fällig;Prüfung"))
        self.assertEqual(len(lines), 5)
