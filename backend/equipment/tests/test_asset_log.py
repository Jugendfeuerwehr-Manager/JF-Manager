"""Zuteilungsprotokoll ``<G>_PROTO`` aus MPF: übernehmen, aktualisieren, gelöschte entfernen, am Stück anzeigen."""

from datetime import date

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from equipment.models import Asset, AssetLogEntry, EquipmentGroup
from external_sync.models import SyncBinding, SyncJob, SyncOutboxEvent
from external_sync.mpf.apply import _bind
from external_sync.mpf.asset_log import apply_asset_log


def _item(external_id="KLD_PROTO:p1", kind="assign", **fields):
    return {
        "external_id": external_id,
        "asset_external_id": "KLD_STAMM:j1",
        "fields": {"kind": kind, "category": "Zuteilung", "date": "2026-09-29", "text": "Jeck Alexandra",
                   "info": "Personal | Nr: 14 | Jeck Alexandra", "hdz": "NH", **fields},
    }


class AssetLogTests(TestCase):
    def setUp(self):
        self.job = SyncJob.objects.create(name="MPF", provider=SyncJob.Provider.MPF, enabled=True)
        self.jacket = Asset.objects.create(group=EquipmentGroup.objects.get(code="KLD"), number="J-1", name="Jacke")
        _bind(self.job, SyncBinding.ObjectType.ASSET, "KLD_STAMM:j1", self.jacket)

    def test_mirror_update_and_delete(self):
        SyncOutboxEvent.objects.all().delete()
        result = apply_asset_log(self.job, [_item(), _item("KLD_PROTO:p2", kind="return", category="Rückgabe")])
        self.assertEqual([r["status"] for r in result["results"]], ["created", "created"])
        self.assertEqual(self.jacket.log_entries.count(), 2)
        apply_asset_log(self.job, [_item(text="Jeck A.")])
        self.assertEqual(AssetLogEntry.objects.get(external_id="KLD_PROTO:p1").text, "Jeck A.")
        self.assertEqual(apply_asset_log(self.job, [], deleted=["KLD_PROTO:p2"])["deleted"], 1)
        self.assertEqual(list(self.jacket.log_entries.values_list("kind", flat=True)), ["assign"])
        self.assertFalse(SyncOutboxEvent.objects.exists())  # reiner Spiegel, kein Echo

    def test_unbound_asset_is_reported(self):
        item = _item()
        item["asset_external_id"] = "KLD_STAMM:unknown"
        self.assertEqual(apply_asset_log(self.job, [item])["results"][0]["status"], "error")

    def test_shown_in_asset_detail(self):
        apply_asset_log(self.job, [_item(), _item("KLD_PROTO:p0", kind="return", date="2026-01-02")])
        client = APIClient(SERVER_NAME="localhost")
        client.force_authenticate(get_user_model().objects.create_superuser("root", "r@example.org", "x"))
        log = client.get(f"/api/v1/equipment/assets/{self.jacket.pk}/").json()["allocation_log"]
        self.assertEqual([(e["kind"], e["date"]) for e in log], [("assign", "2026-09-29"), ("return", "2026-01-02")])
        self.assertEqual(log[0]["hdz"], "NH")
        self.assertEqual(date.fromisoformat(log[1]["date"]), date(2026, 1, 2))
