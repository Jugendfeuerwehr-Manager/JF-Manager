"""Phase F: Prüfung erfassen - offener Termin wird Ergebnis, Messwerte, Serienprüfung, Rechte je Gerätegruppe, Outbox."""

from datetime import date

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.test import TestCase
from rest_framework.test import APIClient

from departments.models import Department, UserDepartmentRole
from equipment.inspections import InspectionError, evaluate, record
from equipment.models import Asset, AssetInspection, EquipmentGroup, GroupAccess, InspectionReport, InspectionType
from equipment.services import recompute
from external_sync.models import SyncBinding, SyncJob, SyncOutboxEvent
from external_sync.mpf.apply import _bind

User = get_user_model()
CHECKLIST = [
    {"position": 1, "label": "Schließdruck", "kind": "numeric", "unit": "mbar", "min": "1", "max": "3.9"},
    {"position": 2, "label": "Sichtprüfung", "kind": "boolean"},
]


class InspectTests(TestCase):
    def setUp(self):
        self.department = Department.objects.create(name="Einsatz", code="einsatz")
        self.gas = EquipmentGroup.objects.get(code="GAS")
        self.kld = EquipmentGroup.objects.get(code="KLD")
        self.type = InspectionType.objects.create(
            group=self.gas,
            code="LU1/2J",
            name="Lungenautomat halbjährlich",
            interval_value=6,
            interval_unit="month",
            checklist=CHECKLIST,
        )
        self.lu = Asset.objects.create(group=self.gas, department=self.department, number="LU-1", name="Lungenautomat")
        self.jacket = Asset.objects.create(group=self.kld, department=self.department, number="J-1", name="Jacke")
        self.planned = AssetInspection.objects.create(
            asset=self.lu, type=self.type, code="lu1/2j", title="LU", date=date(2026, 12, 1), result="planned"
        )
        recompute([self.lu.pk])
        # Atemschutzgerätewart: darf GAS prüfen, Kleidung nur ansehen
        self.user = User.objects.create_user("agw", password="x", first_name="Ali", last_name="Gerät")
        role = Group.objects.create(name="agw")
        role.permissions.set(
            Permission.objects.filter(
                content_type__app_label="equipment",
                codename__in=["view_asset", "view_assetinspection", "add_assetinspection", "change_assetinspection"],
            )
        )
        GroupAccess.objects.create(role=role, group=self.gas, level=GroupAccess.Level.INSPECT)
        GroupAccess.objects.create(role=role, group=self.kld, level=GroupAccess.Level.VIEW)
        UserDepartmentRole.objects.create(user=self.user, department=self.department).groups.add(role)
        self.client = APIClient(SERVER_NAME="localhost")
        self.client.force_authenticate(self.user)

    def _inspect(self, asset, **data):
        payload = {"type": self.type.pk, "date": "2026-12-05", "result": "passed", **data}
        return self.client.post(f"/api/v1/equipment/assets/{asset.pk}/inspect/", payload, format="json")

    def test_planned_entry_becomes_result_and_next_due_follows_interval(self):
        response = self._inspect(self.lu, values={"1": "2,9", "2": True}, place="Werkstatt")
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(AssetInspection.objects.filter(asset=self.lu).count(), 1)
        self.planned.refresh_from_db()
        self.assertEqual(self.planned.result, "passed")
        self.assertEqual(self.planned.date, date(2026, 12, 5))
        self.assertEqual(self.planned.code, "LU1/2J")
        self.assertEqual(self.planned.performed_by, "Ali Gerät")
        self.assertEqual([m["ok"] for m in self.planned.measurements], [True, True])
        schedule = self.lu.schedules.get()
        self.assertEqual(schedule.due_date, date(2027, 6, 5))

    def test_types_restricted_to_articles(self):
        from equipment.models import Article

        bottle = Article.objects.create(group=self.gas, name="Atemluftflasche")
        mask = Article.objects.create(group=self.gas, name="Vollmaske")
        flask_only = InspectionType.objects.create(group=self.gas, code="FL5J", name="Flaschen-TÜV")
        flask_only.articles.set([bottle])
        url = f"/api/v1/equipment/assets/{self.lu.pk}/inspection-types/"
        codes = lambda: {row["code"] for row in self.client.get(url).json()}  # noqa: E731
        self.assertEqual(codes(), {"LU1/2J"})  # Stück ohne Artikel: nur uneingeschränkte Prüfarten
        Asset.objects.filter(pk=self.lu.pk).update(article=mask)
        self.assertEqual(codes(), {"LU1/2J"})
        Asset.objects.filter(pk=self.lu.pk).update(article=bottle)
        self.assertEqual(codes(), {"LU1/2J", "FL5J"})
        # Schon geplante Prüfart bleibt wählbar, auch wenn der Artikel nicht passt
        Asset.objects.filter(pk=self.lu.pk).update(article=mask)
        self.lu.schedules.create(code="FL5J", due_date=date(2027, 1, 1))
        self.assertEqual(codes(), {"LU1/2J", "FL5J"})

    def test_without_planned_entry_a_new_one_is_created(self):
        self.planned.delete()
        self.assertEqual(self._inspect(self.lu, values={"1": "2", "2": True}).status_code, 201)
        self.assertEqual(AssetInspection.objects.filter(asset=self.lu, result="passed").count(), 1)

    def test_failed_marks_defect_and_is_due_now(self):
        response = self._inspect(self.lu, result="failed", values={"1": "4,5"}, mark_defect=True)
        self.assertEqual(response.status_code, 201, response.content)
        self.lu.refresh_from_db()
        self.assertEqual(self.lu.status, "defect")
        self.assertEqual(self.lu.schedules.get().due_date, date(2026, 12, 5))
        self.assertFalse(response.json()["recorded"]["measurements"][0]["ok"])

    def test_group_level_decides(self):
        # Kleidung nur „ansehen“: Prüfen verboten; Prüfart einer anderen Gruppe ebenso
        jacket_type = InspectionType.objects.create(group=self.kld, code="SICHT", name="Sichtprüfung")
        response = self.client.post(
            f"/api/v1/equipment/assets/{self.jacket.pk}/inspect/",
            {"type": jacket_type.pk, "date": "2026-12-05", "result": "passed"},
            format="json",
        )
        self.assertEqual(response.status_code, 403)
        detail = self.client.get(f"/api/v1/equipment/assets/{self.lu.pk}/").json()
        self.assertEqual(detail["may"], {"change": False, "inspect": True})

    def test_types_endpoint_lists_checklist_and_due_first(self):
        InspectionType.objects.create(group=self.gas, code="ZZ", name="Andere")
        rows = self.client.get(f"/api/v1/equipment/assets/{self.lu.pk}/inspection-types/").json()
        self.assertEqual(rows[0]["code"], "LU1/2J")
        self.assertEqual(rows[0]["due_date"], "2026-12-01")
        self.assertEqual(rows[0]["checklist"][0]["label"], "Schließdruck")

    def test_bulk_records_per_asset(self):
        other = Asset.objects.create(group=self.gas, department=self.department, number="LU-2", name="Lungenautomat")
        response = self.client.post(
            "/api/v1/equipment/assets/inspect-bulk/",
            {
                "assets": [self.lu.pk, other.pk, self.jacket.pk],
                "code": "lu1/2j",
                "date": "2026-12-05",
                "result": "failed",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.content)
        statuses = [r["status"] for r in response.json()["results"]]
        self.assertEqual(statuses, ["recorded", "recorded", "error"])

    def test_passed_needs_complete_values_within_range(self):
        cases = [
            ({}, "fehlen Prüfpunkte: Schließdruck, Sichtprüfung"),
            ({"1": "2,9"}, "fehlen Prüfpunkte: Sichtprüfung"),
            ({"1": "4,5", "2": True}, "Nicht in Ordnung: Schließdruck"),
            ({"1": "2,9", "2": False}, "Nicht in Ordnung: Sichtprüfung"),
            ({"1": "NaN", "2": True}, "keine Zahl"),
        ]
        for values, message in cases:
            with self.subTest(values=values):
                response = self._inspect(self.lu, values=values)
                self.assertEqual(response.status_code, 400)
                self.assertIn(message, str(response.json()["detail"]))
        self.planned.refresh_from_db()
        self.assertEqual(self.planned.result, "planned")
        # „Nicht bestanden“ geht auch unvollständig: Ein Mangel genügt
        self.assertEqual(self._inspect(self.lu, result="failed").status_code, 201)

    def test_bulk_passed_without_values_is_rejected_per_asset(self):
        payload = {"assets": [self.lu.pk], "code": "lu1/2j", "date": "2026-12-05", "result": "passed"}
        response = self.client.post("/api/v1/equipment/assets/inspect-bulk/", payload, format="json")
        [row] = response.json()["results"]
        self.assertEqual(row["status"], "error")
        self.assertIn("Schließdruck", row["error"])
        self.planned.refresh_from_db()
        self.assertEqual(self.planned.result, "planned")

    def test_report_replaces_missing_but_not_wrong_values(self):
        report = InspectionReport.objects.create(name="Bericht.pdf", sha1="a" * 40)
        args = {"inspection_type": self.type, "date": date(2026, 12, 5), "result": "passed", "report": report}
        with self.assertRaises(InspectionError):
            record(self.lu, self.user, values={"1": "9"}, **args)
        self.assertEqual(record(self.lu, self.user, **args).result, "passed")

    def test_evaluate_ranges_and_decimal_comma(self):
        rows = evaluate(CHECKLIST, {"1": "0,9", "2": "nein"})
        self.assertEqual([r["ok"] for r in rows], [False, False])
        self.assertEqual(rows[0]["value"], "0.9")


class InspectOutboxTests(TestCase):
    def setUp(self):
        self.job = SyncJob.objects.create(name="MPF", provider=SyncJob.Provider.MPF)
        self.gas = EquipmentGroup.objects.get(code="GAS")
        self.type = InspectionType.objects.create(group=self.gas, code="LU", name="Lungenautomat")
        self.asset = Asset.objects.create(group=self.gas, number="1", name="LA")
        self.local = Asset.objects.create(group=self.gas, number="2", name="lokal")
        _bind(self.job, SyncBinding.ObjectType.ASSET, "GAS_STAMM:A1", self.asset)
        _bind(self.job, SyncBinding.ObjectType.INSPECTION_TYPE, "PAR_PRUEF:T1", self.type)
        self.user = User.objects.create_superuser("admin", "a@example.org", "x")

    def test_recorded_inspection_is_emitted_with_type_and_sign(self):
        with self.captureOnCommitCallbacks(execute=True):
            record(self.asset, self.user, inspection_type=self.type, date=date(2026, 12, 5), result="passed")
            record(self.local, self.user, inspection_type=self.type, date=date(2026, 12, 5), result="passed")
        [event] = SyncOutboxEvent.objects.filter(object_type="asset_inspection")
        fields = event.payload["fields"]
        self.assertEqual(fields["asset_external_id"], "GAS_STAMM:A1")
        self.assertEqual(fields["type_external_id"], "PAR_PRUEF:T1")
        self.assertEqual(fields["sign"], "JFM")  # Konto nicht mit MPF verknüpft
        self.assertEqual(fields["result"], "passed")
