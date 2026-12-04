"""MP-FEUER Phase B: Übungen (UPE/UJU/UKI) ↔ Dienste mit Anwesenheit und Betreuern."""

from datetime import date

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from external_sync.models import SyncJob, SyncOutboxEvent
from external_sync.mp_feuer.apply import ApplyError, apply_delete, apply_upsert, ensure_department, snapshot
from portal.models import AccountLink
from servicebook.models import Attendance, Service, StaffAttendance

User = get_user_model()
PERSON = {"birthday": "1990-01-01", "gender": "male", "joined": "2010-01-01"}


class ExerciseSyncTests(TestCase):
    def setUp(self):
        self.job = SyncJob.objects.create(name="MPF", provider=SyncJob.Provider.MP_FEUER)
        self.department_id = ensure_department(self.job, source_key="JUG:a", name="Jugend", kind="jugend")[
            "department_id"
        ]
        self.members = {}
        for key, name in (("JUG:j1", "Lena"), ("JUG:j2", "Tim"), ("PER:b1", "Bea")):
            result = apply_upsert(
                self.job, "member", key, {**PERSON, "name": name, "lastname": "Test"}, department_id=self.department_id
            )
            self.members[key] = result["jfm_id"]
        # Betreuerin: Benutzerkonto, bestätigt mit ihrem Mitglied aus PER_STAMM verknüpft
        self.leader = User.objects.create_user(username="bea", first_name="Bea", last_name="Test", password="x")
        AccountLink.objects.create(
            user=self.leader, member_id=self.members["PER:b1"], status=AccountLink.Status.CONFIRMED
        )

    def _apply(self, **fields):
        return apply_upsert(self.job, "service", "UJU:u1", fields, department_id=self.department_id)

    def test_exercise_with_attendance_and_staff_from_mp_feuer(self):
        result = self._apply(
            start="2026-11-20T18:00",
            end="2026-11-20T20:00",
            topic="Knoten und Stiche",
            place="Gerätehaus",
            attendance={"JUG:j1": "A", "JUG:j2": "E"},
            staff={"PER:b1": "A"},
        )
        service = Service.objects.get(pk=result["jfm_id"])
        self.assertEqual(timezone.localtime(service.start).strftime("%H:%M"), "18:00")
        self.assertEqual(
            dict(Attendance.objects.filter(service=service).values_list("person_id", "state")),
            {self.members["JUG:j1"]: "A", self.members["JUG:j2"]: "E"},
        )
        self.assertTrue(StaffAttendance.objects.filter(service=service, person=self.leader, state="A").exists())
        state = result["state"]["fields"]
        self.assertEqual(state["attendance"], {"JUG:j1": "A", "JUG:j2": "E"})
        self.assertEqual(state["staff"], ["PER:b1"])
        self.assertEqual(result["unmatched"], [])

    def test_partial_attendance_changes_keep_unexcused_absence(self):
        service_id = self._apply(start="2026-11-20T18:00", end="2026-11-20T20:00", attendance={"JUG:j1": "A"})["jfm_id"]
        Attendance.objects.create(person_id=self.members["JUG:j2"], service_id=service_id, state="F")
        self._apply(attendance={"JUG:j1": ""})
        self.assertEqual(list(Attendance.objects.filter(service_id=service_id).values_list("state", flat=True)), ["F"])

    def test_staff_without_linked_account_is_reported(self):
        AccountLink.objects.all().delete()
        result = self._apply(start="2026-11-20T18:00", end="2026-11-20T20:00", staff={"PER:b1": "A"})
        self.assertEqual(result["unmatched"], ["PER:b1"])

    def test_invalid_times_are_rejected(self):
        with self.assertRaises(ApplyError):
            self._apply(start="2026-11-20T20:00", end="2026-11-20T18:00")
        with self.assertRaises(ApplyError):
            self._apply(start="gestern", end="2026-11-20T18:00")

    def test_jfm_changes_emit_service_events_with_external_ids(self):
        service = Service.objects.create(
            department_id=self.department_id,
            start=timezone.make_aware(timezone.datetime(2026, 12, 1, 18, 0)),
            end=timezone.make_aware(timezone.datetime(2026, 12, 1, 20, 0)),
            topic="Erste Hilfe",
        )
        with self.captureOnCommitCallbacks(execute=True):
            Attendance.objects.create(person_id=self.members["JUG:j1"], service=service, state="A")
            StaffAttendance.objects.create(person=self.leader, service=service, state="A")
            service.operations_manager.add(self.leader)
        event = SyncOutboxEvent.objects.filter(object_type="service", object_id=service.pk).latest("id")
        fields = event.payload["fields"]
        self.assertEqual(fields["attendance"], {"JUG:j1": "A"})
        self.assertEqual(fields["staff"], ["PER:b1"])
        self.assertEqual(fields["leaders"], "Bea Test")
        self.assertEqual(fields["start"], "2026-12-01T18:00")

    def test_snapshot_respects_since_and_marks_source_deletion(self):
        old = self._apply(start="2025-01-10T18:00", end="2025-01-10T20:00")["jfm_id"]
        apply_upsert(
            self.job,
            "service",
            "UJU:u2",
            {"start": "2026-02-01T18:00", "end": "2026-02-01T20:00"},
            department_id=self.department_id,
        )
        items = snapshot(self.job, "service", "2026-01-01")
        self.assertEqual([item["external_id"] for item in items], ["UJU:u2"])
        apply_delete(self.job, "service", "UJU:u1", "archive")
        self.assertTrue(Service.objects.filter(pk=old).exists())  # Archivieren behält den Dienst
        self.assertTrue(snapshot(self.job, "service", "2025-01-01")[0]["source_deleted"])
        self.assertEqual(date(2025, 1, 10), Service.objects.get(pk=old).start.date())
