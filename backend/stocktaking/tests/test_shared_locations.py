"""Counting on central and shared storage locations: only the department's own material."""

from rest_framework import status

from inventory.models import Category, Item, Stock, StorageLocation
from inventory.opening_stock import book_opening_stock
from stocktaking.models import StockCount

from .test_stock_counts import BASE, StockCountTestBase


class SharedLocationCountTest(StockCountTestBase):
    def setUp(self):
        super().setUp()
        category = Category.objects.create(name="Gerät")
        self.foreign_hose = Item.objects.create(name="Schlauch B", category=category, department=self.other_dept)
        self.hall = StorageLocation.objects.create(name="Halle", department=None)
        self.garage = StorageLocation.objects.create(name="Garage B", department=self.other_dept)
        self.garage_shelf = StorageLocation.objects.create(
            name="Regal B", department=self.other_dept, parent=self.garage
        )
        self.foreign_only = StorageLocation.objects.create(name="Keller B", department=self.other_dept)
        for location in (self.garage, self.garage_shelf):
            location.shared_with.add(self.dept)
        book_opening_stock(self.hall, 4, item=self.cap)
        book_opening_stock(self.hall, 6, item=self.foreign_hose)
        book_opening_stock(self.garage_shelf, 2, item=self.cap)
        book_opening_stock(self.garage_shelf, 5, item=self.foreign_hose)

    def test_count_covers_own_central_and_shared_locations(self):
        count = self.start()
        scope = set(count.areas.values_list("location_id", flat=True))
        expected = {self.cupboard.pk, self.shelf.pk, self.hall.pk, self.garage.pk, self.garage_shelf.pk}
        self.assertEqual(scope, expected)

    def test_choosing_a_shared_location_includes_its_shared_sublocations(self):
        count = self.start(location_ids=[self.garage.pk])
        self.assertEqual(set(count.areas.values_list("location_id", flat=True)), {self.garage.pk, self.garage_shelf.pk})

    def test_location_that_is_not_shared_cannot_be_chosen(self):
        self.client.force_authenticate(self.manager)
        response = self.client.post(
            BASE, {"title": "X", "department": self.dept.pk, "location_ids": [self.foreign_only.pk]}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_positions_show_only_own_material(self):
        count = self.start()
        rows = self.positions(count, location=self.hall.pk)
        self.assertEqual([row["item"] for row in rows], [self.cap.pk])
        rows = self.positions(count, location=self.garage_shelf.pk)
        self.assertEqual([row["item"] for row in rows], [self.cap.pk])
        self.assertEqual(self.record(count, self.hall, item=self.foreign_hose.pk, quantity=1).status_code, 400)

    def test_booking_leaves_foreign_material_alone(self):
        count = self.start(location_ids=[self.hall.pk])
        self.record(count, self.hall, item=self.cap.pk, quantity=3)
        line = count.lines.get(location=self.hall, item=self.cap)
        self.client.force_authenticate(self.manager)
        response = self.client.post(
            f"{BASE}{count.pk}/lines/{line.pk}/resolve/", {"resolution": "adjust", "note": "Zählfehler"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        response = self.client.post(f"{BASE}{count.pk}/book/")
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual(Stock.objects.get(location=self.hall, item=self.cap).quantity, 3)
        self.assertEqual(Stock.objects.get(location=self.hall, item=self.foreign_hose).quantity, 6)

    def test_other_department_counts_its_own_material_on_the_same_location(self):
        self.start(location_ids=[self.hall.pk])
        self.client.force_authenticate(self.stranger)
        response = self.client.post(
            BASE, {"title": "B", "department": self.other_dept.pk, "location_ids": [self.hall.pk]}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        rows = self.positions(
            StockCount.objects.get(department=self.other_dept), user=self.stranger, location=self.hall.pk
        )
        self.assertEqual([row["item"] for row in rows], [self.foreign_hose.pk])
