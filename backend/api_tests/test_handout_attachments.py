"""Issue #67: Anhänge aus der Bibliothek lassen sich im Handout nicht öffnen oder herunterladen."""

import tempfile
import time as clock
from datetime import date, time
from unittest import mock

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from rest_framework.test import APITestCase

from departments.models import Department, UserDepartmentRole
from members.models import Attachment
from training.copying import copied_files, copy_owned_files
from training.models import LibraryBlock, TrainingBlock, TrainingSession


class HandoutAttachmentTests(APITestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        settings = override_settings(MEDIA_ROOT=root.name)
        settings.enable()
        self.addCleanup(settings.disable)
        self.department = Department.objects.create(name="A", code="handout-a")
        self.other = Department.objects.create(name="B", code="handout-b")
        readers = Group.objects.create(name="Training lesen")
        readers.permissions.add(*Permission.objects.filter(codename__in=["view_trainingsession", "view_trainingblock"]))
        self.user = get_user_model().objects.create_user(username="handout-reader")
        for department in (self.department, self.other):
            UserDepartmentRole.objects.create(user=self.user, department=department).groups.add(readers)
        session = TrainingSession.objects.create(
            title="Übung",
            status="published",
            date=date(2030, 1, 1),
            start_time=time(18),
            end_time=time(20),
            department=self.department,
        )
        library = LibraryBlock.objects.create(title="Knoten")
        Attachment.objects.create(
            content_object=library, name="Knotenkunde.pdf", file=SimpleUploadedFile("knoten.pdf", b"%PDF-1.4\n%%EOF\n")
        )
        block = TrainingBlock.objects.create(
            session=session, title="Knoten", duration_minutes=30, library_block=library
        )
        with copied_files() as files:
            copy_owned_files(library, block, self.user, files, referenced_only=True)
        self.session = session
        self.client.force_authenticate(self.user)

    def file_url(self, department):
        handout = self.client.get(f"/api/v1/training/sessions/{self.session.pk}/handout/", {"department": department})
        self.assertEqual(handout.status_code, 200, handout.content)
        attachments = [a for b in handout.json()["blocks"] for a in b.get("attachments", [])]
        self.assertEqual(len(attachments), 1)
        return attachments[0]["file_url"]

    def download(self, url, department):
        response = self.client.get(url, {"department": department})
        if response.status_code == 200:
            b"".join(response.streaming_content)
        return response.status_code

    def test_reader_can_download_library_attachment_from_handout(self):
        url = self.file_url(self.department.pk)
        self.assertEqual(self.download(url, self.department.pk), 200)

    def test_handout_link_still_works_after_reading_for_a_while(self):
        """Das Handout bleibt beim Üben lange offen; der Link darf nicht nach fünf Minuten verfallen."""
        url = self.file_url(self.department.pk)
        later = clock.time() + 60 * 60
        with mock.patch("django.core.signing.time.time", return_value=later):
            self.assertEqual(self.download(url, self.department.pk), 200)

    def test_old_link_expires_and_rights_are_checked_again(self):
        url = self.file_url(self.department.pk)
        with mock.patch("django.core.signing.time.time", return_value=clock.time() + 13 * 60 * 60):
            self.assertEqual(self.download(url, self.department.pk), 404)
        self.user.department_roles.all().delete()  # Rechte entzogen: gültiger Link hilft nicht
        self.assertEqual(self.download(url, self.department.pk), 404)
        self.client.force_authenticate(None)
        self.assertIn(self.download(url, self.department.pk), (401, 403))
