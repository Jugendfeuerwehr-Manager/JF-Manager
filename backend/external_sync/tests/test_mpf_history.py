"""MPF-Werdegang (PER_HIST → members.Event) und Leistungsabzeichen als Qualifikation (Phase E)."""

from datetime import date

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from external_sync.models import SyncBinding, SyncJob, SyncOutboxEvent
from external_sync.mpf.apply import apply_upsert, ensure_department
from external_sync.mpf.consumer import _handle_request
from external_sync.mpf.history import apply_member_events, delete_history
from members.api_serializers import EventSerializer
from members.models import Event, EventType

User = get_user_model()


class HistorySyncTests(TestCase):
    def setUp(self):
        self.job = SyncJob.objects.create(name="MPF", provider=SyncJob.Provider.MPF)
        department_id = ensure_department(self.job, source_key="PER:a", name="Einsatz", kind="einsatz")["department_id"]
        self.member_id = apply_upsert(
            self.job,
            "member",
            "PER:p1",
            {"name": "Nico", "lastname": "Klein", "birthday": "1990-01-01", "gender": "male", "joined": "2010-01-01"},
            department_id=department_id,
        )["jfm_id"]

    def _item(self, external_id="PER_HIST:h1", **fields):
        base = {
            "member_external_id": "PER:p1",
            "kind": "Dienstgrad",
            "title": "Oberfeuerwehrmann",
            "date": "2007-01-05",
        }
        base.update(fields)
        return {"external_id": external_id, "fields": base}

    def test_creates_event_with_period_and_global_type(self):
        result = apply_member_events(
            self.job,
            [
                self._item(),
                self._item("PER_HIST:h2", kind="Dienststellung", title="stellv. Kommandant", end_date="2026-02-02"),
            ],
        )
        self.assertEqual(result["applied"], 2)
        rank = Event.objects.get(title="Oberfeuerwehrmann")
        self.assertEqual(rank.member_id, self.member_id)
        self.assertEqual(rank.datetime, date(2007, 1, 5))
        self.assertIsNone(rank.end_date)
        self.assertEqual(rank.type.name, "Dienstgrad")
        self.assertIsNone(rank.type.department_id)
        position = Event.objects.get(title="stellv. Kommandant")
        self.assertEqual(position.end_date, date(2026, 2, 2))
        self.assertEqual(EventType.objects.filter(name="Dienstgrad").count(), 1)
        # Spiegel aus MPF erzeugt keine Ausgangsereignisse (kein Echo)
        self.assertFalse(SyncOutboxEvent.objects.exists())

    def test_update_is_idempotent_and_reuses_type(self):
        apply_member_events(self.job, [self._item()])
        result = apply_member_events(self.job, [self._item(title="Hauptfeuerwehrmann")])
        self.assertEqual(result["results"][0]["status"], "updated")
        self.assertEqual(Event.objects.count(), 1)
        self.assertEqual(Event.objects.get().title, "Hauptfeuerwehrmann")
        self.assertEqual(EventType.objects.count(), 1)

    def test_errors_per_item_do_not_block_batch(self):
        result = apply_member_events(
            self.job,
            [self._item("PER_HIST:x", member_external_id="PER:unknown"), self._item("PER_HIST:y", date="")],
        )
        self.assertEqual([r["status"] for r in result["results"]], ["error", "error"])
        ok = apply_member_events(self.job, [self._item("PER_HIST:z", end_date="2000-01-01")])
        self.assertEqual(ok["applied"], 1)
        self.assertIsNone(Event.objects.get().end_date)  # Ende vor Beginn wird verworfen

    def test_delete_from_mpf(self):
        apply_member_events(self.job, [self._item()])
        self.assertEqual(delete_history(self.job, "PER_HIST:h1")["status"], "deleted")
        self.assertFalse(Event.objects.exists())
        self.assertFalse(SyncBinding.objects.filter(object_type=SyncBinding.ObjectType.MEMBER_EVENT).exists())
        self.assertEqual(delete_history(self.job, "PER_HIST:h1")["status"], "unknown")

    def test_consumer_routes_actions(self):
        device = type("Device", (), {"job": self.job, "accepts_writes": True})()
        self.assertEqual(_handle_request(device, "member_events", {"items": [self._item()]})["applied"], 1)
        deleted = _handle_request(device, "delete", {"object_type": "member_event", "external_id": "PER_HIST:h1"})
        self.assertEqual(deleted["status"], "deleted")

    def test_serializer_marks_mirrored_entries_and_validates_period(self):
        apply_member_events(self.job, [self._item()])
        mirrored = Event.objects.get()
        own = Event.objects.create(member_id=self.member_id, type=mirrored.type, datetime=date(2020, 1, 1))
        data = EventSerializer([mirrored, own], many=True, context={}).data
        self.assertEqual(data[0]["synced_from"], "MPF")
        self.assertIsNone(data[1]["synced_from"])
        serializer = EventSerializer(own, data={"end_date": "2019-01-01"}, partial=True)
        self.assertFalse(serializer.is_valid())
        self.assertIn("end_date", serializer.errors)


