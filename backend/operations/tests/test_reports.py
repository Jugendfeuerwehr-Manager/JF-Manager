"""Fahrzeugbericht vom Tablet, Gesamtbericht am PC und die Auswahl der Vorlage."""

from datetime import timedelta

from equipment.models import Asset, InspectionSchedule, MissingItem, VehicleLogEntry, WorkOrder
from notifications.models import InboxItem
from operations import reports
from operations.models import OperationChange, OperationPerson, OperationReport, OperationVehicle, ReportTemplate
from operations.services import respiratory_record
from operations.tests.base import OperationTestCase, User
from portal.models import AccountLink


class VehicleReportTests(OperationTestCase):
    def setUp(self):
        super().setUp()
        self.leader = self.client_for("miriam", "view_operation", "write_vehicle_report")
        self.report_url = f"{self.url}vehicles/{self.line.pk}/report/"
        self.crew = [{"seat": "leader", "member": self.anna.pk}, {"seat": "attack_1", "member": self.ben.pk}]

    def put(self, client=None, status=200, **data):
        response = (client or self.leader).put(self.report_url, data, format="json")
        self.assertEqual(response.status_code, status, response.content)
        return response.json()

    def full(self, **extra):
        alarm = self.operation.alarm_at
        air = {
            "member": self.ben.pk,
            "breathing_apparatus": self.pa.pk,
            "mask": self.mask.pk,
            "pressure_start": 300,
            "pressure_end": 110,
            "respiratory_minutes": 24,
        }
        return {
            "crew": self.crew,
            "times": {
                "departed_at": (alarm + timedelta(minutes=5)).isoformat(),
                "arrived_at": (alarm + timedelta(minutes=11)).isoformat(),
                "returned_at": (alarm + timedelta(minutes=95)).isoformat(),
                "kilometres": "7.0",
            },
            "respiratory": [air],
            "equipment": [self.saw.pk],
            "answers": {"aufgabe": ["Brandbekämpfung"]},
            **extra,
        }

    def submit(self, status=200, client=None, **data):
        response = (client or self.leader).post(f"{self.report_url}submit/", data, format="json")
        self.assertEqual(response.status_code, status, response.content)
        return response.json()

    def test_everything_from_the_tablet_lands_in_the_operation(self):
        body = self.put(**self.full())
        self.assertEqual({p["seat_label"] for p in body["people"]}, {"Einheitsführung", "Angriff, Führung"})
        self.assertEqual(body["equipment"], [self.saw.pk])
        self.assertEqual({a["id"] for a in body["load"]}, {self.pa.pk, self.saw.pk})
        self.submit()
        overview = self.leader.get(self.url).json()["vehicles"][0]
        self.assertEqual((overview["report_status"], overview["people_count"]), ("submitted", 2))
        self.assertEqual(respiratory_record(self.ben), [])  # zählt erst nach der Bestätigung

    def test_saving_twice_changes_nothing_twice(self):
        self.put(**self.full())
        self.put(**self.full())
        self.assertEqual((self.operation.people.count(), self.operation.equipment.count()), (2, 1))

    def test_second_device_does_not_overwrite_unnoticed(self):
        first = self.put(text="a")
        self.put(text="b", revision=first["revision"])
        stale = self.put(status=409, text="c", revision=first["revision"])
        self.assertIn("anderen Gerät", stale["detail"])

    def test_second_respiratory_use_is_its_own_section(self):
        data = self.full()
        data["respiratory"].append({"member": self.ben.pk, "respiratory_minutes": 12})
        self.put(**data)
        people = self.leader.get(self.url).json()
        self.assertEqual((len(people["people"]), people["people_count"]), (3, 2))
        # Bestätigte Abschnitte sind ein Nachweis und bleiben, auch wenn das Tablet sie nicht mehr schickt
        section = OperationPerson.objects.get(member=self.ben, respiratory_minutes=24)
        self.leadership().post(f"{self.url}confirm/", {"people": [section.pk]}, format="json")
        self.put(respiratory=[])
        section.refresh_from_db()
        self.assertEqual((section.respiratory, section.respiratory_minutes), (True, 24))
        self.assertEqual(self.operation.people.filter(respiratory=True).count(), 1)
        self.put(status=400, crew=[self.crew[0]])

    def test_changing_the_vehicle_needs_a_confirmation(self):
        self.put(crew=self.crew)
        other = OperationVehicle.objects.create(operation=self.operation, vehicle=self.asset("FZG", "MTW", self.mitte))
        url = f"{self.url}vehicles/{other.pk}/report/"
        plan = {"seat": "driver", "member": self.ben.pk}
        refused = self.leader.put(url, {"crew": [plan]}, format="json")
        self.assertIn("Ben Test sitzt schon auf HLF 20", refused.content.decode())
        moved = self.leader.put(url, {"crew": [{**plan, "switched": True}]}, format="json")
        self.assertEqual(moved.status_code, 200, moved.content)
        self.assertIsNotNone(self.operation.people.get(member=self.ben, vehicle=self.hlf).ended_at)

    def test_invalid_entries_are_refused_and_nothing_is_stored(self):
        alarm = self.operation.alarm_at
        cases = [
            {"crew": [{"seat": "leader", "member": self.nele.pk}]},
            {"crew": [{"seat": "leader", "member": self.anna.pk}, {"seat": "leader", "member": self.ben.pk}]},
            {"crew": [{"seat": "roof", "member": self.anna.pk}]},
            {"crew": self.crew, "respiratory": [{"member": self.nele.pk}]},
            {"crew": self.crew, "respiratory": [{"member": self.ben.pk, "mask": self.saw.pk}]},
            {"crew": self.crew, "respiratory": [{"member": self.ben.pk, "pressure_start": 100, "pressure_end": 200}]},
            {"crew": self.crew, "equipment": [self.foreign_saw.pk]},
            {"crew": self.crew, "problems": [{"asset": self.foreign_saw.pk}]},
            {"crew": self.crew, "answers": {"aufgabe": ["Kaffee"]}},
            {
                "crew": self.crew,
                "times": {"departed_at": alarm.isoformat(), "arrived_at": (alarm - timedelta(hours=1)).isoformat()},
            },
        ]
        for case in cases:
            self.put(status=400, **case)
        self.assertFalse(self.operation.people.exists())

    def test_submit_forwards_defects_missing_items_and_the_trip_once(self):
        VehicleLogEntry.objects.create(vehicle=self.hlf, kind="trip", date="2026-01-01", km_end=1000)
        problems = [
            {"asset": self.saw.pk, "text": "Kette gerissen"},
            {"asset": self.pa.pk, "missing": True},
            {"text": "Blaulicht links ohne Funktion"},
        ]
        self.put(**self.full(problems=problems))
        self.submit()
        self.submit()  # erneutes Absenden meldet nichts doppelt
        self.saw.refresh_from_db()
        self.assertEqual(self.saw.status, Asset.Status.DEFECT)
        self.assertEqual(MissingItem.objects.get().asset, self.pa)
        self.assertEqual(VehicleLogEntry.objects.filter(kind="defect").count(), 1)
        self.assertLessEqual(WorkOrder.objects.filter(source="defect", asset=self.saw).count(), 1)
        trip = VehicleLogEntry.objects.get(kind="trip", km_start=1000)
        self.assertEqual((trip.km_end, trip.purpose), (1007, "Einsatz B 3 Zimmerbrand"))

    def test_submit_needs_crew_and_required_answers(self):
        self.submit(status=400)
        self.put(crew=self.crew)
        self.assertIn("Aufgabe", self.submit(status=400)["answers"])

    def test_missing_report_can_be_handed_in_after_finalizing(self):
        chief = self.leadership()
        self.assertEqual(chief.post(f"{self.url}finalize/", {}, format="json").status_code, 200)
        self.put(status=400, **self.full())
        self.put(**self.full(reason="Bericht nachgereicht"))
        self.submit(reason="Bericht nachgereicht")
        self.assertEqual(OperationChange.objects.count(), 2)
        self.assertTrue(InspectionSchedule.objects.filter(asset=self.pa, code="EINSATZ").exists())
        self.put(status=403, text="später", reason="noch etwas")  # abgesendet: nur noch die Einsatzleitung
        self.put(client=chief, text="später", reason="Korrektur")

    def test_reminder_goes_to_the_vehicle_leader_without_names_in_the_push(self):
        user = User.objects.create_user("anna", "anna@example.org", "x")
        AccountLink.objects.create(user=user, member=self.anna, status=AccountLink.Status.CONFIRMED)
        self.put(crew=self.crew)
        chief = self.leadership()
        url = f"{self.url}vehicles/{self.line.pk}/remind/"
        self.assertEqual(chief.post(url).json(), {"reminded": 1})
        item = InboxItem.objects.get(kind="operation_report")
        self.assertEqual(list(item.recipients.values_list("user", flat=True)), [user.pk])
        self.assertNotIn("Anna", item.push_text + item.title)
        self.assertEqual(chief.post(url).status_code, 400)  # nicht zweimal in einer Stunde


