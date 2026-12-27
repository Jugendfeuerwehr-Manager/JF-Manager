"""Deleting a record that is still in use names the reason instead of failing with a server error."""

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from inventory.models import Category, Item, StorageLocation, Transaction


class ProtectedDeletionTests(TestCase):
    def setUp(self):
        user = get_user_model().objects.create_superuser("admin", password="x")
        self.client = APIClient()
        self.client.force_authenticate(user)
        self.category = Category.objects.create(name="Kleidung")
        self.item = Item.objects.create(name="Jacke", category=self.category)
        self.location = StorageLocation.objects.create(name="Lager")
        Transaction.objects.create(transaction_type="IN", item=self.item, target=self.location, quantity=1, user=user)

    def test_reason_is_named_and_nothing_is_deleted(self):
        for path, record in (("categories", self.category), ("items", self.item), ("locations", self.location)):
            with self.subTest(path=path):
                response = self.client.delete(f"/api/v1/inventory/{path}/{record.pk}/")
                self.assertEqual(response.status_code, 409)
                self.assertIn("noch verwendet", response.json()["detail"])
                # Single entries may belong to a department the user cannot see.
                self.assertNotIn("Jacke", response.json()["detail"])
                self.assertTrue(type(record).objects.filter(pk=record.pk).exists())

    def test_unused_record_is_deleted(self):
        unused = Category.objects.create(name="Leer")
        self.assertEqual(self.client.delete(f"/api/v1/inventory/categories/{unused.pk}/").status_code, 204)

    def test_missing_right_comes_first(self):
        plain = get_user_model().objects.create_user("ohne", password="x")
        self.client.force_authenticate(plain)
        response = self.client.delete(f"/api/v1/inventory/categories/{self.category.pk}/")
        self.assertIn(response.status_code, (403, 404))
        self.client.force_authenticate(None)
        response = self.client.delete(f"/api/v1/inventory/categories/{self.category.pk}/")
        self.assertIn(response.status_code, (401, 403))
