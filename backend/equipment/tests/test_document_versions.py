"""Versionen auch für Gerätedokumente: Rechte wie beim Hochladen (Prüfung: prüfen, Stück: ändern, Ansehen: sehen)."""

import tempfile
from datetime import date

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from departments.models import Department, UserDepartmentRole
from equipment.models import Asset, AssetInspection, EquipmentGroup, GroupAccess
from members.models import Attachment

PDF_1 = b"%PDF-1.4\n% Pruefbericht\n%%EOF\n"
PDF_2 = b"%PDF-1.4\n% Pruefbericht korrigiert\n%%EOF\n"


@override_settings(MEDIA_ROOT=tempfile.mkdtemp(prefix="jf-eq-versions-"))
class EquipmentDocumentVersionTests(TestCase):
    def setUp(self):
        department = Department.objects.create(name="Einsatz", code="einsatz")
        gas, kld = EquipmentGroup.objects.get(code="GAS"), EquipmentGroup.objects.get(code="KLD")
        self.lu = Asset.objects.create(group=gas, department=department, number="LU-1", name="Lungenautomat")
        self.jacket = Asset.objects.create(group=kld, department=department, number="J-1", name="Jacke")
        inspection = AssetInspection.objects.create(asset=self.lu, title="LU", date=date(2026, 12, 1), result="passed")
        self.on_inspection = self._attach(inspection, "bericht.pdf")
        self.on_jacket = self._attach(self.jacket, "jacke.pdf")

        self.user = get_user_model().objects.create_user("agw", password="x")
        role = Group.objects.create(name="agw")
        role.permissions.set(
            Permission.objects.filter(
                content_type__app_label="equipment",
                codename__in=["view_asset", "view_assetinspection", "add_assetinspection"],
            )
        )
        GroupAccess.objects.create(role=role, group=gas, level=GroupAccess.Level.INSPECT)
        GroupAccess.objects.create(role=role, group=kld, level=GroupAccess.Level.VIEW)
        UserDepartmentRole.objects.create(user=self.user, department=department).groups.add(role)
        self.client = APIClient(SERVER_NAME="localhost")
        self.client.force_authenticate(self.user)

    @staticmethod
    def _attach(owner, name):
        attachment = Attachment(content_object=owner, name=name)
        attachment.file.save(name, ContentFile(PDF_1), save=False)
        attachment.save()
        return attachment

    def _replace(self, attachment):
        upload = SimpleUploadedFile("neu.pdf", PDF_2, content_type="application/pdf")
        return self.client.post(f"/api/v1/attachments/{attachment.pk}/replace/", {"file": upload}, format="multipart")

    def test_inspector_replaces_inspection_document_and_sees_versions(self):
        listing = self.client.get(f"/api/v1/attachments/{self.on_inspection.pk}/versions/")
        self.assertEqual(listing.status_code, 200)
        self.assertTrue(listing.json()["may_change"])
        with self.captureOnCommitCallbacks(execute=True):
            self.assertEqual(self._replace(self.on_inspection).status_code, 200)
        numbers = [v["number"] for v in self.client.get(f"/api/v1/attachments/{self.on_inspection.pk}/versions/").json()["versions"]]
        self.assertEqual(numbers, [2, 1])
        rows = self.client.get(f"/api/v1/equipment/inspections/{self.on_inspection.object_id}/").json()["attachments"]
        self.assertEqual(rows[0]["version"], 2)

    def test_view_only_group_sees_versions_but_cannot_replace(self):
        listing = self.client.get(f"/api/v1/attachments/{self.on_jacket.pk}/versions/").json()
        self.assertFalse(listing["may_change"])
        self.assertEqual(self._replace(self.on_jacket).status_code, 403)
        self.assertFalse(self.on_jacket.versions.exists())

    def test_without_equipment_rights_nothing_is_visible(self):
        stranger = get_user_model().objects.create_user("x", password="x")
        self.client.force_authenticate(stranger)
        self.assertEqual(self.client.get(f"/api/v1/attachments/{self.on_inspection.pk}/versions/").status_code, 404)