class TotalReportTests(OperationTestCase):
    def setUp(self):
        super().setUp()
        self.chief = self.leadership()
        reports.install_defaults(None, self.chief.account)
        self.report_url = f"{self.url}report/"

    def put(self, status=200, **data):
        response = self.chief.put(self.report_url, data, format="json")
        self.assertEqual(response.status_code, status, response.content)
        return response.json()

    def test_keyword_chooses_the_template(self):
        cases = {
            "B 3 Zimmerbrand": "Brand",
            "b3": "Brand",
            "B WALD": "Brand",
            "BMA": "Fehlalarm",
            "TH 1 Ölspur": "Technische Hilfe",
            "B 30": "Allgemein",
            "Sonstiges": "Allgemein",
        }
        for keyword, name in cases.items():
            self.operation.keyword, self.operation.kind = keyword, ""
            self.assertEqual(reports.choose_template(self.operation, "total").name, name, keyword)
        self.operation.keyword, self.operation.kind = "", "Unwetter"
        self.assertEqual(reports.choose_template(self.operation, "total").name, "Unwetter")

    def test_department_template_wins_and_running_reports_keep_their_version(self):
        reports.install_defaults(self.mitte.pk, self.chief.account)
        report = reports.ensure_report(self.operation, "total", self.chief.account)
        template = report.template_version.template
        self.assertEqual(template.department, self.mitte)
        template.draft = {"elements": template.draft["elements"][:1]}
        template.save()
        reports.publish(template, self.chief.account)
        body = self.chief.get(self.report_url).json()
        self.assertGreater(len(body["schema"]["elements"]), 1)

    def test_answers_fill_the_operation_fields_and_the_suggested_text(self):
        body = self.chief.get(self.report_url).json()
        self.assertEqual((body["template_name"], body["current_kind"]), ("Brand", "Brand"))
        answers = {
            "brandobjekt": "Küche",
            "lage": "Flammen sichtbar",
            "personen": "Von uns gerettet",
            "gerettet": 2,
        }
        body = self.put(answers=answers, revision=0)
        self.assertIn("Flammen sichtbar. Betroffen: Küche", body["suggestion"])
        self.operation.refresh_from_db()
        self.assertEqual((self.operation.situation, self.operation.rescued_people), ("Flammen sichtbar", 2))
        # Folgefrage ausgeblendet → ihr Feld ist wieder leer, die Antwort bleibt gemerkt
        self.put(answers={**answers, "personen": "Nein"})
        self.operation.refresh_from_db()
        self.assertIsNone(self.operation.rescued_people)

    def test_changing_the_kind_keeps_earlier_answers(self):
        self.put(answers={"brandobjekt": "Keller"})
        body = self.put(kind="Unwetter")
        self.assertEqual((body["template_name"], body["answers"]), ("Unwetter", {}))
        self.assertEqual(self.put(kind="Brand")["answers"], {"brandobjekt": "Keller"})
        self.put(status=400, kind="Erfunden")

    def test_vehicle_reports_appear_as_sentences(self):
        report = reports.ensure_report(self.operation, "vehicle", self.chief.account, vehicle=self.line)
        data = {"answers": {"aufgabe": ["Absicherung"]}, "crew": [{"seat": "leader", "member": self.anna.pk}]}
        reports.save_vehicle_report(
            report, data, self.chief.account, members={self.anna.pk}, usable=Asset.objects.all()
        )
        reports.submit_vehicle_report(report, self.chief.account)
        self.assertIn("HLF 20: Aufgabe: Absicherung.", self.chief.get(self.report_url).json()["suggestion"])

    def test_locked_operation_needs_a_reason(self):
        self.chief.post(f"{self.url}finalize/", {}, format="json")
        self.put(status=400, text="neu")
        self.put(text="neu", reason="Tippfehler")
        self.assertEqual(OperationChange.objects.get().fields, ["Gesamtbericht"])