class EventApiTests(TestCase):
    def test_event_api_exposes_period_fields(self):
        user = User.objects.create_superuser("admin", "admin@example.org", "pw")
        job = SyncJob.objects.create(name="MPF", provider=SyncJob.Provider.MPF)
        department_id = ensure_department(job, source_key="PER:a", name="Einsatz", kind="einsatz")["department_id"]
        member_id = apply_upsert(
            job,
            "member",
            "PER:p1",
            {"name": "Nico", "lastname": "Klein", "birthday": "1990-01-01", "gender": "male", "joined": "2010-01-01"},
            department_id=department_id,
        )["jfm_id"]
        apply_member_events(
            job,
            [
                {
                    "external_id": "PER_HIST:h1",
                    "fields": {
                        "member_external_id": "PER:p1",
                        "kind": "Funktion",
                        "title": "Gerätewart",
                        "date": "2015-03-01",
                        "end_date": "2020-12-31",
                    },
                }
            ],
        )
        client = APIClient(SERVER_NAME="localhost")
        client.force_authenticate(user)
        response = client.get("/api/v1/events/", {"member": member_id})
        self.assertEqual(response.status_code, 200, response.content)
        rows = response.json()
        rows = rows.get("results", rows) if isinstance(rows, dict) else rows
        self.assertEqual(rows[0]["title"], "Gerätewart")
        self.assertEqual(rows[0]["end_date"], "2020-12-31")
        self.assertEqual(rows[0]["synced_from"], "MPF")


