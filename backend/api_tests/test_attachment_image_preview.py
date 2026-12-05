"""Große Fotos/Scans: höhere Upload-Grenze, verkleinerte Fassung für den Browser."""

import io
import tempfile

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from PIL import Image
from rest_framework.exceptions import ValidationError
from rest_framework.test import APITestCase

from departments.models import Department, UserDepartmentRole
from jf_manager_backend.upload_safety import validate_upload
from members.models import Attachment, Member


def _jpeg(width, height, quality=40):
    buffer = io.BytesIO()
    Image.new("RGB", (width, height), (200, 30, 30)).save(buffer, format="JPEG", quality=quality)
    return buffer.getvalue()


class ImageLimitTests(APITestCase):
    def test_large_scan_is_accepted(self):
        upload = SimpleUploadedFile("scan.jpg", _jpeg(6000, 4500), content_type="image/jpeg")  # 27 MP
        self.assertEqual(validate_upload(upload), "image/jpeg")

    def test_pixel_bomb_and_oversized_pdf_are_rejected(self):
        with self.assertRaises(ValidationError):
            validate_upload(SimpleUploadedFile("huge.jpg", _jpeg(10000, 9000, quality=5)))  # 90 MP
        with self.assertRaises(ValidationError):
            validate_upload(SimpleUploadedFile("big.pdf", b"%PDF-1.4" + b"0" * (11 * 1024 * 1024)))


class ImagePreviewTests(APITestCase):
    def setUp(self):
        department = Department.objects.create(name="Nord", code="north")
        self.user = get_user_model().objects.create_user(username="viewer", password="test-password-long")
        group = Group.objects.create(name="Viewer")
        group.permissions.add(Permission.objects.get(codename="view_member"))
        UserDepartmentRole.objects.create(user=self.user, department=department).groups.add(group)
        self.member = Member.objects.create(name="Visible", lastname="Member")
        self.member.departments.add(department)
        self.client.force_authenticate(self.user)

    def test_preview_is_scaled_and_cached(self):
        with tempfile.TemporaryDirectory() as root, override_settings(MEDIA_ROOT=root):
            attachment = Attachment(content_object=self.member, name="Foto")
            attachment.file = SimpleUploadedFile("foto.jpg", _jpeg(4000, 3000))
            attachment.save()
            data = self.client.get(f"/api/v1/attachments/{attachment.pk}/").data
            self.assertIn("?w=1600", data["preview_url"])
            self.assertIn("?w=400", data["thumbnail_url"])
            for _ in range(2):  # zweiter Abruf kommt aus dem Cache
                response = self.client.get(data["preview_url"])
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response["Content-Type"], "image/jpeg")
                with Image.open(io.BytesIO(b"".join(response.streaming_content))) as image:
                    self.assertEqual(image.size, (1600, 1200))
            self.assertEqual(self.client.get(data["file_url"] + "?w=999").status_code, 404)
            original = self.client.get(data["file_url"])
            with Image.open(io.BytesIO(b"".join(original.streaming_content))) as image:
                self.assertEqual(image.size, (4000, 3000))

    def test_non_images_have_no_preview(self):
        with tempfile.TemporaryDirectory() as root, override_settings(MEDIA_ROOT=root):
            attachment = Attachment(content_object=self.member, name="Dokument")
            attachment.file = SimpleUploadedFile("doc.pdf", b"%PDF-1.4 test")
            attachment.save()
            data = self.client.get(f"/api/v1/attachments/{attachment.pk}/").data
            self.assertIsNone(data["preview_url"])
