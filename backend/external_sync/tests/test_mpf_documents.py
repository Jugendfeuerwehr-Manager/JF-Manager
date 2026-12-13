"""MPF-Prüfungen und -Dokumente (PoC-Schritt 9) und die Sichtbarkeit medizinischer Nachweise."""

import base64
import hashlib
import shutil
import tempfile
from datetime import date

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group as AuthGroup
from django.contrib.auth.models import Permission
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from departments.models import UserDepartmentRole
from external_sync.models import SyncBinding, SyncJob, SyncOutboxEvent
from external_sync.mpf.apply import ApplyError, apply_upsert, bind_existing, ensure_department
from external_sync.mpf.documents import (
    apply_attachment,
    apply_qualification,
    apply_qualification_type,
    attachment_content,
    delete_mirror,
)
from members.models import Attachment
from qualifications.api.filters import current_qualifications
from qualifications.models import Qualification, QualificationType

User = get_user_model()
PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"
_MEDIA = tempfile.mkdtemp(prefix="jfm-mpf-docs-")


def _sha(data):
    return hashlib.sha1(data).hexdigest()


@override_settings(MEDIA_ROOT=_MEDIA, PRIVATE_MEDIA_ROOT=_MEDIA)
class DocumentSyncTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(_MEDIA, ignore_errors=True)

    def setUp(self):
        self.job = SyncJob.objects.create(name="MPF", provider=SyncJob.Provider.MPF)
        self.department_id = ensure_department(self.job, source_key="PER:a", name="Einsatz", kind="einsatz")[
            "department_id"
        ]
        result = apply_upsert(
            self.job,
            "member",
            "PER:p1",
            {"name": "Nico", "lastname": "Klein", "birthday": "1990-01-01", "gender": "male", "joined": "2010-01-01"},
            department_id=self.department_id,
        )
        self.member_id = result["jfm_id"]
        self.g26 = apply_qualification_type(
            self.job, "PAR:g26", {"name": "G26.3", "validity_period": 36, "is_medical": True}
        )

    def _qualification(self, external_id="PRUEF:1", **fields):
        data = {
            "member_external_id": "PER:p1",
            "type_external_id": "PAR:g26",
            "date_acquired": "2025-03-30",
            "passed": True,
            "issued_by": "Heidelberg",
        }
        data.update(fields)
        return apply_qualification(self.job, external_id, data)

    def test_type_is_created_once_and_keeps_local_medical_flag(self):
        qualification_type = QualificationType.objects.get(pk=self.g26["jfm_id"])
        self.assertTrue(qualification_type.is_medical)
        self.assertEqual(qualification_type.validity_period, 36)
        qualification_type.is_medical = False  # Admin entscheidet im JF Manager
        qualification_type.save()
        again = apply_qualification_type(
            self.job, "PAR:g26", {"name": "G26.3", "validity_period": 36, "is_medical": True}
        )
        self.assertEqual(again["status"], "updated")
        self.assertFalse(QualificationType.objects.get(pk=self.g26["jfm_id"]).is_medical)
        self.assertEqual(QualificationType.objects.filter(name="G26.3").count(), 1)

    def test_existing_type_with_same_name_is_reused(self):
        existing = QualificationType.objects.create(name="Belastungsübung")
        result = apply_qualification_type(self.job, "PAR:bela", {"name": "belastungsübung", "validity_period": 12})
        self.assertEqual(result["jfm_id"], existing.pk)

    def test_qualification_expiry_is_derived_from_interval_when_missing(self):
        result = self._qualification()
        qualification = Qualification.objects.get(pk=result["jfm_id"])
        self.assertEqual(qualification.member_id, self.member_id)
        self.assertEqual(qualification.date_expires, date(2028, 3, 30))
        self.assertTrue(qualification.passed)
        # Explizites Gültig-bis aus MPF gewinnt; Entfernen rechnet neu.
        self._qualification(date_expires="2027-01-31")
        qualification.refresh_from_db()
        self.assertEqual(qualification.date_expires, date(2027, 1, 31))
        self._qualification(date_expires=None)
        qualification.refresh_from_db()
        self.assertEqual(qualification.date_expires, date(2028, 3, 30))
        self.assertEqual(Qualification.objects.count(), 1)

    def test_failed_examination_blocks_immediately(self):
        self._qualification("PRUEF:old", date_acquired="2024-01-10")
        self._qualification("PRUEF:new", date_acquired="2025-01-10", passed=False)
        self.assertFalse(current_qualifications(Qualification.objects.all()).exists())
        # Teilnahme-Regeln: gültig bis zum Vortag der nicht bestandenen Prüfung, danach nicht mehr.
        from participation.eligibility import load_facts

        entries = load_facts([self.member_id])[self.member_id].qualifications[self.g26["jfm_id"]]
        self.assertEqual(entries, [(date(2024, 1, 10), date(2025, 1, 9))])
        # Eine spätere bestandene Prüfung macht wieder gültig.
        self._qualification("PRUEF:retry", date_acquired="2025-03-01")
        current = current_qualifications(Qualification.objects.all())
        self.assertEqual([q.date_acquired for q in current], [date(2025, 3, 1)])

    def test_qualification_needs_bound_member_and_type(self):
        with self.assertRaises(ApplyError):
            self._qualification(member_external_id="PER:unknown")
        with self.assertRaises(ApplyError):
            self._qualification(type_external_id="PAR:unknown")

    def test_no_outbox_echo_for_mirrored_objects(self):
        SyncOutboxEvent.objects.all().delete()
        self._qualification()
        self.assertFalse(SyncOutboxEvent.objects.exists())

    def test_attachment_two_step_upload_with_dedup_and_revision(self):
        qualification_id = self._qualification()["jfm_id"]
        payload = {
            "owner_type": "qualification",
            "owner_external_id": "PRUEF:1",
            "name": "G26 Klein.pdf",
            "sha1": _sha(PDF),
            "external_ref": "MPFDOC://rev-1/G26 Klein.pdf",
        }
        self.assertEqual(apply_attachment(self.job, "DOKU:1", payload)["status"], "need_content")
        created = apply_attachment(self.job, "DOKU:1", {**payload, "content": base64.b64encode(PDF).decode()})
        self.assertEqual(created["status"], "created")
        attachment = Attachment.objects.get(pk=created["jfm_id"])
        self.assertEqual(attachment.content_object, Qualification.objects.get(pk=qualification_id))
        self.assertEqual(attachment.sha1, _sha(PDF))
        self.assertEqual(attachment.mime_type, "application/pdf")
        # Gleicher Inhalt: keine Übertragung nötig.
        self.assertEqual(apply_attachment(self.job, "DOKU:1", payload)["status"], "unchanged")
        # Neue Revision wird die aktuelle Fassung; die alte bleibt als Version erhalten (kein Echo nach MPF).
        SyncOutboxEvent.objects.all().delete()
        newer = PDF + b"% rev 2\n"
        revision = {**payload, "sha1": _sha(newer), "content": base64.b64encode(newer).decode()}
        with self.captureOnCommitCallbacks(execute=True):
            replaced = apply_attachment(self.job, "DOKU:1", revision)
        self.assertEqual(replaced, {"status": "replaced", "jfm_id": attachment.pk})
        self.assertEqual(Attachment.objects.count(), 1)
        attachment.refresh_from_db()
        self.assertEqual(attachment.sha1, _sha(newer))
        old = attachment.versions.get()
        self.assertEqual((old.number, old.sha1, old.replaced_note), (1, _sha(PDF), "Neue Revision aus MPF"))
        with old.file.open("rb") as stream:
            self.assertEqual(stream.read(), PDF)
        self.assertFalse(SyncOutboxEvent.objects.filter(object_type="attachment").exists())

    def test_earlier_mpf_revisions_become_versions_in_date_order(self):
        from external_sync.mpf.documents import apply_attachment_version

        self._qualification()
        current = PDF + b"% rev 3\n"
        payload = {"owner_type": "qualification", "owner_external_id": "PRUEF:1", "name": "G26.pdf", "sha1": _sha(current)}
        apply_attachment(self.job, "DOKU:9", {**payload, "content": base64.b64encode(current).decode()})
        first, second = PDF + b"% rev 1\n", PDF + b"% rev 2\n"

        def send(data, when, with_content=True):
            body = {"sha1": _sha(data), "created_at": when, "hdz": "LH", "mime": "application/pdf"}
            if with_content:
                body["content"] = base64.b64encode(data).decode()
            return apply_attachment_version(self.job, "DOKU:9", body)

        # Neuere zuerst übertragen: Nummern richten sich trotzdem nach dem Datum.
        self.assertEqual(send(second, "2024-05-01T10:00:00", with_content=False)["status"], "need_content")
        self.assertEqual(send(second, "2024-05-01T10:00:00")["status"], "created")
        self.assertEqual(send(first, "2023-01-15T08:30:00")["status"], "created")
        self.assertEqual(send(first, "2023-01-15T08:30:00")["status"], "unchanged")
        self.assertEqual(send(current, "2025-01-01T00:00:00", with_content=False)["status"], "unchanged")
        attachment = Attachment.objects.get()
        rows = list(attachment.versions.order_by("number").values_list("number", "sha1", "note"))
        self.assertEqual(
            rows, [(1, _sha(first), "Revision aus MPF (LH)"), (2, _sha(second), "Revision aus MPF (LH)")]
        )
        from members.attachment_versions import current_info

        self.assertEqual(current_info(attachment)["number"], 3)
        with self.assertRaises(ApplyError):
            apply_attachment_version(self.job, "DOKU:unknown", {"sha1": _sha(first)})

    def test_attachment_rejects_wrong_hash_and_disallowed_content(self):
        self._qualification()
        base = {"owner_type": "qualification", "owner_external_id": "PRUEF:1", "name": "x.pdf"}
        with self.assertRaises(ApplyError):
            apply_attachment(self.job, "DOKU:2", {**base, "sha1": "0" * 40, "content": base64.b64encode(PDF).decode()})
        exe = b"MZ\x90\x00binary"
        with self.assertRaises(ApplyError):
            apply_attachment(
                self.job,
                "DOKU:3",
                {**base, "name": "tool.exe", "sha1": _sha(exe), "content": base64.b64encode(exe).decode()},
            )
        self.assertFalse(Attachment.objects.exists())

    def test_smartphone_mpo_photo_is_accepted_as_jpeg(self):
        import io

        from PIL import Image

        self._qualification()
        buffer = io.BytesIO()
        frames = [Image.new("RGB", (8, 8), "red"), Image.new("RGB", (8, 8), "blue")]
        frames[0].save(buffer, format="MPO", save_all=True, append_images=frames[1:])
        data = buffer.getvalue()
        self.assertEqual(Image.open(io.BytesIO(data)).format, "MPO")
        result = apply_attachment(
            self.job,
            "DOKU:mpo",
            {
                "owner_type": "qualification",
                "owner_external_id": "PRUEF:1",
                "name": "G26 Foto.jpeg",
                "sha1": _sha(data),
                "content": base64.b64encode(data).decode(),
            },
        )
        self.assertEqual(result["status"], "created")
        self.assertEqual(Attachment.objects.get(pk=result["jfm_id"]).mime_type, "image/jpeg")

    def test_existing_identical_file_is_bound_instead_of_duplicated(self):
        qualification = Qualification.objects.get(pk=self._qualification()["jfm_id"])
        from django.core.files.base import ContentFile

        manual = Attachment(content_object=qualification, name="manuell.pdf", sha1=_sha(PDF))
        manual.file = ContentFile(PDF, name="manuell.pdf")
        manual.save()
        result = apply_attachment(
            self.job,
            "DOKU:1",
            {"owner_type": "qualification", "owner_external_id": "PRUEF:1", "name": "G26.pdf", "sha1": _sha(PDF)},
        )
        self.assertEqual(result, {"status": "bound", "jfm_id": manual.pk})

    def _upload(self, owner, data=PDF, name="Nachweis.pdf"):
        from django.core.files.base import ContentFile

        attachment = Attachment(content_object=owner, name=name, description="Scan vom Lehrgang")
        attachment.file = ContentFile(data, name=name)
        with self.captureOnCommitCallbacks(execute=True):
            attachment.save()
        return attachment

    def test_jfm_upload_on_synced_owner_goes_to_mpf(self):
        qualification = Qualification.objects.get(pk=self._qualification()["jfm_id"])
        SyncOutboxEvent.objects.all().delete()
        attachment = self._upload(qualification)
        self.assertEqual(attachment.sha1, _sha(PDF))  # Hash entsteht beim Upload
        event = SyncOutboxEvent.objects.get(object_type="attachment")
        self.assertEqual(event.operation, "upsert")
        self.assertEqual(event.external_id, "")
        fields = event.payload["fields"]
        self.assertEqual((fields["owner_type"], fields["owner_external_id"]), ("qualification", "PRUEF:1"))
        self.assertEqual((fields["sha1"], fields["mime"], fields["size"]), (_sha(PDF), "application/pdf", len(PDF)))
        # Connector holt den Inhalt und verknüpft danach den neuen PER_DOKU-Datensatz.
        content = attachment_content(self.job, attachment.pk)
        self.assertEqual(base64.b64decode(content["content"]), PDF)
        bind_existing(self.job, "attachment", attachment.pk, "PER_DOKU:new")
        # Gleiche Datei kommt beim nächsten Lesen aus MPF zurück: kein Duplikat.
        echo = apply_attachment(
            self.job,
            "PER_DOKU:new",
            {"owner_type": "qualification", "owner_external_id": "PRUEF:1", "name": "Nachweis.pdf", "sha1": _sha(PDF)},
        )
        self.assertEqual(echo["status"], "unchanged")
        self.assertEqual(Attachment.objects.count(), 1)

    def test_member_documents_and_targeted_deletes(self):
        from members.models import Member

        member = Member.objects.get(pk=self.member_id)
        attachment = self._upload(member, name="Führerschein.pdf")
        event = SyncOutboxEvent.objects.filter(object_type="attachment").latest("id")
        self.assertEqual(event.payload["fields"]["owner_external_id"], "PER:p1")
        bind_existing(self.job, "attachment", attachment.pk, "PER_DOKU:m1")
        with self.captureOnCommitCallbacks(execute=True):
            attachment.delete()
        deleted = SyncOutboxEvent.objects.filter(object_type="attachment").latest("id")
        self.assertEqual((deleted.operation, deleted.external_id), ("delete", "PER_DOKU:m1"))
        # Wird die Prüfung selbst gelöscht, bleibt das Dokument in MPF an seiner Prüfung.
        qualification = Qualification.objects.get(pk=self._qualification()["jfm_id"])
        on_exam = self._upload(qualification)
        bind_existing(self.job, "attachment", on_exam.pk, "PER_DOKU:q1")
        SyncOutboxEvent.objects.all().delete()
        with self.captureOnCommitCallbacks(execute=True):
            qualification.delete()
        self.assertFalse(SyncOutboxEvent.objects.filter(object_type="attachment").exists())

    def test_attachments_outside_the_sync_are_not_reported_or_served(self):
        from members.models import Member

        stranger = Member.objects.create(name="Ohne", lastname="Abgleich")
        SyncOutboxEvent.objects.all().delete()
        attachment = self._upload(stranger)
        self.assertFalse(SyncOutboxEvent.objects.exists())
        with self.assertRaises(ApplyError):
            attachment_content(self.job, attachment.pk)

    def test_delete_in_source_removes_mirror_but_keeps_type(self):
        self._qualification()
        self.assertEqual(delete_mirror(self.job, "qualification", "PRUEF:1")["status"], "deleted")
        self.assertFalse(Qualification.objects.exists())
        self.assertEqual(delete_mirror(self.job, "qualification_type", "PAR:g26")["status"], "ignored")
        self.assertTrue(QualificationType.objects.filter(pk=self.g26["jfm_id"]).exists())
        self.assertTrue(SyncBinding.objects.get(job=self.job, object_type="qualification_type").is_deleted_in_source)


