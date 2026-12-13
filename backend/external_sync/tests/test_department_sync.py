"""Abteilungen JF Manager ↔ MPF: neue Abteilungen und Umbenennungen erzeugen Ausgangsereignisse,
Schwesterabteilungen folgen dem Grundnamen, MPF-Umbenennungen kommen ohne Echo an."""

from django.test import TestCase

from departments.models import Department
from external_sync.models import SyncJob, SyncOutboxEvent
from external_sync.mpf.apply import ensure_department
from external_sync.mpf.departments import base_name

ABT = "B0A39251-510A-4A19-AFAF-CC6DE082EFFC"


class DepartmentSyncTests(TestCase):
    def setUp(self):
        self.job = SyncJob.objects.create(name="MPF", provider=SyncJob.Provider.MPF, enabled=True)
        ids = {}
        for prefix, kind, label in (
            ("PER", "einsatz", "Einsatzabteilung"),
            ("JUG", "jugend", "Jugendfeuerwehr"),
            ("KIN", "kinder", "Kinderfeuerwehr"),
        ):
            ids[prefix] = ensure_department(
                self.job, source_key=f"{prefix}:{ABT}", name=f"Laudenbach – {label}", kind=kind
            )["department_id"]
        self.per, self.jug, self.kin = (Department.objects.get(pk=ids[p]) for p in ("PER", "JUG", "KIN"))
        SyncOutboxEvent.objects.all().delete()

    def _events(self, department):
        return SyncOutboxEvent.objects.filter(job=self.job, object_type="department", object_id=department.pk)

    def test_base_name(self):
        self.assertEqual(base_name("Laudenbach – Jugendfeuerwehr"), "Laudenbach")
        self.assertEqual(base_name("Laudenbach - Kinderfeuerwehr", "kinder"), "Laudenbach")
        self.assertEqual(base_name("Hemsbach"), "Hemsbach")

    def test_rename_follows_siblings_and_emits_events(self):
        with self.captureOnCommitCallbacks(execute=True):
            self.jug.name = "Laudenbach-Süd – Jugendfeuerwehr"
            self.jug.save()
        self.per.refresh_from_db()
        self.kin.refresh_from_db()
        self.assertEqual(self.per.name, "Laudenbach-Süd – Einsatzabteilung")
        self.assertEqual(self.kin.name, "Laudenbach-Süd – Kinderfeuerwehr")
        event = self._events(self.jug).get()
        self.assertEqual(event.external_id, f"JUG:{ABT}")
        self.assertEqual(event.payload["fields"]["name"], "Laudenbach-Süd – Jugendfeuerwehr")
        self.assertTrue(self._events(self.per).exists())

    def test_custom_sibling_name_is_kept(self):
        self.kin.name = "Löschzwerge"
        self.kin.save()
        with self.captureOnCommitCallbacks(execute=True):
            self.jug.name = "Süd – Jugendfeuerwehr"
            self.jug.save()
        self.kin.refresh_from_db()
        self.assertEqual(self.kin.name, "Löschzwerge")

    def test_new_department_is_sent_once_job_exists(self):
        with self.captureOnCommitCallbacks(execute=True):
            new = Department.objects.create(name="Hemsbach – Jugendfeuerwehr", kind="jugend", code="hemsbach-jf")
            music = Department.objects.create(name="Musikzug", kind="musik", code="musik")
        event = self._events(new).get()
        self.assertEqual(event.external_id, "")
        self.assertEqual(event.payload["fields"]["kind"], "jugend")
        self.assertFalse(self._events(music).exists())

    def test_rename_from_mpf_only_when_name_unchanged_locally(self):
        result = ensure_department(
            self.job,
            source_key=f"JUG:{ABT}",
            name="Laudenbach-Nord – Jugendfeuerwehr",
            kind="jugend",
            rename_from="Laudenbach – Jugendfeuerwehr",
        )
        self.assertEqual(result["status"], "bound")
        self.jug.refresh_from_db()
        self.assertEqual(self.jug.name, "Laudenbach-Nord – Jugendfeuerwehr")
        self.assertFalse(self._events(self.jug).exists())  # kein Echo nach MPF
        self.per.refresh_from_db()
        self.assertEqual(self.per.name, "Laudenbach – Einsatzabteilung")  # Schwestern folgen über ihre eigene Quelle

        self.kin.name = "Löschzwerge"
        self.kin.save()
        ensure_department(
            self.job,
            source_key=f"KIN:{ABT}",
            name="Laudenbach-Nord – Kinderfeuerwehr",
            kind="kinder",
            rename_from="Laudenbach – Kinderfeuerwehr",
        )
        self.kin.refresh_from_db()
        self.assertEqual(self.kin.name, "Löschzwerge")