class TemplateApiTests(OperationTestCase):
    URL = "/api/v1/operations/report-templates/"
    DRAFT = {"elements": [{"id": "a", "key": "a", "type": "yesno", "label": "Alles gut?"}]}
    RIGHTS = tuple(
        f"{action}_{model}" for action in ("add", "change", "delete") for model in ("reporttemplate", "reporttextblock")
    )

    def test_only_with_the_right_in_the_department(self):
        data = {"department": self.mitte.pk, "kind": "total", "name": "Wache", "draft": self.DRAFT}
        editor = self.client_for("vorlagen", "view_operation", *self.RIGHTS)
        reader = self.client_for("leser", "view_operation")
        stranger = self.client_for("nord", "view_operation", *self.RIGHTS, department=self.nord)
        for client in (reader, stranger):
            self.assertEqual(client.post(self.URL, data, format="json").status_code, 403)
        created = editor.post(self.URL, data, format="json")
        self.assertEqual(created.status_code, 201, created.content)
        url = f"{self.URL}{created.json()['id']}/"
        self.assertEqual(stranger.get(url).status_code, 404)
        self.assertEqual(reader.patch(url, {"name": "x"}, format="json").status_code, 403)
        self.assertEqual(reader.post(f"{url}publish/").status_code, 403)
        published = editor.post(f"{url}publish/").json()
        self.assertEqual((published["version"], published["has_changes"]), (1, False))
        self.assertEqual(editor.post(f"{url}publish/").status_code, 400)  # nichts geändert
        # Vorlagen der Organisation brauchen den organisationsweiten Zugriff
        for body in ({**data, "department": None}, {**data, "department": self.nord.pk}):
            self.assertEqual(editor.post(self.URL, body, format="json").status_code, 403)
        self.assertEqual(editor.post(f"{self.URL}install-defaults/", {}, format="json").status_code, 403)
        self.assertEqual(editor.delete(url).status_code, 204)
        self.assertTrue(ReportTemplate.objects.get().archived)  # alte Berichte brauchen die Fragen

    def test_broken_drafts_are_saved_but_not_published(self):
        editor = self.client_for("vorlagen", "view_operation", *self.RIGHTS)
        broken = [
            {"id": "a", "key": "a", "type": "choice", "label": "Ohne Antworten", "options": []},
            {"id": "b", "key": "b", "type": "text", "label": "x", "visible_if": {"field": "c", "equals": "Ja"}},
            {"id": "c", "key": "c", "type": "text", "label": "x", "target": "report"},
        ]
        data = {"department": self.mitte.pk, "kind": "total", "name": "Wache", "draft": {"elements": broken}}
        created = editor.post(self.URL, data, format="json").json()
        self.assertEqual([p["path"] for p in created["problems"]], ["elements.0", "elements.1", "elements.2"])
        self.assertEqual(editor.post(f"{self.URL}{created['id']}/publish/").status_code, 400)
        self.assertEqual(OperationReport.objects.count(), 0)
        self.assertEqual(editor.post(self.URL, {**data, "draft": []}, format="json").status_code, 400)

    def test_text_blocks_follow_the_same_rights(self):
        url = "/api/v1/operations/text-blocks/"
        data = {"department": self.mitte.pk, "title": "Lage", "text": "Ort: {ort}."}
        self.assertEqual(self.client_for("leser", "view_operation").post(url, data, format="json").status_code, 403)
        editor = self.client_for("vorlagen", "view_operation", *self.RIGHTS)
        self.assertEqual(editor.post(url, data, format="json").status_code, 201)
        blocks = self.leadership().get(f"{self.url}report/").json()["text_blocks"]
        self.assertEqual(blocks[0]["text"], "Ort: Lindenstraße 14.")
