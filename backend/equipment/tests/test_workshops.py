"""Werkstätten: Standardvorlagen, Zuständigkeit, Arbeitsplanung aus Fälligkeiten, Stationen, Rücklauf, Logbuch."""

from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from equipment.models import (
    Article,
    Asset,
    AssetInspection,
    EquipmentGroup,
    InspectionType,
    VehicleLogEntry,
    WorkOrder,
    Workshop,
)
from equipment.services import recompute
from equipment.workshops import workshop_for

User = get_user_model()
URL = "/api/v1/equipment/"


class WorkshopTests(TestCase):
    def setUp(self):
        self.gas = EquipmentGroup.objects.get(code="GAS")
        self.fzg = EquipmentGroup.objects.get(code="FZG")
        self.mask = Asset.objects.create(group=self.gas, name="Vollmaske", number="M1")
        self.flask = Asset.objects.create(group=self.gas, name="Atemluftflasche", number="F1")
        self.hlf = Asset.objects.create(group=self.fzg, name="HLF 20")
        self.type = InspectionType.objects.create(
            group=self.gas, code="2J", name="Zweijahresprüfung", interval_value=2, interval_unit="year"
        )
        AssetInspection.objects.create(
            asset=self.mask, type=self.type, code="2J", date=date.today() + timedelta(days=10), result="planned"
        )
        recompute([self.mask.pk])
        self.admin = User.objects.create_superuser("root", "r@example.org", "x")
        self.client = APIClient(SERVER_NAME="localhost")
        self.client.force_authenticate(self.admin)
        self.as_shop = Workshop.objects.get(name="Atemschutzwerkstatt")

    def test_default_workshops_and_responsibility(self):
        self.assertEqual(
            list(Workshop.objects.values_list("name", flat=True)),
            ["Kleiderkammer", "Atemschutzwerkstatt", "KFZ", "Gerätewart"],
        )
        self.assertEqual(workshop_for(self.mask), self.as_shop)
        self.assertEqual(workshop_for(self.hlf).name, "KFZ")
        # Ein Artikel holt Stücke in eine eigene Werkstatt, auch wenn ihre Gruppe woanders liegt
        filling = Workshop.objects.create(name="Flaschenfüllung")
        article = Article.objects.create(group=self.gas, name="Atemluftflasche")
        Asset.objects.filter(pk=self.flask.pk).update(article=article)
        filling.articles.add(article)
        self.flask.refresh_from_db()
        self.assertEqual(workshop_for(self.flask), filling)
        listing = self.client.get(f"{URL}workshops/").json()
        as_row = next(w for w in listing["workshops"] if w["name"] == "Atemschutzwerkstatt")
        self.assertEqual(as_row["assets"], 1)  # nur die Maske; die Flasche gehört zur Flaschenfüllung

    def test_due_inspections_are_planned_and_close_when_recorded(self):
        board = self.client.get(f"{URL}workshops/{self.as_shop.pk}/board/").json()
        check = next(c for c in board["columns"] if c["station"]["name"] == "Prüfen")
        self.assertEqual([o["asset"]["id"] for o in check["orders"]], [self.mask.pk])
        order = check["orders"][0]
        self.assertEqual((order["source"], order["planned_for"]), ("due", str(date.today() + timedelta(days=10))))
        # Zweiter Aufruf legt nichts doppelt an
        self.client.get(f"{URL}workshops/{self.as_shop.pk}/board/")
        self.assertEqual(WorkOrder.objects.filter(asset=self.mask).count(), 1)
        # Prüfung erfasst → Fälligkeit springt weiter → Auftrag schließt
        AssetInspection.objects.filter(asset=self.mask).update(result="passed", date=date.today())
        recompute([self.mask.pk])
        self.client.get(f"{URL}workshops/{self.as_shop.pk}/board/")
        order = WorkOrder.objects.get(asset=self.mask)
        self.assertIsNotNone(order.closed_at)
        self.assertTrue(order.station.is_done)  # in „Fertig“ sichtbar, nicht einfach verschwunden

    def test_recording_an_inspection_moves_orders_to_done_immediately(self):
        self.client.get(f"{URL}workshops/{self.as_shop.pk}/board/")  # Fälligkeitsauftrag Maske
        self.client.post(f"{URL}workshops/intake/", {"assets": [self.flask.pk]}, format="json")  # Annahme Flasche
        today = str(date.today())
        failed = self.client.post(
            f"{URL}assets/{self.flask.pk}/inspect/", {"type": self.type.pk, "date": today, "result": "failed"}
        )
        self.assertEqual(failed.status_code, 201, failed.content)
        self.assertIsNone(WorkOrder.objects.get(asset=self.flask).closed_at)  # nicht bestanden: bleibt offen
        for asset in (self.mask, self.flask):
            response = self.client.post(
                f"{URL}assets/{asset.pk}/inspect/", {"type": self.type.pk, "date": today, "result": "passed"}
            )
            self.assertEqual(response.status_code, 201, response.content)
            order = WorkOrder.objects.get(asset=asset)
            self.assertEqual((order.station.is_done, order.closed_at is not None), (True, True))
        board = self.client.get(f"{URL}workshops/{self.as_shop.pk}/board/").json()
        done = next(c for c in board["columns"] if c["station"]["is_done"])
        self.assertEqual({o["asset"]["id"] for o in done["orders"]}, {self.mask.pk, self.flask.pk})

    def test_repair_is_recorded_and_finishes_the_order(self):
        self.client.post(f"{URL}workshops/intake/", {"assets": [self.flask.pk]}, format="json")
        Asset.objects.filter(pk=self.flask.pk).update(status=Asset.Status.DEFECT)
        response = self.client.post(
            f"{URL}assets/{self.flask.pk}/repair/",
            {"title": "Ventil getauscht", "date": str(date.today()), "place": "Firma Muster"},
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        repair = AssetInspection.objects.get(asset=self.flask, kind="repair")
        self.assertEqual((repair.title, repair.result, repair.place), ("Ventil getauscht", "passed", "Firma Muster"))
        self.flask.refresh_from_db()
        self.assertEqual(self.flask.status, Asset.Status.READY)
        self.assertTrue(WorkOrder.objects.get(asset=self.flask).station.is_done)
        self.assertEqual(
            self.client.post(f"{URL}assets/{self.flask.pk}/repair/", {"date": "2026-01-01"}, format="json").status_code,
            400,  # ohne Bezeichnung
        )

    def test_intake_keeps_the_planned_inspection_as_its_own_order(self):
        self.client.get(f"{URL}workshops/{self.as_shop.pk}/board/")  # plant die fällige Prüfung der Maske ein
        planned = WorkOrder.objects.get(asset=self.mask)
        self.assertEqual(planned.station.name, "Prüfen")
        payload = {"assets": [self.mask.pk], "workshop": self.as_shop.pk, "title": "Einsatz 07.12."}
        result = self.client.post(f"{URL}workshops/intake/", payload, format="json").json()["results"][0]
        self.assertEqual((result["status"], result["station"]), ("done", "Annahme"))
        self.client.post(f"{URL}workshops/intake/", payload, format="json")  # zweiter Scan: nichts doppelt
        planned.refresh_from_db()
        self.assertEqual((planned.station.name, planned.inspection_code), ("Prüfen", "2J"))
        returned = WorkOrder.objects.get(asset=self.mask, inspection_code="")
        self.assertEqual((returned.station.name, returned.title), ("Annahme", "Einsatz 07.12."))
        due = self.client.get(f"{URL}due/", {"workshop": self.as_shop.pk}).json()
        self.assertEqual([r["asset"]["id"] for r in due["results"]], [self.mask.pk])
        self.assertEqual(
            self.client.get(f"{URL}due/", {"workshop": Workshop.objects.get(name="KFZ").pk}).json()["count"], 0
        )

    def test_intake_move_sets_status_and_done_closes(self):
        result = self.client.post(
            f"{URL}workshops/intake/", {"assets": [self.flask.pk, self.hlf.pk]}, format="json"
        ).json()
        self.assertEqual([r["workshop"] for r in result["results"]], ["Atemschutzwerkstatt", "KFZ"])
        order = WorkOrder.objects.get(asset=self.flask)
        self.assertEqual(order.station.name, "Annahme")
        clean = self.as_shop.stations.get(name="Reinigen & Desinfizieren")
        self.client.patch(f"{URL}work-orders/{order.pk}/", {"station": clean.pk}, format="json")
        self.flask.refresh_from_db()
        self.assertEqual(self.flask.status, Asset.Status.WORKSHOP)
        done = self.as_shop.stations.get(is_done=True)
        response = self.client.patch(f"{URL}work-orders/{order.pk}/", {"station": done.pk}, format="json").json()
        self.assertIsNotNone(response["closed_at"])
        self.flask.refresh_from_db()
        self.assertEqual(self.flask.status, Asset.Status.READY)
        other = Workshop.objects.get(name="KFZ").stations.first()
        self.assertEqual(
            self.client.patch(f"{URL}work-orders/{order.pk}/", {"station": other.pk}, format="json").status_code, 400
        )

    def test_defect_report_for_vehicle_and_free_workshop_setup(self):
        created = self.client.post(
            f"{URL}work-orders/",
            {"asset": self.hlf.pk, "source": "defect", "title": "Bremsleuchte links"},
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.json())
        self.assertEqual(created.json()["title"], "Bremsleuchte links")
        shop = self.client.post(
            f"{URL}workshops/",
            {
                "name": "Schlauchpflege",
                "groups": ["GSL"],
                "stations": [
                    {"name": "Waschen"},
                    {"name": "Prüfen", "auto_due_days": 14},
                    {"name": "Fertig", "is_done": True},
                ],
            },
            format="json",
        )
        self.assertEqual(shop.status_code, 201, shop.json())
        data = shop.json()
        self.assertEqual([s["name"] for s in data["stations"]], ["Waschen", "Prüfen", "Fertig"])
        stations = [*({"id": s["id"], "name": s["name"]} for s in data["stations"][1:]), {"name": "Trocknen"}]
        updated = self.client.patch(f"{URL}workshops/{data['id']}/", {"stations": stations}, format="json").json()
        self.assertEqual([s["name"] for s in updated["stations"]], ["Prüfen", "Fertig", "Trocknen"])

    def test_vehicle_log(self):
        ok = self.client.post(
            f"{URL}vehicle-log/",
            {
                "vehicle": self.hlf.pk,
                "kind": "trip",
                "date": "2026-12-07",
                "purpose": "Einsatz",
                "km_start": 18400,
                "km_end": 18412,
            },
            format="json",
        )
        self.assertEqual(ok.status_code, 201, ok.json())
        self.assertEqual(
            self.client.post(
                f"{URL}vehicle-log/", {"vehicle": self.hlf.pk, "kind": "fuel", "date": "2026-12-07"}, format="json"
            ).status_code,
            400,
        )
        self.assertEqual(
            self.client.post(
                f"{URL}vehicle-log/", {"vehicle": self.mask.pk, "kind": "trip", "date": "2026-12-07"}, format="json"
            ).status_code,
            400,
        )
        self.assertEqual(len(self.client.get(f"{URL}vehicle-log/", {"vehicle": self.hlf.pk}).json()), 1)
        self.assertEqual(VehicleLogEntry.objects.count(), 1)
