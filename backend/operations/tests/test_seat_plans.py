"""Seat plans per vehicle type, their assignment, and the breathing apparatus hint at the crew plan."""

from datetime import timedelta

from django.utils import timezone

from operations.models import OperationPerson, SeatPlan, SeatPlanAssignment
from operations.seats import PRESETS, clean_seats, seats_for
from operations.tests.base import URL, OperationTestCase
from qualifications.models import Qualification, QualificationType

PLANS = f"{URL}seat-plans/"
EDIT = ("view_operation", "add_seatplan", "change_seatplan")


def seat(key, label, row=1, **extra):
    return {"key": key, "label": label, "row": row, **extra}


class SeatPlanTests(OperationTestCase):
    def setUp(self):
        super().setUp()
        self.seats = [
            seat("driver", "Maschinist"),
            seat("leader", "Gruppenführer"),
            seat("", "Angriffstrupp links", 2, respiratory=True),
        ]
        self.editor = self.client_for("chef", *EDIT)

    def create(self, client=None, status=201, **data):
        body = {"department": self.mitte.pk, "name": "LF 10", "seats": self.seats, **data}
        response = (client or self.editor).post(PLANS, body, format="json")
        self.assertEqual(response.status_code, status, response.content)
        return response.json()

    def assign(self, vehicle, plan, client=None):
        return (client or self.editor).post(f"{PLANS}assign/", {"vehicle": vehicle, "plan": plan}, format="json")

    def test_every_preset_is_a_valid_plan(self):
        for preset in PRESETS:
            self.assertEqual(clean_seats(preset["seats"]), preset["seats"], preset["key"])

    def test_without_a_plan_the_crew_number_decides(self):
        for crew, count in ((None, 9), (3, 3), (6, 6), (9, 9), ("x", 9)):
            self.hlf.details = {"crew": crew}
            self.assertEqual(len(seats_for(self.hlf)), count, crew)

    def test_a_plan_applies_to_the_assigned_vehicle(self):
        plan = self.create()
        self.assertEqual([s["key"] for s in plan["seats"]], ["driver", "leader", "seat_1"])
        answer = self.assign(self.hlf.pk, plan["id"])
        self.assertEqual((answer.status_code, answer.json()["seat_count"]), (200, 3))
        tablet = self.client_for("miriam", "view_operation", "write_vehicle_report")
        url = f"{self.url}vehicles/{self.line.pk}/report/"
        body = tablet.put(url, {"crew": [{"seat": "seat_1", "member": self.ben.pk}]}, format="json").json()
        self.assertEqual([s["label"] for s in body["seats"]], ["Maschinist", "Gruppenführer", "Angriffstrupp links"])
        self.assertTrue(body["seats"][2]["respiratory"])
        self.assertEqual(body["people"][0]["seat_label"], "Angriffstrupp links")
        self.assertEqual(self.assign(self.hlf.pk, None).json()["plan"], None)

    def test_an_occupied_seat_survives_a_changed_plan(self):
        plan = self.create()
        self.assign(self.hlf.pk, plan["id"])
        tablet = self.client_for("miriam", "view_operation", "write_vehicle_report")
        url = f"{self.url}vehicles/{self.line.pk}/report/"
        crew = [{"seat": "seat_1", "member": self.ben.pk}]
        tablet.put(url, {"crew": crew}, format="json")
        changed = self.editor.patch(f"{PLANS}{plan['id']}/", {"seats": self.seats[:2]}, format="json")
        self.assertEqual(changed.status_code, 200, changed.content)
        body = tablet.put(url, {"crew": crew}, format="json").json()
        self.assertEqual((body["seats"][-1]["key"], body["people"][0]["seat_label"]), ("seat_1", "Angriffstrupp links"))
        self.editor.delete(f"{PLANS}{plan['id']}/")
        self.assertFalse(SeatPlanAssignment.objects.exists())
        self.assertEqual(OperationPerson.objects.get().seat_label, "Angriffstrupp links")

    def test_invalid_plans_are_refused(self):
        for seats in (
            [],
            "x",
            self.seats[1:],
            [*self.seats, seat("", "maschinist", 2)],
            [*self.seats, seat("driver", "Zweiter", 2)],
            [*self.seats, seat("", " ", 2)],
            [*self.seats, seat("", "x" * 31, 2)],
            [*self.seats, seat("", "Hinten", 7)],
            [*self.seats, seat("Nein!", "Hinten", 2)],
            [*self.seats, *[seat("", f"Platz {n}", 3) for n in range(20)]],
        ):
            self.create(status=400, seats=seats)

    def test_rights(self):
        plan = self.create()
        self.client.logout()
        self.assertIn(self.client.get(PLANS).status_code, (401, 403))
        self.assertEqual(self.client_for("ohne").get(PLANS).status_code, 403)
        reader = self.client_for("leser", "view_operation")
        self.assertEqual([p["id"] for p in reader.get(PLANS).json()], [plan["id"]])
        self.create(client=reader, status=403)
        self.assertEqual(reader.delete(f"{PLANS}{plan['id']}/").status_code, 403)
        self.assertEqual(self.assign(self.hlf.pk, plan["id"], reader).status_code, 404)
        self.assertEqual(reader.get(f"{PLANS}options/").json()["vehicles"], [])

    def test_other_departments(self):
        plan = self.create()
        nord = self.client_for("nord", *EDIT, department=self.nord)
        self.assertEqual(nord.get(PLANS).json(), [])
        self.assertEqual(nord.patch(f"{PLANS}{plan['id']}/", {"name": "x"}, format="json").status_code, 404)
        self.create(client=nord, status=403)
        self.assertEqual(self.assign(self.hlf.pk, None, nord).status_code, 404)
        foreign = self.asset("FZG", "LF Nord", self.nord)
        self.assertEqual(self.assign(foreign.pk, plan["id"], nord).status_code, 404)
        central = self.asset("FZG", "Zentral", None)
        self.assertEqual(self.assign(central.pk, plan["id"]).status_code, 404)
        self.assertEqual(self.assign(self.saw.pk, plan["id"]).status_code, 404)

    def test_plans_of_the_organisation_are_usable_but_not_editable(self):
        self.create(status=403, department=None)
        plan = SeatPlan.objects.create(name="Alle", seats=clean_seats(self.seats))
        self.assertEqual(self.assign(self.hlf.pk, plan.pk).status_code, 200)
        self.assertEqual(self.editor.patch(f"{PLANS}{plan.pk}/", {"name": "x"}, format="json").status_code, 403)
        self.assertEqual(self.editor.delete(f"{PLANS}{plan.pk}/").status_code, 403)


