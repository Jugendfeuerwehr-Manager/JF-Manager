"""Rechte und Abteilungstrennung am Einsatz: anonym, ohne Recht, fremde Abteilung, berechtigt."""

from dynamic_preferences.registries import global_preferences_registry
from rest_framework.test import APIClient

from operations.models import Operation, OperationEquipment, OperationPerson
from operations.tests.base import LEADERSHIP, URL, OperationTestCase


class OperationAccessTests(OperationTestCase):
    def endpoints(self):
        line = f"{self.url}vehicles/{self.line.pk}/"
        return [
            ("get", self.url),
            ("patch", self.url),
            ("post", f"{self.url}people/"),
            ("post", f"{self.url}vehicles/"),
            ("post", f"{self.url}equipment/"),
            ("post", f"{self.url}units/"),
            ("post", f"{self.url}diary/"),
            ("get", f"{self.url}crew-candidates/"),
            ("get", f"{self.url}vehicle-options/"),
            ("get", f"{line}report/"),
            ("put", f"{line}report/"),
            ("post", f"{line}report/submit/"),
            ("post", f"{line}remind/"),
            ("get", f"{self.url}report/"),
            ("put", f"{self.url}report/"),
            ("post", f"{self.url}confirm/"),
            ("post", f"{self.url}finalize/"),
            ("get", f"{self.url}cost-export/"),
        ]

    def assert_all(self, client, expected, skip=()):
        for method, url in self.endpoints():
            if any(url.endswith(end) and method == m for m, end in skip):
                continue
            response = getattr(client, method)(url, {}, format="json")
            self.assertIn(response.status_code, expected, f"{method} {url}: {response.content[:200]}")

    def test_anonymous_foreign_department_and_no_right(self):
        self.assert_all(APIClient(SERVER_NAME="localhost"), {401, 403})
        self.assert_all(self.client_for("ohne"), {403})
        self.assert_all(self.client_for("nord", *LEADERSHIP, department=self.nord), {404})

    def test_reading_does_not_allow_changing(self):
        reader = self.client_for("leser", "view_operation")
        reads = [("get", ""), ("get", "/report/")]
        self.assert_all(reader, {403}, skip=[("get", self.url), *reads])
        self.assertEqual(reader.get(self.url).status_code, 200)
        self.assertEqual(reader.get(f"{self.url}report/").status_code, 200)
        self.assertEqual(reader.get(f"{self.url}vehicles/{self.line.pk}/report/").status_code, 403)
        self.assertFalse(self.operation.reports.exists())  # Lesen legt nichts an

    def test_vehicle_leader_writes_only_the_vehicle_report(self):
        client = self.client_for("fahrzeug", "view_operation", "write_vehicle_report")
        report = f"{self.url}vehicles/{self.line.pk}/report/"
        self.assertEqual(client.put(report, {"text": "ok"}, format="json").status_code, 200)
        self.assertEqual(client.get(f"{self.url}crew-candidates/").status_code, 200)
        self.assertEqual(client.patch(self.url, {"notes": "x"}, format="json").status_code, 403)
        self.assertEqual(client.post(f"{self.url}people/", {"member": self.ben.pk}, format="json").status_code, 403)
        self.assertEqual(client.put(f"{self.url}report/", {"text": "x"}, format="json").status_code, 403)
        self.assertEqual(client.post(f"{self.url}finalize/", {}, format="json").status_code, 403)

    def test_control_room_changes_but_does_not_finalize(self):
        client = self.client_for("funk", "view_operation", "change_operation")
        added = client.post(f"{self.url}people/", {"member": self.ben.pk, "place": "control"}, format="json")
        self.assertEqual((added.status_code, added.json()["people"][0]["place"]), (200, "control"))
        self.assertEqual(client.post(f"{self.url}finalize/", {}, format="json").status_code, 403)
        self.assertEqual(client.post(f"{self.url}confirm/", {"people": [1]}, format="json").status_code, 403)

    def test_foreign_ids_look_like_unknown_ids(self):
        client = self.leadership()
        cases = [
            ("people/", "member", self.nele.pk),
            ("people/", "member", self.kid.pk),
            ("equipment/", "asset", self.foreign_saw.pk),
            ("vehicles/", "vehicle", self.foreign_saw.pk),
        ]
        for path, field, pk in cases:
            foreign = client.post(f"{self.url}{path}", {field: pk}, format="json")
            unknown = client.post(f"{self.url}{path}", {field: 999999}, format="json")
            self.assertEqual((foreign.status_code, unknown.status_code), (400, 400))
            self.assertEqual(foreign.content.replace(str(pk).encode(), b""), unknown.content.replace(b"999999", b""))
        person = {"member": self.ben.pk, "respiratory": True, "mask": self.foreign_saw.pk}
        self.assertEqual(client.post(f"{self.url}people/", person, format="json").status_code, 400)
        leader = client.patch(self.url, {"leader_member": self.nele.pk}, format="json")
        self.assertEqual(leader.status_code, 400)
        self.assertNotIn("Nele", leader.content.decode())
        self.assertFalse(OperationPerson.objects.exists() or OperationEquipment.objects.exists())

    def test_crew_from_other_departments_needs_the_setting(self):
        client = self.leadership()
        url = f"{self.url}crew-candidates/?all=1"
        self.assertEqual({r["name"] for r in client.get(url).json()["results"]}, {"Anna Test", "Ben Test"})

        global_preferences_registry.manager()["service__cross_department_crew"] = True
        body = client.get(url).json()
        self.assertTrue(body["other_departments"])
        self.assertEqual({r["name"] for r in body["results"]}, {"Anna Test", "Ben Test", "Nele Test"})  # nie die Jugend
        self.assertEqual(
            set(body["results"][0]), {"id", "name", "department", "on_vehicle", "may_drive", "respiratory_ready"}
        )
        own = client.get(f"{self.url}crew-candidates/").json()["results"]
        self.assertNotIn("Nele Test", {r["name"] for r in own})
        self.assertEqual(client.post(f"{self.url}people/", {"member": self.nele.pk}, format="json").status_code, 200)
        self.assertEqual(client.post(f"{self.url}people/", {"member": self.kid.pk}, format="json").status_code, 400)

    def test_operation_stays_in_its_department(self):
        client = self.leadership()
        self.assertEqual(client.patch(self.url, {"department": self.nord.pk}, format="json").status_code, 400)
        created = client.post(URL, {"department": self.nord.pk, "keyword": "TH"}, format="json")
        self.assertEqual(created.status_code, 403)

    def test_statistics_and_export_cover_only_visible_operations(self):
        Operation.objects.create(department=self.nord, alarm_at=self.operation.alarm_at, kind="Brand")
        client = self.leadership()
        year = self.operation.alarm_at.year
        self.assertEqual(client.get(f"{URL}statistics/?year={year}").json()["operations"], 1)
        nord = self.client_for("nord", *LEADERSHIP, department=self.nord)
        self.assertEqual(nord.get(f"{URL}statistics/?year={year}").json()["operations"], 1)
        self.assertEqual(self.client_for("ohne").get(f"{URL}statistics/?year={year}").status_code, 403)
        self.assertEqual(self.client_for("ohne2").get(URL).status_code, 403)
        client.post(f"{self.url}people/", {"member": self.ben.pk}, format="json")
        client.post(f"{self.url}units/", {"name": "=cmd()", "crew": 6}, format="json")
        export = client.get(f"{self.url}cost-export/")
        text = export.content.decode("utf-8-sig")
        self.assertIn("HLF 20", text)
        self.assertIn("'=cmd()", text)
        self.assertNotIn("Ben", text)