@override_settings(MEDIA_ROOT=_MEDIA, PRIVATE_MEDIA_ROOT=_MEDIA)
class MedicalVisibilityTests(TestCase):
    """G26 & Co.: Nachweise und Anhänge nur mit members.view_member_health in der Abteilung des Mitglieds."""

    def setUp(self):
        job = SyncJob.objects.create(name="MPF", provider=SyncJob.Provider.MPF)
        self.department_id = ensure_department(job, source_key="PER:a", name="Einsatz", kind="einsatz")["department_id"]
        member_id = apply_upsert(
            job,
            "member",
            "PER:p1",
            {"name": "Nico", "lastname": "Klein", "birthday": "1990-01-01", "gender": "male", "joined": "2010-01-01"},
            department_id=self.department_id,
        )["jfm_id"]
        medical = QualificationType.objects.create(name="G26.3", is_medical=True)
        normal = QualificationType.objects.create(name="Sprechfunk")
        self.g26 = Qualification.objects.create(type=medical, member_id=member_id, date_acquired=date(2025, 1, 1))
        self.radio = Qualification.objects.create(type=normal, member_id=member_id, date_acquired=date(2025, 1, 1))
        attachment = Attachment(content_object=self.g26, name="g26.pdf")
        from django.core.files.base import ContentFile

        attachment.file = ContentFile(PDF, name="g26.pdf")
        attachment.save()
        self.attachment = attachment

    def _user(self, username, *codenames):
        user = User.objects.create_user(username=username, password="x")
        group = AuthGroup.objects.create(name=f"g-{username}")
        group.permissions.add(*Permission.objects.filter(codename__in=codenames))
        role = UserDepartmentRole.objects.create(user=user, department_id=self.department_id)
        role.groups.add(group)
        client = APIClient()
        client.force_authenticate(user)
        return client

    def _ids(self, client):
        response = client.get("/api/v1/qualifications/")
        self.assertEqual(response.status_code, 200)
        rows = response.data["results"] if isinstance(response.data, dict) else response.data
        return {row["id"] for row in rows}

    def test_without_health_right_medical_records_and_files_are_hidden(self):
        client = self._user("leser", "view_qualification", "view_all_qualifications", "view_member")
        self.assertEqual(self._ids(client), {self.radio.pk})
        self.assertEqual(client.get(f"/api/v1/qualifications/{self.g26.pk}/").status_code, 404)
        self.assertEqual(client.get(f"/api/v1/attachments/{self.attachment.pk}/").status_code, 404)
        stats = client.get("/api/v1/qualifications/statistics/").data
        self.assertEqual(stats["total_qualifications"], 1)

    def test_with_health_right_medical_records_and_files_are_visible(self):
        client = self._user(
            "arzt", "view_qualification", "view_all_qualifications", "view_member", "view_member_health"
        )
        self.assertEqual(self._ids(client), {self.radio.pk, self.g26.pk})
        self.assertEqual(client.get(f"/api/v1/attachments/{self.attachment.pk}/").status_code, 200)
