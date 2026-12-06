"""Deleting a count that was never booked: administrators only, booked counts stay."""

from django.contrib.auth import get_user_model
from rest_framework import status

from stocktaking.models import StockCount, StockCountLine

from .test_stock_counts import BASE, StockCountTestBase, role


class StockCountDeleteTest(StockCountTestBase):
    def setUp(self):
        super().setUp()
        users = get_user_model()
        self.admin = users.objects.create_superuser(username="admin", password="pw12345")
        self.department_admin = users.objects.create_user(username="dept-admin", password="pw12345")
        role(self.department_admin, self.dept, "view_stockcount", "delete_stockcount", name="dept-admin")
        self.foreign_admin = users.objects.create_user(username="foreign-admin", password="pw12345")
        role(self.foreign_admin, self.other_dept, "view_stockcount", "delete_stockcount", name="foreign-admin")

    def delete(self, user, count):
        self.client.force_authenticate(user)
        return self.client.delete(f"{BASE}{count.pk}/")

    def test_anonymous_cannot_delete(self):
        count = self.start()
        self.assertIn(self.delete(None, count).status_code, (401, 403))
        self.assertTrue(StockCount.objects.filter(pk=count.pk).exists())

    def test_booking_right_alone_does_not_delete(self):
        count = self.start()
        self.assertEqual(self.delete(self.manager, count).status_code, status.HTTP_403_FORBIDDEN)
        self.assertTrue(StockCount.objects.filter(pk=count.pk).exists())

    def test_delete_right_of_another_department_does_not_reach_the_count(self):
        count = self.start()
        self.assertIn(self.delete(self.foreign_admin, count).status_code, (403, 404))
        self.assertTrue(StockCount.objects.filter(pk=count.pk).exists())

    def test_admin_deletes_an_open_count_with_its_lines(self):
        count = self.start()
        self.record(count, self.cupboard, item_variant=self.size_s.pk, quantity=9)
        self.assertEqual(self.delete(self.admin, count).status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(StockCount.objects.filter(pk=count.pk).exists())
        self.assertFalse(StockCountLine.objects.filter(count_id=count.pk).exists())

    def test_department_admin_deletes_a_cancelled_count(self):
        count = self.start()
        self.client.force_authenticate(self.manager)
        self.client.post(f"{BASE}{count.pk}/cancel/")
        self.assertEqual(self.delete(self.department_admin, count).status_code, status.HTTP_204_NO_CONTENT)

    def test_detail_tells_whether_the_count_can_be_deleted(self):
        count = self.start()
        self.client.force_authenticate(self.admin)
        self.assertTrue(self.client.get(f"{BASE}{count.pk}/").data["can_delete"])
        self.client.force_authenticate(self.manager)
        self.assertFalse(self.client.get(f"{BASE}{count.pk}/").data["can_delete"])

    def test_booked_count_stays(self):
        count = self.start()
        self.record(count, self.cupboard, item_variant=self.size_s.pk, quantity=9)
        self.record(count, self.cupboard, item_variant=self.size_m.pk, quantity=3)
        self.record(count, self.shelf, item=self.cap.pk, quantity=15)
        self.client.force_authenticate(self.manager)
        self.assertEqual(self.client.post(f"{BASE}{count.pk}/book/").status_code, status.HTTP_200_OK)
        self.assertEqual(self.delete(self.admin, count).status_code, status.HTTP_400_BAD_REQUEST)
        self.assertTrue(StockCount.objects.filter(pk=count.pk).exists())
