"""Gerätegruppen: Name und Reihenfolge im JF Manager pflegen; nur mit Recht."""

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase
from rest_framework.test import APIClient

from equipment.models import EquipmentGroup


class EquipmentGroupEditTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user("gw", password="pw-long-123")
        self.user.user_permissions.add(Permission.objects.get(codename="view_asset"))
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.kld = EquipmentGroup.objects.get(code="KLD")
        self.gas = EquipmentGroup.objects.get_or_create(code="GAS", defaults={"name": "GAS"})[0]

    def test_needs_the_right(self):
        response = self.client.patch(f"/api/v1/equipment/groups/{self.kld.pk}/", {"name": "Kleidung"}, format="json")
        self.assertEqual(response.status_code, 403)

    def test_rename_and_reorder(self):
        self.user.user_permissions.add(Permission.objects.get(codename="change_equipmentgroup"))
        self.user = get_user_model().objects.get(pk=self.user.pk)  # Rechte-Cache leeren
        self.client.force_authenticate(self.user)
        response = self.client.patch(
            f"/api/v1/equipment/groups/{self.kld.pk}/", {"name": "Einsatzkleidung"}, format="json"
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["name"], "Einsatzkleidung")
        self.assertEqual(
            self.client.patch(f"/api/v1/equipment/groups/{self.kld.pk}/", {"name": "  "}, format="json").status_code,
            400,
        )
        self.client.post("/api/v1/equipment/groups/reorder/", {"ids": [self.gas.pk, self.kld.pk]}, format="json")
        self.gas.refresh_from_db()
        self.kld.refresh_from_db()
        self.assertLess(self.gas.sort_order, self.kld.sort_order)