class RecordOutboxTests(TestCase):
    """Lehrgänge/Abzeichen/Prüfungen und Werdegang im JF Manager pflegen → Ausgangsereignisse für MPF."""

    def setUp(self):
        from external_sync.mpf.documents import apply_qualification_type

        self.job = SyncJob.objects.create(name="MPF", provider=SyncJob.Provider.MPF)
        department_id = ensure_department(self.job, source_key="PER:a", name="Einsatz", kind="einsatz")["department_id"]
        self.member_id = apply_upsert(
            self.job,
            "member",
            "PER:p1",
            {"name": "Nico", "lastname": "Klein", "birthday": "1990-01-01", "gender": "male", "joined": "2010-01-01"},
            department_id=department_id,
        )["jfm_id"]
        self.award = apply_qualification_type(
            self.job, "PAR_WETTK:w1", {"name": "Leistungsabzeichen Gold", "category": "award"}
        )
        from qualifications.models import QualificationType

        self.local_type = QualificationType.objects.create(name="Nur im JF Manager")

    def _events(self, object_type):
        return list(SyncOutboxEvent.objects.filter(object_type=object_type).order_by("id"))

    def test_category_is_set_from_sync(self):
        from qualifications.models import QualificationType

        self.assertEqual(QualificationType.objects.get(pk=self.award["jfm_id"]).category, "award")

    def test_new_award_is_emitted_with_type_origin(self):
        from qualifications.models import Qualification

        with self.captureOnCommitCallbacks(execute=True):
            q = Qualification.objects.create(
                member_id=self.member_id,
                type_id=self.award["jfm_id"],
                date_acquired=date(2024, 9, 14),
                issued_by="Mauer",
            )
        [event] = self._events("qualification")
        self.assertEqual(event.object_id, q.pk)
        self.assertEqual(event.external_id, "")
        fields = event.payload["fields"]
        self.assertEqual(fields["member_external_id"], "PER:p1")
        self.assertEqual(fields["type_external_id"], "PAR_WETTK:w1")
        self.assertEqual(fields["issued_by"], "Mauer")

    def test_types_without_mpf_catalog_stay_local(self):
        from qualifications.models import Qualification

        with self.captureOnCommitCallbacks(execute=True):
            Qualification.objects.create(member_id=self.member_id, type=self.local_type, date_acquired=date(2024, 1, 1))
        self.assertEqual(self._events("qualification"), [])

    def test_history_event_is_emitted_but_other_events_are_not(self):
        rank = EventType.objects.create(name="Dienstgrad")
        talk = EventType.objects.create(name="Elterngespräch")
        with self.captureOnCommitCallbacks(execute=True):
            Event.objects.create(member_id=self.member_id, type=rank, title="Löschmeister", datetime=date(2025, 1, 1))
            Event.objects.create(member_id=self.member_id, type=talk, datetime=date(2025, 2, 1))
        [event] = self._events("member_event")
        self.assertEqual(event.payload["fields"]["kind"], "Dienstgrad")
        self.assertEqual(event.payload["fields"]["title"], "Löschmeister")

    def test_mirrored_entries_do_not_echo_but_edits_are_emitted(self):
        apply_member_events(
            self.job,
            [
                {
                    "external_id": "PER_HIST:h1",
                    "fields": {
                        "member_external_id": "PER:p1",
                        "kind": "Funktion",
                        "title": "Gerätewart",
                        "date": "2015-03-01",
                    },
                }
            ],
        )
        self.assertEqual(self._events("member_event"), [])
        entry = Event.objects.get()
        with self.captureOnCommitCallbacks(execute=True):
            entry.end_date = date(2020, 12, 31)
            entry.save()
        [event] = self._events("member_event")
        self.assertEqual(event.external_id, "PER_HIST:h1")
        self.assertEqual(event.payload["fields"]["end_date"], "2020-12-31")

    def test_targeted_delete_is_emitted_member_cascade_is_not(self):
        apply_member_events(
            self.job,
            [
                {
                    "external_id": "PER_HIST:h1",
                    "fields": {
                        "member_external_id": "PER:p1",
                        "kind": "Ehrung",
                        "title": "Ehrenzeichen",
                        "date": "2021-03-24",
                    },
                }
            ],
        )
        with self.captureOnCommitCallbacks(execute=True):
            Event.objects.get().delete()
        [event] = self._events("member_event")
        self.assertEqual((event.operation, event.external_id), ("delete", "PER_HIST:h1"))

        SyncOutboxEvent.objects.all().delete()
        apply_member_events(
            self.job,
            [
                {
                    "external_id": "PER_HIST:h2",
                    "fields": {
                        "member_external_id": "PER:p1",
                        "kind": "Ehrung",
                        "title": "Ehrenzeichen",
                        "date": "2021-03-24",
                    },
                }
            ],
        )
        from members.models import Member

        with self.captureOnCommitCallbacks(execute=True):
            Member.objects.filter(pk=self.member_id).delete()
        self.assertEqual(self._events("member_event"), [])

    def test_qualification_types_are_written_to_their_catalog(self):
        from qualifications.models import QualificationType

        self.assertEqual(self._events("qualification_type"), [])  # aus MPF übernommen: kein Echo
        award = QualificationType.objects.get(pk=self.award["jfm_id"])
        with self.captureOnCommitCallbacks(execute=True):
            award.name = "Leistungsabzeichen in Gold"
            award.save()
            QualificationType.objects.create(name="Sprechfunk", category="course", expires=True, validity_period=24)
            QualificationType.objects.create(name="Elterngespräch geführt")  # „Sonstige“: kein MPF-Katalog
        renamed, created = self._events("qualification_type")
        self.assertEqual(renamed.external_id, "PAR_WETTK:w1")
        self.assertEqual(renamed.payload["fields"]["catalog"], "PAR_WETTK")
        self.assertEqual(created.external_id, "")
        self.assertEqual(
            created.payload["fields"],
            {"catalog": "PAR_LEHRG", "name": "Sprechfunk", "short_name": "", "validity_months": 24},
        )
        device = type("Device", (), {"job": self.job, "accepts_writes": True})()
        result = _handle_request(
            device,
            "bind",
            {"object_type": "qualification_type", "jfm_id": created.object_id, "external_id": "PAR_LEHRG:new"},
        )
        self.assertEqual(result["status"], "bound")

    def test_linked_type_in_use_cannot_be_deleted(self):
        from qualifications.models import Qualification

        Qualification.objects.create(
            member_id=self.member_id, type_id=self.award["jfm_id"], date_acquired=date(2024, 9, 14)
        )
        admin = User.objects.create_superuser("root", "r@example.org", "x")
        client = APIClient(SERVER_NAME="localhost")
        client.force_authenticate(admin)
        response = client.delete(f"/api/v1/qualifications/types/{self.award['jfm_id']}/")
        self.assertEqual(response.status_code, 400, response.content)
        self.assertEqual(Qualification.objects.count(), 1)
        self.assertEqual(client.delete(f"/api/v1/qualifications/types/{self.local_type.pk}/").status_code, 204)

    def test_bind_links_created_record(self):
        from qualifications.models import Qualification

        q = Qualification.objects.create(
            member_id=self.member_id, type_id=self.award["jfm_id"], date_acquired=date(2024, 9, 14)
        )
        device = type("Device", (), {"job": self.job, "accepts_writes": True})()
        result = _handle_request(
            device, "bind", {"object_type": "qualification", "jfm_id": q.pk, "external_id": "PER_WETTK:new"}
        )
        self.assertEqual(result["status"], "bound")
