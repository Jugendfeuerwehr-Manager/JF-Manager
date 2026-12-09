"""Stammdaten: Prüfarten (Pflege, Prüfvorlage) und Auswahllisten (Pflege, Umbenennen an Stücken) samt Abgleich."""

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.test import TestCase
from rest_framework.test import APIClient

from catalogs.models import ValueListEntry
from equipment.models import Asset, AssetInspection, EquipmentGroup, InspectionType
from external_sync.models import SyncBinding, SyncJob, SyncOutboxEvent
from external_sync.mp_feuer.catalogs import apply_value_lists, delete_value

User = get_user_model()


class InspectionTypeApiTests(TestCase):
    def setUp(self):
        self.gas = EquipmentGroup.objects.get(code="GAS")
        self.admin = User.objects.create_superuser("root", "r@example.org", "x")
        self.client = APIClient(SERVER_NAME="localhost")
        self.client.force_authenticate(self.admin)
        self.job = SyncJob.objects.create(name="MPF", provider=SyncJob.Provider.MP_FEUER)

    def test_create_with_checklist_is_cleaned_and_emitted(self):
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(
                "/api/v1/equipment/inspection-types/",
                {
                    "group": "GAS",
                    "code": "LA1/2J",
                    "name": "Lungenautomat halbjährlich",
                    "kind": "inspection",
                    "interval_value": 6,
                    "interval_unit": "month",
                    "checklist": [
                        {"label": "Schließdruck", "kind": "numeric", "unit": "mbar", "min": "1", "max": "3,9"},
                        {"label": "Sichtprüfung", "kind": "boolean", "unit": "egal"},
                    ],
                },
                format="json",
            )
        self.assertEqual(response.status_code, 201, response.content)
        checklist = InspectionType.objects.get().checklist
        self.assertEqual([p["position"] for p in checklist], [1, 2])
        self.assertEqual((checklist[0]["max"], checklist[1]["unit"]), ("3.9", ""))
        event = SyncOutboxEvent.objects.get(object_type=SyncBinding.ObjectType.INSPECTION_TYPE)
        self.assertEqual(event.payload["fields"]["code"], "LA1/2J")

    def test_validation_lengths_interval_and_min_max(self):
        base = {"group": "GAS", "code": "X", "name": "Y", "kind": "inspection"}
        too_long = self.client.post(
            "/api/v1/equipment/inspection-types/", {**base, "code": "ABCDEFGHIJK"}, format="json"
        )
        self.assertIn("code", too_long.json())
        half = self.client.post("/api/v1/equipment/inspection-types/", {**base, "interval_value": 6}, format="json")
        self.assertIn("interval_value", half.json())
        wrong = self.client.post(
            "/api/v1/equipment/inspection-types/",
            {**base, "checklist": [{"label": "Druck", "kind": "numeric", "min": "5", "max": "1"}]},
            format="json",
        )
        self.assertEqual(wrong.status_code, 400)

    def test_used_type_cannot_be_deleted(self):
        inspection_type = InspectionType.objects.create(group=self.gas, code="A", name="A")
        asset = Asset.objects.create(group=self.gas, name="LA")
        AssetInspection.objects.create(asset=asset, type=inspection_type, code="A", date="2026-01-01")
        response = self.client.delete(f"/api/v1/equipment/inspection-types/{inspection_type.pk}/")
        self.assertEqual(response.status_code, 400)
        unused = InspectionType.objects.create(group=self.gas, code="B", name="B")
        self.assertEqual(self.client.delete(f"/api/v1/equipment/inspection-types/{unused.pk}/").status_code, 204)

    def test_editing_needs_permission(self):
        viewer = User.objects.create_user("v", password="x")
        role = Group.objects.create(name="viewer")
        role.permissions.set(Permission.objects.filter(codename="view_asset"))
        viewer.groups.add(role)
        client = APIClient(SERVER_NAME="localhost")
        client.force_authenticate(viewer)
        self.assertEqual(client.get("/api/v1/equipment/inspection-types/").status_code, 200)
        response = client.post(
            "/api/v1/equipment/inspection-types/",
            {"group": "GAS", "code": "Z", "name": "Z", "kind": "inspection"},
            format="json",
        )
        self.assertEqual(response.status_code, 403)


