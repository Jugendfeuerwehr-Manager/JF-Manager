"""Einsätze (inkl. Atemschutz FwDV 7, Selbst-Einbuchen, Abschluss mit Sperre) und Einweisungen."""

from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from departments.models import Department
from equipment.models import Asset, EquipmentGroup, InspectionSchedule
from members.models import Member
from operations.models import Operation, OperationChange
from operations.services import respiratory_record
from portal.models import AccountLink

User = get_user_model()
URL = "/api/v1/operations/"


class OperationTests(TestCase):
    def setUp(self):
        self.dept = Department.objects.create(name="Einsatz", code="ea", kind="einsatz")
        self.hlf = Asset.objects.create(group=EquipmentGroup.objects.get(code="FZG"), name="HLF 20", plate="HD-FL 1")
        self.pa = Asset.objects.create(group=EquipmentGroup.objects.get(code="GAS"), name="PA", number="PA1")
        self.mask = Asset.objects.create(group=EquipmentGroup.objects.get(code="GAS"), name="Maske", number="M1")
        self.saw = Asset.objects.create(group=EquipmentGroup.objects.get(code="GSO"), name="Motorsäge")
        self.member = Member.objects.create(name="Anna", lastname="A")
        self.member.departments.add(self.dept)
        self.admin = User.objects.create_superuser("root", "r@example.org", "x")
        self.client = APIClient(SERVER_NAME="localhost")
        self.client.force_authenticate(self.admin)

    def create(self):
        response = self.client.post(
            URL, {"department": self.dept.pk, "keyword": "B2 Zimmerbrand", "city": "Laudenbach"}, format="json"
        )
        self.assertEqual(response.status_code, 201, response.content)
        return response.json()

    def test_quick_create_lines_and_finalize(self):
        op = self.create()
        self.assertIsNotNone(op["alarm_at"])  # Alarmzeit = jetzt
        self.client.post(f"{URL}{op['id']}/vehicles/", {"vehicle": self.hlf.pk}, format="json")
        self.assertEqual(
            self.client.post(f"{URL}{op['id']}/vehicles/", {"vehicle": self.saw.pk}, format="json").status_code, 400
        )
        data = self.client.post(
            f"{URL}{op['id']}/people/",
            {
                "member": self.member.pk,
                "vehicle": self.hlf.pk,
                "respiratory": True,
                "breathing_apparatus": self.pa.pk,
                "mask": self.mask.pk,
                "respiratory_minutes": 25,
            },
            format="json",
        ).json()
        self.assertEqual(data["people"][0]["apparatus_ref"]["name"], "PA")
        self.client.post(f"{URL}{op['id']}/equipment/", {"asset": self.saw.pk}, format="json")
        self.client.post(f"{URL}{op['id']}/diary/", {"message": "Lage erkundet", "sender": "ELW"}, format="json")
        # Atemschutz noch nicht bestätigt → Abschluss verlangt Bestätigung
        self.assertEqual(self.client.post(f"{URL}{op['id']}/finalize/", {}, format="json").status_code, 400)
        done = self.client.post(f"{URL}{op['id']}/finalize/", {"confirm_all": True}, format="json").json()
        self.assertEqual((done["status"], done["checks_requested"]), ("finalized", 3))  # Säge, PA, Maske
        self.assertTrue(InspectionSchedule.objects.filter(asset=self.pa, code="EINSATZ").exists())
        self.assertEqual(respiratory_record(self.member)[0]["minutes"], 25)
        # Änderung nach Abschluss nur mit Begründung, wird protokolliert
        self.assertEqual(self.client.patch(f"{URL}{op['id']}/", {"report": "Nachtrag"}, format="json").status_code, 400)
        ok = self.client.patch(f"{URL}{op['id']}/", {"report": "Nachtrag", "reason": "Bericht ergänzt"}, format="json")
        self.assertEqual(ok.status_code, 200, ok.content)
        self.assertEqual(OperationChange.objects.get().fields, ["report"])
        self.assertEqual(self.client.delete(f"{URL}{op['id']}/").status_code, 400)

    def test_self_check_in(self):
        op = self.create()
        user = User.objects.create_user("anna", "a@example.org", "x")
        AccountLink.objects.create(user=user, member=self.member, status=AccountLink.Status.CONFIRMED)
        client = APIClient(SERVER_NAME="localhost")
        client.force_authenticate(user)
        self.assertEqual([o["id"] for o in client.get(f"{URL}open-for-me/").json()], [op["id"]])
        response = client.post(
            f"{URL}{op['id']}/check-in/",
            {"vehicle": self.hlf.pk, "respiratory": True, "breathing_apparatus": self.pa.pk},
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        self.assertTrue(response.json()["self_checked_in"])
        self.assertTrue(client.get(f"{URL}open-for-me/").json()[0]["checked_in"])
        self.assertEqual(client.get(f"{URL}{op['id']}/").status_code, 404)  # ohne Einsatzrechte keine Details
        other = Department.objects.create(name="Andere", code="x", kind="einsatz")
        foreign = Operation.objects.create(department=other, alarm_at=timezone.now(), keyword="TH")
        self.assertEqual(client.post(f"{URL}{foreign.pk}/check-in/", {}, format="json").status_code, 403)


class BriefingSyncTests(TestCase):
    def test_outbox_only_for_bound_department_and_members(self):
        from external_sync.models import SyncBinding, SyncJob, SyncOutboxEvent
        from external_sync.mpf.apply import _bind

        dept = Department.objects.create(name="Einsatz", code="ea", kind="einsatz")
        job = SyncJob.objects.create(name="MPF", provider=SyncJob.Provider.MPF)
        bound, local = Member.objects.create(name="A", lastname="A"), Member.objects.create(name="B", lastname="B")
        _bind(job, SyncBinding.ObjectType.MEMBER, "PER:P1", bound)
        from operations.models import Briefing, BriefingParticipant

        with self.captureOnCommitCallbacks(execute=True):
            briefing = Briefing.objects.create(department=dept, title="Säge", starts_at=timezone.now())
        self.assertFalse(SyncOutboxEvent.objects.filter(object_type="briefing").exists())  # Abteilung nicht verknüpft
        _bind(job, SyncBinding.ObjectType.DEPARTMENT, "PER:ABT1", dept)
        with self.captureOnCommitCallbacks(execute=True):
            BriefingParticipant.objects.create(briefing=briefing, member=bound, answer="yes")
            BriefingParticipant.objects.create(briefing=briefing, member=local)
        event = SyncOutboxEvent.objects.filter(object_type="briefing").last()
        fields = event.payload["fields"]
        self.assertEqual((fields["department_external_id"], fields["title"]), ("ABT1", "Säge"))
        self.assertEqual([p["member_external_id"] for p in fields["participants"]], ["PER:P1"])


class BriefingTests(TestCase):
    def setUp(self):
        self.dept = Department.objects.create(name="Einsatz", code="ea", kind="einsatz")
        self.member = Member.objects.create(name="Ben", lastname="B")
        self.member.departments.add(self.dept)
        self.client = APIClient(SERVER_NAME="localhost")
        self.client.force_authenticate(User.objects.create_superuser("root", "r@example.org", "x"))

    def test_briefing_participants_answer_and_due(self):
        response = self.client.post(
            f"{URL}briefings/",
            {
                "department": self.dept.pk,
                "title": "Motorsäge",
                "starts_at": timezone.now().isoformat(),
                "repeat_on": (date.today() + timedelta(days=10)).isoformat(),
                "member_ids": [self.member.pk],
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        briefing = response.json()
        self.assertEqual(briefing["participants"][0]["member_name"], "Ben B")
        self.assertEqual([d["title"] for d in self.client.get(f"{URL}briefings/due/").json()], ["Motorsäge"])
        user = User.objects.create_user("ben", "b@example.org", "x")
        AccountLink.objects.create(user=user, member=self.member, status=AccountLink.Status.CONFIRMED)
        client = APIClient(SERVER_NAME="localhost")
        client.force_authenticate(user)
        answered = client.post(f"{URL}briefings/{briefing['id']}/answer/", {"answer": "yes"}, format="json")
        self.assertEqual((answered.status_code, answered.json()["answer"]), (200, "yes"))
