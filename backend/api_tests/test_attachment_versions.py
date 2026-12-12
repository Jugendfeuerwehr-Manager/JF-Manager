"""Anhang-Versionen: ersetzen, alle Fassungen sehen, eine wiederherstellen - Rechte wie beim Besitzer."""

import hashlib
import tempfile

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from rest_framework.test import APITestCase

from departments.models import Department, UserDepartmentRole
from members.models import Attachment, AttachmentVersion, Member

PDF_1 = b"%PDF-1.4\n% Version eins\n%%EOF\n"
PDF_2 = b"%PDF-1.4\n% Version zwei mit Markierung\n%%EOF\n"


@override_settings(MEDIA_ROOT=tempfile.mkdtemp(prefix="jf-versions-"))
class AttachmentVersionTests(APITestCase):
    def setUp(self):
        self.department = Department.objects.create(name="Nord", code="north")
        self.user = get_user_model().objects.create_user(username="editor", password="test-password-long")
        self.group = Group.objects.create(name="Members editor")
        self.group.permissions.add(Permission.objects.get(codename="view_member"))
        role = UserDepartmentRole.objects.create(user=self.user, department=self.department)
        role.groups.add(self.group)
        self.member = Member.objects.create(name="Visible", lastname="Member")
        self.member.departments.add(self.department)
        self.attachment = Attachment(content_object=self.member, name="Bescheid")
        self.attachment.file.save("bescheid.pdf", ContentFile(PDF_1), save=False)
        self.attachment.save()
        self.url = f"/api/v1/attachments/{self.attachment.pk}/"
        self.client.force_authenticate(self.user)

    def _replace(self, content=PDF_2, note="markiert"):
        upload = SimpleUploadedFile("bescheid.pdf", content, content_type="application/pdf")
        return self.client.post(f"{self.url}replace/", {"file": upload, "note": note}, format="multipart")

    def test_view_right_sees_versions_but_cannot_replace(self):
        listing = self.client.get(f"{self.url}versions/").json()
        self.assertEqual([v["number"] for v in listing["versions"]], [1])
        self.assertFalse(listing["may_change"])
        self.assertEqual(self._replace().status_code, 404)  # Schreibrecht fehlt: wie bei allen Änderungen
        self.assertFalse(AttachmentVersion.objects.exists())

    def test_replace_keeps_old_version_and_restore_adds_a_new_one(self):
        self.group.permissions.add(Permission.objects.get(codename="change_member"))
        old_sha = hashlib.sha1(PDF_1).hexdigest()  # Inhaltskennung wie im Modell
        # Commit-Hooks ausführen: django_cleanup löscht dabei die abgelöste Datei - die Version braucht eine eigene
        with self.captureOnCommitCallbacks(execute=True):
            self.assertEqual(self._replace().status_code, 200)
        self.attachment.refresh_from_db()
        self.assertNotEqual(self.attachment.sha1, old_sha)
        listing = self.client.get(f"{self.url}versions/").json()
        self.assertEqual([(v["number"], v["current"]) for v in listing["versions"]], [(2, True), (1, False)])
        self.assertEqual(listing["versions"][0]["note"], "markiert")
        old = listing["versions"][1]
        file_response = self.client.get(f"{self.url}versions/{old['id']}/file/")
        self.assertEqual(file_response.status_code, 200)
        self.assertEqual(b"".join(file_response.streaming_content), PDF_1)

        with self.captureOnCommitCallbacks(execute=True):
            self.assertEqual(self.client.post(f"{self.url}versions/{old['id']}/restore/").status_code, 200)
        self.attachment.refresh_from_db()
        self.assertEqual(self.attachment.sha1, old_sha)  # Inhalt von Version 1 ist wieder aktuell
        listing = self.client.get(f"{self.url}versions/").json()
        self.assertEqual([v["number"] for v in listing["versions"]], [3, 2, 1])
        self.assertIn("Version 1 wiederhergestellt", listing["versions"][0]["note"])
        for version in AttachmentVersion.objects.all():  # jede Fassung ist weiter lesbar
            with version.file.open("rb") as handle:
                self.assertTrue(handle.read().startswith(b"%PDF"))

    def test_restore_of_a_lost_file_is_refused_clearly(self):
        self.group.permissions.add(Permission.objects.get(codename="change_member"))
        self._replace()
        version = AttachmentVersion.objects.get()
        version.file.delete(save=True)
        response = self.client.post(f"{self.url}versions/{version.pk}/restore/")
        self.assertEqual(response.status_code, 400)
        self.assertIn("nicht mehr vorhanden", str(response.json()))

    def test_replace_needs_a_file(self):
        self.group.permissions.add(Permission.objects.get(codename="change_member"))
        self.assertEqual(self.client.post(f"{self.url}replace/", {}, format="multipart").status_code, 400)
