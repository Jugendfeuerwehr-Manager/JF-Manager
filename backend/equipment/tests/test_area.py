"""Bereich Geräte & PSA: Übersicht, Bestand (Facetten, Mehrfachaktionen), Fahrzeuge, Beladungskontrolle, Prüfbericht."""

import tempfile
import zlib
from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from equipment import reports
from equipment.models import Asset, AssetInspection, EquipmentGroup, InspectionReport, InspectionType
from equipment.services import recompute
from external_sync.models import SyncBinding, SyncJob, SyncOutboxEvent
from external_sync.mpf.apply import _bind
from members.models import Member

User = get_user_model()
URL = "/api/v1/equipment/"


def pdf_with(lines, compress=True):
    """Kleines Text-PDF (ein Content-Stream) für den eingebauten Leser."""
    content = "\n".join(f"BT /F1 10 Tf 50 {700 - i * 14} Td ({line}) Tj ET" for i, line in enumerate(lines)).encode()
    stream = zlib.compress(content) if compress else content
    filter_entry = b" /Filter /FlateDecode" if compress else b""
    return (
        b"%PDF-1.4\n1 0 obj\n<< /Length "
        + str(len(stream)).encode()
        + filter_entry
        + b" >>\nstream\n"
        + stream
        + b"\nendstream\nendobj\n%%EOF\n"
    )