class ValueListTests(TestCase):
    def setUp(self):
        self.gso = EquipmentGroup.objects.get(code="GSO")
        self.admin = User.objects.create_superuser("root", "r@example.org", "x")
        self.client = APIClient(SERVER_NAME="localhost")
        self.client.force_authenticate(self.admin)
        self.job = SyncJob.objects.create(name="MPF", provider=SyncJob.Provider.MP_FEUER)

    def test_add_reorder_list_and_suggestions(self):
        for value in ("Strahler", "Leiter"):
            self.assertEqual(
                self.client.post(
                    "/api/v1/catalogs/values/", {"list_key": "gso_bezeichnung", "value": value}, format="json"
                ).status_code,
                201,
            )
        duplicate = self.client.post(
            "/api/v1/catalogs/values/", {"list_key": "GSO_BEZEICHNUNG", "value": "strahler"}, format="json"
        )
        self.assertEqual(duplicate.status_code, 400)
        ids = list(ValueListEntry.objects.order_by("sort_order").values_list("pk", flat=True))
        self.client.post("/api/v1/catalogs/values/reorder/", {"ids": ids[::-1]}, format="json")
        Asset.objects.create(group=self.gso, name="Strahler")
        data = self.client.get("/api/v1/catalogs/values/", {"list": "GSO_BEZEICHNUNG"}).json()
        self.assertEqual([v["value"] for v in data["values"]], ["Leiter", "Strahler"])
        self.assertEqual(data["values"][1]["used"], 1)
        self.assertEqual(data["list"]["label"], "Bezeichnungen – Sonstige Geräte")
        lists = self.client.get("/api/v1/catalogs/values/lists/").json()
        self.assertEqual(next(r for r in lists if r["key"] == "GSO_BEZEICHNUNG")["count"], 2)
        suggestions = self.client.get(
            "/api/v1/catalogs/values/suggestions/", {"keys": "GSO_BEZEICHNUNG,GSO_TYP"}
        ).json()
        self.assertEqual(suggestions, {"GSO_BEZEICHNUNG": ["Leiter", "Strahler"], "GSO_TYP": []})

    def test_rename_can_update_assets(self):
        entry = ValueListEntry.objects.create(list_key="GSO_AKTIV_GRUND", value="defekt")
        asset = Asset.objects.create(group=self.gso, name="X", status="retired", retired_reason="defekt")
        response = self.client.patch(
            f"/api/v1/catalogs/values/{entry.pk}/", {"value": "Defekt", "apply_to_assets": True}, format="json"
        )
        self.assertEqual(response.json()["assets_changed"], 1)
        asset.refresh_from_db()
        self.assertEqual(asset.retired_reason, "Defekt")

    def test_sync_in_out_and_no_echo(self):
        with self.captureOnCommitCallbacks(execute=True):
            ValueListEntry.objects.create(list_key="GSO_TYP", value="Lory X")
            result = apply_value_lists(
                self.job,
                [
                    {"external_id": "PAR_VORGABE:1", "key": "GSO_TYP", "value": "Lory X", "sort": 2},
                    {"external_id": "PAR_VORGABE:2", "key": "PER_EINHEITEN", "value": "Aktive", "sort": 1},
                ],
            )
        self.assertEqual([r["status"] for r in result["results"]], ["updated", "created"])  # vorhandener Wert verknüpft
        self.assertEqual(ValueListEntry.objects.count(), 2)
        events = SyncOutboxEvent.objects.filter(object_type=SyncBinding.ObjectType.VALUE_LIST)
        self.assertEqual(events.count(), 1)  # nur die Anlage im JF Manager, nichts aus dem Eingang
        with self.captureOnCommitCallbacks(execute=True):
            entry = ValueListEntry.objects.get(value="Aktive")
            entry.value = "Einsatzabteilung"
            entry.save()
        last = events.order_by("-pk").first()
        self.assertEqual((last.external_id, last.payload["fields"]["value"]), ("PAR_VORGABE:2", "Einsatzabteilung"))
        self.assertEqual(delete_value(self.job, "PAR_VORGABE:2")["status"], "deleted")
        self.assertFalse(ValueListEntry.objects.filter(value="Einsatzabteilung").exists())