class RespiratoryHintTests(OperationTestCase):
    def setUp(self):
        super().setUp()
        self.tablet = self.client_for("miriam", "view_operation", "write_vehicle_report")

    def hint(self, vehicle=True):
        params = {"vehicle": self.line.pk} if vehicle else {}
        rows = self.tablet.get(f"{self.url}crew-candidates/", params).json()["results"]
        return {row["name"].split()[0]: row["respiratory_ready"] for row in rows}

    def give(self, member, days, **extra):
        kind = QualificationType.objects.create(name=f"Typ {days}", for_respiratory=True, expires=True, **extra)
        today = timezone.localdate()
        Qualification.objects.create(
            type=kind,
            member=member,
            date_acquired=today - timedelta(days=400),
            date_expires=today + timedelta(days=days),
        )
        return kind

    def test_unknown_without_data(self):
        self.assertEqual(self.hint(), {"Anna": None, "Ben": None})

    def test_all_marked_evidence_counts_including_medical(self):
        self.give(self.anna, 100)
        self.assertEqual(self.hint(), {"Anna": True, "Ben": False})
        self.give(self.anna, -1, is_medical=True)
        self.assertEqual(self.hint(), {"Anna": False, "Ben": False})

    def test_the_mark_at_the_member_wins(self):
        self.anna.fit_for_respiratory, self.ben.fit_for_respiratory = False, True
        self.anna.save()
        self.ben.save()
        self.assertEqual(self.hint(), {"Anna": False, "Ben": True})
        self.give(self.anna, 100)
        self.assertEqual(self.hint(), {"Anna": False, "Ben": False})

    def test_only_at_a_vehicle_and_without_a_reason(self):
        self.give(self.anna, -1, is_medical=True)
        self.assertEqual(set(self.hint(vehicle=False).values()), {None})
        body = self.tablet.get(f"{self.url}crew-candidates/", {"vehicle": self.line.pk}).content.decode()
        self.assertNotIn("Typ -1", body)