class AreaTests(TestCase):
    def setUp(self):
        self.kld = EquipmentGroup.objects.get(code="KLD")
        self.gso = EquipmentGroup.objects.get(code="GSO")
        self.fzg = EquipmentGroup.objects.get(code="FZG")
        self.hlf = Asset.objects.create(group=self.fzg, name="HLF 20", plate="HD-FL 461")
        self.jacket = Asset.objects.create(group=self.kld, name="Einsatzjacke", number="J1", barcode="30001234")
        self.trousers = Asset.objects.create(group=self.kld, name="Einsatzhose", number="H1", barcode="30005678")
        self.ladder = Asset.objects.create(
            group=self.gso, name="Leiter", number="L1", vehicle=self.hlf, compartment="G4", status="defect"
        )
        self.old = Asset.objects.create(group=self.gso, name="Strahler", retire_by=date.today() - timedelta(days=1))
        self.type = InspectionType.objects.create(
            group=self.kld, code="SICHT", name="Sichtprüfung", interval_value=1, interval_unit="year"
        )
        AssetInspection.objects.create(
            asset=self.jacket, type=self.type, code="SICHT", date=date.today() - timedelta(days=3), result="planned"
        )
        recompute([self.jacket.pk])
        self.admin = User.objects.create_superuser("root", "r@example.org", "x")
        self.client = APIClient(SERVER_NAME="localhost")
        self.client.force_authenticate(self.admin)

    def test_overview_counts_work_and_groups(self):
        data = self.client.get(f"{URL}overview/").json()
        todos = {t["key"]: t["count"] for t in data["todos"]}
        self.assertEqual((todos["overdue"], todos["broken"], todos["retire"]), (1, 1, 1))
        kld = next(g for g in data["groups"] if g["code"] == "KLD")
        self.assertEqual((kld["total"], kld["overdue"]), (2, 1))
        self.assertEqual(data["vehicles"][0]["loaded"], 1)

    def test_stock_facets_and_place_filter(self):
        facets = self.client.get(f"{URL}assets/facets/", {"group": "GSO"}).json()
        self.assertEqual(facets["total"], 2)
        self.assertEqual({o["value"]: o["count"] for o in facets["place"]}["vehicle"], 1)
        listed = self.client.get(f"{URL}assets/", {"place": "vehicle"}).json()
        self.assertEqual([r["id"] for r in listed["results"]], [self.ladder.pk])
        due = self.client.get(f"{URL}assets/", {"retire_due": "1"}).json()
        self.assertEqual([r["id"] for r in due["results"]], [self.old.pk])

    def test_bulk_load_status_and_retire(self):
        member = Member.objects.create(name="Max", lastname="M")
        self.jacket.member = member
        self.jacket.save()
        response = self.client.post(
            f"{URL}assets/bulk/",
            {"assets": [self.jacket.pk, self.hlf.pk], "action": "load", "vehicle": self.hlf.pk, "compartment": "G1"},
            format="json",
        )
        self.assertEqual(response.json()["done"], 1)  # das Fahrzeug selbst wird nicht verladen
        self.jacket.refresh_from_db()
        self.assertEqual((self.jacket.vehicle, self.jacket.compartment, self.jacket.member), (self.hlf, "G1", None))
        self.client.post(
            f"{URL}assets/bulk/", {"assets": [self.ladder.pk], "action": "status", "status": "ready"}, format="json"
        )
        self.ladder.refresh_from_db()
        self.assertEqual(self.ladder.status, "ready")
        self.client.post(
            f"{URL}assets/bulk/", {"assets": [self.jacket.pk], "action": "retire", "reason": "Alter"}, format="json"
        )
        self.jacket.refresh_from_db()
        self.assertEqual(
            (self.jacket.status, self.jacket.retired_reason, self.jacket.vehicle), ("retired", "Alter", None)
        )
        self.assertFalse(self.jacket.schedules.exists())

    def test_load_check_failed_stays_due_and_is_not_synced(self):
        job = SyncJob.objects.create(name="MPF", provider=SyncJob.Provider.MPF)
        _bind(job, SyncBinding.ObjectType.ASSET, "FZG_STAMM:V1", self.hlf)
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(
                f"{URL}assets/{self.hlf.pk}/load-check/", {"missing": [self.ladder.pk]}, format="json"
            )
        self.assertEqual(response.status_code, 201, response.content)
        self.assertIn("Fehlt: Leiter L1 (G4)", response.json()["inspection"]["notes"])
        self.assertEqual(self.hlf.schedules.get().code, "BELADUNG")
        self.assertFalse(SyncOutboxEvent.objects.filter(object_type=SyncBinding.ObjectType.ASSET_INSPECTION).exists())
        self.client.post(f"{URL}assets/{self.hlf.pk}/load-check/", {"missing": []}, format="json")
        self.assertFalse(self.hlf.schedules.exists())

    def test_vehicle_details_and_fuel_pin(self):
        response = self.client.patch(
            f"{URL}assets/{self.hlf.pk}/",
            {
                "details": {"call_sign": "Florian Laudenbach 1/46", "crew": "9", "length": "7,9", "unknown": "x"},
                "fuel_pin": "4711",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.hlf.refresh_from_db()
        self.assertEqual(self.hlf.details, {"call_sign": "Florian Laudenbach 1/46", "crew": 9, "length": 7.9})
        self.assertTrue(response.json()["has_fuel_pin"])
        self.assertNotIn("4711", response.content.decode())  # PIN nur auf Abruf
        pin = self.client.get(f"{URL}assets/{self.hlf.pk}/fuel-pin/")
        self.assertEqual((pin.json()["fuel_pin"], pin["Cache-Control"]), ("4711", "no-store"))
        self.assertEqual(
            self.client.patch(f"{URL}assets/{self.jacket.pk}/", {"fuel_pin": "1"}, format="json").status_code, 400
        )
        from django.db import connection

        with connection.cursor() as cursor:  # verschlüsselt in der Datenbank
            cursor.execute("select fuel_pin from equipment_asset where id = %s", [self.hlf.pk])
            self.assertNotIn("4711", cursor.fetchone()[0])

    def test_medical_device_details(self):
        gmp = EquipmentGroup.objects.get(code="GMP")  # Startwert aus der Migration
        board = Asset.objects.create(group=gmp, name="Rettungsbrett")
        response = self.client.patch(
            f"{URL}assets/{board.pk}/",
            {"details": {"ce_number": "0123", "device_class": "I", "call_sign": "nur Fahrzeug"}},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.content)
        board.refresh_from_db()
        self.assertEqual(board.details, {"ce_number": "0123", "device_class": "I"})
        self.assertIn("ce_number", [f["key"] for f in response.json()["vehicle_fields"]])
        too_long = self.client.patch(f"{URL}assets/{board.pk}/", {"details": {"ce_number": "12345"}}, format="json")
        self.assertEqual(too_long.status_code, 400)
        self.assertEqual(
            self.client.patch(f"{URL}assets/{self.ladder.pk}/", {"details": {"crew": 1}}, format="json").status_code,
            400,
        )
        job = SyncJob.objects.create(name="MPF", provider=SyncJob.Provider.MPF)
        _bind(job, SyncBinding.ObjectType.ASSET, "GMP_STAMM:M1", board)
        with self.captureOnCommitCallbacks(execute=True):
            board.details = {"ce_number": "0124"}
            board.save()
        event = SyncOutboxEvent.objects.get(object_type=SyncBinding.ObjectType.ASSET)
        self.assertEqual(event.payload["fields"]["details"], {"ce_number": "0124"})

    def test_fuel_pin_never_in_outbox(self):
        job = SyncJob.objects.create(name="MPF", provider=SyncJob.Provider.MPF)
        _bind(job, SyncBinding.ObjectType.ASSET, "FZG_STAMM:V1", self.hlf)
        with self.captureOnCommitCallbacks(execute=True):
            self.hlf.fuel_pin = "4711"
            self.hlf.details = {"crew": 9}
            self.hlf.save()
        event = SyncOutboxEvent.objects.get(object_type=SyncBinding.ObjectType.ASSET)
        self.assertNotIn("4711", str(event.payload))
        self.assertEqual(event.payload["fields"]["details"], {"crew": 9})
        from external_sync.mpf.equipment import asset_secret

        self.assertEqual(asset_secret(job, self.hlf.pk), {"fuel_pin": "4711"})

    def test_inspection_detail_and_documents(self):
        inspection = self.jacket.inspections.get()
        upload = SimpleUploadedFile("protokoll.pdf", b"%PDF-1.4\n%%EOF\n", content_type="application/pdf")
        with override_settings(MEDIA_ROOT=tempfile.mkdtemp()):
            created = self.client.post(
                f"{URL}inspections/{inspection.pk}/attachments/", {"file": upload}, format="multipart"
            )
            self.assertEqual(created.status_code, 201, created.content)
            file_id = created.json()["attachments"][0]["id"]
            detail = self.client.get(f"{URL}inspections/{inspection.pk}/").json()
            self.assertEqual((detail["attachments"][0]["name"], detail["may_attach"]), ("protokoll.pdf", True))
            self.assertEqual(
                self.client.get(f"{URL}inspections/{inspection.pk}/attachments/{file_id}/").status_code, 200
            )
            asset = self.client.get(f"{URL}assets/{self.jacket.pk}/").json()
            self.assertEqual(asset["inspections"][0]["attachment_count"], 1)
            self.assertEqual(
                self.client.delete(f"{URL}inspections/{inspection.pk}/attachments/{file_id}/").status_code, 200
            )

    def test_builtin_pdf_reader(self):
        for compress in (True, False):
            text = reports.extract_text(pdf_with(["Jacke 30001234 i.O.", "Hose 30005678 n.i.O. Riss"], compress))
            self.assertIn("30001234", text)
            self.assertIn("n.i.O.", text)

    @override_settings(MEDIA_ROOT=tempfile.mkdtemp())
    def test_report_import_matches_suggests_and_records(self):
        upload = SimpleUploadedFile(
            "bericht.pdf",
            pdf_with(
                [
                    "Prüfbericht Wäscherei 69514 Laudenbach vom 01.12.2026",
                    "Jacke 30001234 i.O.",
                    "Hose 30005678 n.i.O. Riss",
                    "Fremd 99999999 i.O.",
                ]
            ),
            content_type="application/pdf",
        )
        response = self.client.post(f"{URL}reports/", {"file": upload, "group": "KLD"}, format="multipart")
        self.assertEqual(response.status_code, 201, response.content)
        data = response.json()
        by_asset = {m["asset"]["id"]: m for m in data["matches"]}
        self.assertEqual(set(by_asset), {self.jacket.pk, self.trousers.pk})
        self.assertFalse(by_asset[self.jacket.pk]["suggest_failed"])
        self.assertTrue(by_asset[self.trousers.pk]["suggest_failed"])
        self.assertEqual(by_asset[self.jacket.pk]["asset"]["types"][0]["code"], "SICHT")
        self.assertEqual([u["code"] for u in data["unknown"]], ["99999999"])
        if date.today() >= date(2026, 12, 1):
            self.assertEqual(data["report_date"], "2026-12-01")

        record = self.client.post(
            f"{URL}reports/{data['id']}/record/",
            {
                "date": "2026-12-08",
                "items": [
                    {"asset": self.jacket.pk, "type": self.type.pk, "result": "passed"},
                    {"asset": self.trousers.pk, "type": self.type.pk, "result": "failed"},
                ],
            },
            format="json",
        )
        self.assertEqual(record.json()["recorded"], 2, record.content)
        self.jacket.refresh_from_db()
        self.trousers.refresh_from_db()
        report = InspectionReport.objects.get()
        self.assertEqual(self.jacket.inspections.get().report, report)  # geplanter Termin wurde zum Ergebnis
        self.assertEqual(self.trousers.status, "defect")
        detail = self.client.get(f"{URL}assets/{self.jacket.pk}/").json()
        self.assertEqual(detail["inspections"][0]["report"]["name"], "bericht.pdf")
        self.assertEqual(self.client.get(f"{URL}reports/{report.pk}/file/").status_code, 200)

    @override_settings(MEDIA_ROOT=tempfile.mkdtemp())
    def test_report_without_text_allows_codes_by_hand(self):
        upload = SimpleUploadedFile("scan.pdf", b"%PDF-1.4\n%%EOF\n", content_type="application/pdf")
        data = self.client.post(f"{URL}reports/", {"file": upload}, format="multipart").json()
        self.assertFalse(data["has_text"])
        matched = self.client.post(
            f"{URL}reports/{data['id']}/match/", {"codes": "30001234 4711"}, format="json"
        ).json()
        self.assertEqual([m["asset"]["id"] for m in matched["matches"]], [self.jacket.pk])
        self.assertEqual([u["code"] for u in matched["unknown"]], ["4711"])
