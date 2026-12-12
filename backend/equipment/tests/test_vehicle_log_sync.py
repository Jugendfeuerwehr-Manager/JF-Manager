"""Fahrzeug-Logbuch ↔ MPF (FZG_FAHRT/TANK/BETRIEB/MANGEL): Eingang, Ausgang, Löschen, kein Echo."""

from datetime import time

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from equipment.models import Asset, VehicleLogEntry
from external_sync.models import SyncBinding, SyncJob, SyncOutboxEvent
from external_sync.mpf.apply import bind_existing, ensure_department
from external_sync.mpf.equipment import apply_assets
from external_sync.mpf.vehicle_log import apply_vehicle_log, delete_vehicle_log


class VehicleLogSyncTests(TestCase):
    def setUp(self):
        self.job = SyncJob.objects.create(name="MPF", provider=SyncJob.Provider.MPF, enabled=True)
        department = ensure_department(self.job, source_key="PER:a", name="Einsatz", kind="einsatz")["department_id"]
        apply_assets(
            self.job,
            [
                {
                    "external_id": "FZG_STAMM:v1",
                    "group": "FZG",
                    "department_id": department,
                    "fields": {"number": "9", "name": "HLF20", "plate": "HD-FL 461"},
                }
            ],
        )
        self.vehicle = Asset.objects.get(number="9")
        self.client = APIClient()
        self.client.force_authenticate(get_user_model().objects.create_superuser("admin", "a@example.org", "pw-long-1"))

    def _incoming(self):
        return apply_vehicle_log(
            self.job,
            [
                {
                    "external_id": "FZG_FAHRT:f1",
                    "asset_external_id": "FZG_STAMM:v1",
                    "fields": {
                        "kind": "trip",
                        "date": "2026-12-01",
                        "time_from": "18:30",
                        "purpose": "Übungsdienst",
                        "driver": "L. Hoffmann",
                        "km_start": 12000,
                        "km_end": 12042,
                        "origin": "Gerätehaus",
                        "destination": "Übungsplatz",
                    },
                },
                {
                    "external_id": "FZG_TANK:t1",
                    "asset_external_id": "FZG_STAMM:v1",
                    "fields": {
                        "kind": "fuel",
                        "date": "2026-12-02",
                        "liters": "61.40",
                        "cost": "98.20",
                        "fuel_type": "Diesel",
                    },
                },
                {
                    "external_id": "FZG_MANGEL:m1",
                    "asset_external_id": "FZG_STAMM:v1",
                    "fields": {
                        "kind": "defect",
                        "date": "2026-12-03",
                        "purpose": "Blaulicht hinten links",
                        "urgent": True,
                    },
                },
                {"external_id": "FZG_FAHRT:x", "asset_external_id": "FZG_STAMM:unbekannt", "fields": {"kind": "trip"}},
            ],
        )

    def test_incoming_entries_without_echo(self):
        result = self._incoming()
        self.assertEqual(result["applied"], 3)
        self.assertEqual(result["results"][3]["status"], "error")
        trip = VehicleLogEntry.objects.get(kind="trip")
        self.assertEqual((trip.vehicle_id, trip.time_from, trip.km_end), (self.vehicle.pk, time(18, 30), 12042))
        self.assertTrue(VehicleLogEntry.objects.get(kind="defect").urgent)
        self.assertFalse(SyncOutboxEvent.objects.filter(object_type="vehicle_log").exists())
        # erneut: keine Dubletten
        self.assertEqual(self._incoming()["results"][0]["status"], "updated")
        self.assertEqual(VehicleLogEntry.objects.count(), 3)

    def test_jfm_entries_go_out_and_deletes_follow(self):
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(
                "/api/v1/equipment/vehicle-log/",
                {"vehicle": self.vehicle.pk, "kind": "defect", "date": "2026-12-05", "purpose": "Reifen vorne rechts"},
                format="json",
            )
        self.assertEqual(response.status_code, 201, response.content)
        event = SyncOutboxEvent.objects.get(object_type="vehicle_log")
        fields = event.payload["fields"]
        self.assertEqual((fields["table"], fields["asset_external_id"]), ("FZG_MANGEL", "FZG_STAMM:v1"))
        self.assertEqual(fields["purpose"], "Reifen vorne rechts")

        # Connector bindet die neue MPF-Zeile; Behoben im JF Manager → Änderung, Löschen → Löschereignis
        entry_id = response.json()["id"]
        bind_existing(self.job, "vehicle_log", entry_id, "FZG_MANGEL:new")
        with self.captureOnCommitCallbacks(execute=True):
            self.client.patch(f"/api/v1/equipment/vehicle-log/{entry_id}/", {"resolved": True}, format="json")
        update = SyncOutboxEvent.objects.filter(object_type="vehicle_log").latest("id")
        self.assertEqual((update.external_id, update.payload["fields"]["resolved"]), ("FZG_MANGEL:new", True))
        with self.captureOnCommitCallbacks(execute=True):
            self.assertEqual(self.client.delete(f"/api/v1/equipment/vehicle-log/{entry_id}/").status_code, 204)
        deleted = SyncOutboxEvent.objects.filter(object_type="vehicle_log").latest("id")
        self.assertEqual((deleted.operation, deleted.external_id), ("delete", "FZG_MANGEL:new"))
        self.assertFalse(SyncBinding.objects.filter(object_type="vehicle_log").exists())  # keine verwaiste Bindung

    def test_deleted_in_mpf(self):
        self._incoming()
        self.assertEqual(
            delete_vehicle_log(self.job, "FZG_TANK:t1")["status"],
            "deleted",
        )
        self.assertFalse(VehicleLogEntry.objects.filter(kind="fuel").exists())
        self.assertFalse(SyncBinding.objects.filter(external_id="FZG_TANK:t1").exists())

    def test_defect_needs_a_description(self):
        response = self.client.post(
            "/api/v1/equipment/vehicle-log/",
            {"vehicle": self.vehicle.pk, "kind": "defect", "date": "2026-12-05"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
