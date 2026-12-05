"""MP-FEUER-Werdegang (PER_HIST → members.Event) und Leistungsabzeichen als Qualifikation (Phase E)."""

from datetime import date

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from external_sync.models import SyncBinding, SyncJob, SyncOutboxEvent
from external_sync.mp_feuer.apply import apply_upsert, ensure_department
from external_sync.mp_feuer.consumer import _handle_request
from external_sync.mp_feuer.history import apply_member_events, delete_history
from members.api_serializers import EventSerializer
from members.models import Event, EventType

User = get_user_model()


class HistorySyncTests(TestCase):
    def setUp(self):
        self.job = SyncJob.objects.create(name="MPF", provider=SyncJob.Provider.MP_FEUER)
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
        # Spiegel aus MP-FEUER erzeugt keine Ausgangsereignisse (kein Echo)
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
        self.assertEqual(data[0]["synced_from"], "MP-FEUER")
        self.assertIsNone(data[1]["synced_from"])
        serializer = EventSerializer(own, data={"end_date": "2019-01-01"}, partial=True)
        self.assertFalse(serializer.is_valid())
        self.assertIn("end_date", serializer.errors)


class EventApiTests(TestCase):
    def test_event_api_exposes_period_fields(self):
        user = User.objects.create_superuser("admin", "admin@example.org", "pw")
        job = SyncJob.objects.create(name="MPF", provider=SyncJob.Provider.MP_FEUER)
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
        self.assertEqual(rows[0]["synced_from"], "MP-FEUER")
