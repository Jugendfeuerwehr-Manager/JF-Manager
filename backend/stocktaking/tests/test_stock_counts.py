from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from rest_framework import status
from rest_framework.test import APITestCase

from departments.models import Department, UserDepartmentRole
from inventory.models import Category, Item, ItemVariant, Stock, StorageLocation, Transaction
from inventory.opening_stock import book_opening_stock
from members.models import Member
from stocktaking.models import StockCount, StockCountBooking, StockCountLine

BASE = "/api/v1/inventory/stock-counts/"


def role(user, department, *codenames, name):
    group = Group.objects.create(name=name)
    group.permissions.set(Permission.objects.filter(codename__in=codenames))
    assignment, _created = UserDepartmentRole.objects.get_or_create(user=user, department=department)
    assignment.groups.add(group)


class StockCountTestBase(APITestCase):
    def setUp(self):
        users = get_user_model()
        self.dept = Department.objects.create(name="Abteilung A", code="a")
        self.other_dept = Department.objects.create(name="Abteilung B", code="b")
        self.manager = users.objects.create_user(username="manager", password="pw12345")
        self.counter = users.objects.create_user(username="counter", password="pw12345")
        self.stranger = users.objects.create_user(username="stranger", password="pw12345")
        role(
            self.manager,
            self.dept,
            "view_stockcount",
            "count_stockcount",
            "book_stockcount",
            "add_transaction",
            "can_rent",
            name="manager",
        )
        role(self.counter, self.dept, "view_stockcount", "count_stockcount", name="counter")
        role(self.stranger, self.other_dept, "view_stockcount", "count_stockcount", "book_stockcount", name="other")

        category = Category.objects.create(name="Oberbekleidung")
        self.shirt = Item.objects.create(
            name="T-Shirt", category=category, department=self.dept, is_variant_parent=True
        )
        self.size_s = ItemVariant.objects.create(parent_item=self.shirt, variant_attributes={"größe": "S"})
        self.size_m = ItemVariant.objects.create(parent_item=self.shirt, variant_attributes={"größe": "M"})
        self.cap = Item.objects.create(name="Mütze", category=category, department=self.dept)
        self.cupboard = StorageLocation.objects.create(name="Schrank", department=self.dept)
        self.shelf = StorageLocation.objects.create(name="Regal", department=self.dept)
        self.member = Member.objects.create(name="Mia", lastname="Muster")
        self.member.departments.add(self.dept)
        self.member_location = StorageLocation.objects.create(
            name="Mia Muster", is_member=True, member=self.member, department=self.dept
        )
        book_opening_stock(self.cupboard, 9, item_variant=self.size_s)
        book_opening_stock(self.cupboard, 3, item_variant=self.size_m)
        book_opening_stock(self.shelf, 15, item=self.cap)
        book_opening_stock(self.member_location, 1, item=self.cap)

    def start(self, **extra):
        self.client.force_authenticate(self.manager)
        response = self.client.post(BASE, {"title": "Dezember", "department": self.dept.pk, **extra}, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        return StockCount.objects.get(pk=response.data["id"])

    def record(self, count, location, user=None, **data):
        self.client.force_authenticate(user or self.counter)
        return self.client.post(f"{BASE}{count.pk}/record/", {"location": location.pk, **data}, format="json")

    def area(self, count, location):
        return count.areas.get(location=location)

    def positions(self, count, user=None, **params):
        self.client.force_authenticate(user or self.counter)
        response = self.client.get(f"{BASE}{count.pk}/positions/", {"limit": 500, **params})
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        return response.data["results"]


class StockCountAccessTest(StockCountTestBase):
    def test_anonymous_is_rejected(self):
        count = self.start()
        self.client.force_authenticate(None)
        self.assertIn(self.client.get(BASE).status_code, (401, 403))
        self.assertIn(
            self.client.post(
                f"{BASE}{count.pk}/record/",
                {"location": self.cupboard.pk, "item": self.cap.pk, "delta": 1},
                format="json",
            ).status_code,
            (401, 403),
        )

    def test_counter_cannot_start_a_count(self):
        self.client.force_authenticate(self.counter)
        response = self.client.post(BASE, {"title": "X", "department": self.dept.pk}, format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_department_parameter_does_not_grant_a_foreign_count(self):
        self.client.force_authenticate(self.stranger)
        response = self.client.post(BASE, {"title": "X", "department": self.dept.pk}, format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_foreign_department_does_not_see_the_count(self):
        count = self.start()
        self.client.force_authenticate(self.stranger)
        self.assertEqual(self.client.get(BASE).data["count"], 0)
        self.assertEqual(self.client.get(f"{BASE}{count.pk}/").status_code, status.HTTP_404_NOT_FOUND)
        response = self.record(count, self.cupboard, user=self.stranger, item=self.cap.pk, delta=1)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_user_without_right_sees_nothing(self):
        count = self.start()
        nobody = get_user_model().objects.create_user(username="nobody", password="pw12345")
        UserDepartmentRole.objects.create(user=nobody, department=self.dept)
        self.client.force_authenticate(nobody)
        self.assertEqual(self.client.get(BASE).data["count"], 0)
        self.assertEqual(self.client.get(f"{BASE}{count.pk}/").status_code, status.HTTP_404_NOT_FOUND)

    def test_staff_flag_alone_grants_nothing(self):
        count = self.start()
        staff = get_user_model().objects.create_user(username="staff", password="pw12345", is_staff=True)
        self.client.force_authenticate(staff)
        self.assertEqual(self.client.get(f"{BASE}{count.pk}/").status_code, status.HTTP_404_NOT_FOUND)

    def test_counter_may_count_but_not_review_or_book(self):
        count = self.start()
        response = self.record(count, self.cupboard, item_variant=self.size_s.pk, delta=1)
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.client.force_authenticate(self.counter)
        self.assertEqual(
            self.client.get(f"{BASE}{count.pk}/positions/", {"reveal": "1"}).status_code, status.HTTP_403_FORBIDDEN
        )
        line = count.lines.get()
        response = self.client.post(
            f"{BASE}{count.pk}/lines/{line.pk}/resolve/", {"resolution": "adjust"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.post(f"{BASE}{count.pk}/book/").status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.post(f"{BASE}{count.pk}/cancel/").status_code, status.HTTP_403_FORBIDDEN)

    def test_free_bookings_cannot_post_corrections(self):
        role(self.counter, self.dept, "add_transaction", name="booker")
        self.client.force_authenticate(get_user_model().objects.get(pk=self.counter.pk))
        response = self.client.post(
            "/api/v1/inventory/transactions/",
            {"transaction_type": "ADJUST", "item": self.cap.pk, "target": self.shelf.pk, "quantity": 5},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("transaction_type", response.data)


class StockCountCountingTest(StockCountTestBase):
    def test_scope_excludes_personal_member_locations(self):
        count = self.start()
        self.assertEqual(set(count.areas.values_list("location_id", flat=True)), {self.cupboard.pk, self.shelf.pk})
        self.client.force_authenticate(self.manager)
        response = self.client.post(
            BASE, {"title": "X", "department": self.dept.pk, "location_ids": [self.member_location.pk]}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_only_one_open_count_per_department(self):
        self.start()
        response = self.client.post(BASE, {"title": "Zweite", "department": self.dept.pk}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_steps_add_up_and_replays_apply_once(self):
        count = self.start()
        for key in ("a", "b", "b"):
            self.record(count, self.cupboard, item_variant=self.size_s.pk, delta=1, key=key)
        self.record(count, self.cupboard, item_variant=self.size_s.pk, delta=-1, key="c")
        self.assertEqual(count.lines.get().counted_quantity, 1)
        self.record(count, self.cupboard, item_variant=self.size_s.pk, quantity=7)
        self.assertEqual(count.lines.get().counted_quantity, 7)

    def test_article_with_sizes_is_counted_per_size(self):
        count = self.start()
        response = self.record(count, self.cupboard, item=self.shirt.pk, delta=1)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_foreign_location_and_article_are_rejected(self):
        count = self.start()
        foreign = Item.objects.create(name="Fremd", department=self.other_dept)
        self.assertEqual(self.record(count, self.cupboard, item=foreign.pk, delta=1).status_code, 400)
        self.assertEqual(self.record(count, self.member_location, item=self.cap.pk, delta=1).status_code, 400)

    def test_blind_count_reveals_expected_only_after_completing_the_area(self):
        count = self.start()
        self.record(count, self.cupboard, item_variant=self.size_s.pk, quantity=7)
        rows = self.positions(count, location=self.cupboard.pk)
        self.assertTrue(all(row["expected"] is None for row in rows))

        self.client.force_authenticate(self.counter)
        area = self.area(count, self.cupboard)
        response = self.client.post(f"{BASE}{count.pk}/areas/{area.pk}/complete/")
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        rows = {row["variant_label"]: row for row in self.positions(count, location=self.cupboard.pk)}
        self.assertEqual((rows["S"]["counted"], rows["S"]["expected"], rows["S"]["difference"]), (7, 9, -2))
        # Not counted in a completed area means: not there.
        self.assertEqual((rows["M"]["counted"], rows["M"]["difference"]), (0, -3))

    def test_completing_an_article_covers_every_location(self):
        count = self.start()
        book_opening_stock(self.cupboard, 2, item=self.cap)
        self.record(count, self.shelf, item=self.cap.pk, quantity=15)
        self.client.force_authenticate(self.counter)
        response = self.client.post(f"{BASE}{count.pk}/articles/{self.cap.pk}/complete/")
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        rows = {row["location_name"]: row for row in self.positions(count, item=self.cap.pk)}
        self.assertEqual(rows["Schrank"]["difference"], -2)
        self.assertEqual(rows["Regal"]["difference"], 0)
        self.assertNotIn("Mia Muster", rows)

    def test_overview_and_articles(self):
        count = self.start()
        self.record(count, self.cupboard, item_variant=self.size_s.pk, quantity=9)
        self.client.force_authenticate(self.counter)
        body = self.client.get(f"{BASE}{count.pk}/").data
        self.assertTrue(body["can_count"])
        self.assertFalse(body["can_book"])
        self.assertEqual(body["summary"]["positions"], 3)
        self.assertEqual(body["summary"]["counted"], 1)
        self.assertNotIn("blockers", body["summary"])
        articles = {row["name"]: row for row in self.client.get(f"{BASE}{count.pk}/articles/").data["results"]}
        self.assertEqual((articles["T-Shirt"]["sizes"], articles["T-Shirt"]["sizes_counted"]), (2, 1))

    def test_recount_request_is_cleared_by_counting_again(self):
        count = self.start()
        self.record(count, self.cupboard, item_variant=self.size_s.pk, quantity=7)
        line = count.lines.get()
        self.client.post(
            f"{BASE}{count.pk}/lines/{line.pk}/review-status/", {"review_status": "recount"}, format="json"
        )
        line.refresh_from_db()
        self.assertEqual(line.review_status, StockCountLine.ReviewStatus.RECOUNT)
        self.record(count, self.cupboard, item_variant=self.size_s.pk, quantity=8)
        line.refresh_from_db()
        self.assertEqual(line.review_status, StockCountLine.ReviewStatus.OPEN)

    def test_lookup_resolves_location_labels_and_article_codes(self):
        count = self.start()
        self.cap.identifier2 = "4006381"
        self.cap.save()
        self.client.force_authenticate(self.counter)
        response = self.client.get(f"{BASE}{count.pk}/lookup/", {"code": f"jf-lagerort:{self.shelf.pk}"})
        self.assertEqual(response.data["location"]["location"], self.shelf.pk)
        response = self.client.get(f"{BASE}{count.pk}/lookup/", {"code": "4006381"})
        self.assertEqual(response.data["results"][0]["item"], self.cap.pk)


class StockCountBookingTest(StockCountTestBase):
    def count_everything(self, count, *, s=9, m=3, cap=15):
        self.record(count, self.cupboard, item_variant=self.size_s.pk, quantity=s)
        self.record(count, self.cupboard, item_variant=self.size_m.pk, quantity=m)
        self.record(count, self.shelf, item=self.cap.pk, quantity=cap)

    def resolve(self, count, location, data, **identity):
        line = count.lines.get(location=location, **identity)
        self.client.force_authenticate(self.manager)
        response = self.client.post(f"{BASE}{count.pk}/lines/{line.pk}/resolve/", data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)

    def book(self, count):
        self.client.force_authenticate(self.manager)
        return self.client.post(f"{BASE}{count.pk}/book/")

    def stock(self, location, **identity):
        row = Stock.objects.filter(location=location, **identity).first()
        return row.quantity if row else 0

    def test_booking_needs_every_position_counted_and_explained(self):
        count = self.start()
        self.record(count, self.cupboard, item_variant=self.size_s.pk, quantity=7)
        response = self.book(count)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.count_everything(count, s=7)
        response = self.book(count)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("Grund", str(response.data))

    def test_booking_sets_stock_to_the_counted_quantities(self):
        count = self.start()
        self.count_everything(count, s=7, m=5, cap=14)
        self.resolve(count, self.cupboard, {"resolution": "adjust", "note": "Zählfehler"}, item_variant=self.size_s)
        self.resolve(count, self.cupboard, {"resolution": "adjust"}, item_variant=self.size_m)
        self.resolve(count, self.shelf, {"resolution": "discard", "discard_reason": "LOST"}, item=self.cap)

        response = self.book(count)
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual(self.stock(self.cupboard, item_variant=self.size_s), 7)
        self.assertEqual(self.stock(self.cupboard, item_variant=self.size_m), 5)
        self.assertEqual(self.stock(self.shelf, item=self.cap), 14)
        self.assertEqual(self.stock(self.member_location, item=self.cap), 1)
        kinds = sorted(
            StockCountBooking.objects.filter(count=count).values_list("transaction__transaction_type", flat=True)
        )
        self.assertEqual(kinds, ["ADJUST", "ADJUST", "DISCARD"])
        count.refresh_from_db()
        self.assertEqual(count.status, StockCount.Status.BOOKED)
        self.assertEqual(self.book(count).status_code, status.HTTP_400_BAD_REQUEST)

    def test_missing_issue_is_booked_as_loan_to_the_member(self):
        count = self.start()
        self.count_everything(count, s=7)
        self.resolve(count, self.cupboard, {"resolution": "loan", "member": self.member.pk}, item_variant=self.size_s)
        self.assertEqual(self.book(count).status_code, status.HTTP_200_OK)
        self.assertEqual(self.stock(self.cupboard, item_variant=self.size_s), 7)
        self.assertEqual(self.stock(self.member_location, item_variant=self.size_s), 2)
        self.assertFalse(Transaction.objects.filter(transaction_type="ADJUST").exists())

    def test_misplaced_stock_is_booked_as_move_and_suggested(self):
        count = self.start()
        book_opening_stock(self.shelf, 2, item_variant=self.size_s)
        self.count_everything(count, s=11)
        self.record(count, self.shelf, item_variant=self.size_s.pk, quantity=0)
        rows = self.positions(count, user=self.manager, reveal="1", state="deviation")
        shelf_row = next(row for row in rows if row["location"] == self.shelf.pk)
        self.assertEqual(shelf_row["suggestions"][0]["location"], self.cupboard.pk)

        self.resolve(count, self.shelf, {"resolution": "move", "location": self.cupboard.pk}, item_variant=self.size_s)
        self.resolve(count, self.cupboard, {"resolution": "move", "location": self.shelf.pk}, item_variant=self.size_s)
        self.assertEqual(self.book(count).status_code, status.HTTP_200_OK)
        self.assertEqual(self.stock(self.cupboard, item_variant=self.size_s), 11)
        self.assertEqual(self.stock(self.shelf, item_variant=self.size_s), 0)
        self.assertFalse(Transaction.objects.filter(transaction_type="ADJUST").exists())

    def test_movements_during_the_count_are_taken_out(self):
        count = self.start()
        self.count_everything(count, s=8)
        # Issued after counting: the count still compares against 9, the stock is now 6.
        Transaction.objects.create(
            transaction_type="LOAN",
            item_variant=self.size_s,
            source=self.cupboard,
            target=self.member_location,
            quantity=3,
        )
        rows = self.positions(count, user=self.manager, reveal="1", state="deviation")
        self.assertEqual([(row["expected"], row["difference"]) for row in rows], [(9, -1)])
        self.resolve(count, self.cupboard, {"resolution": "adjust"}, item_variant=self.size_s)
        self.assertEqual(self.book(count).status_code, status.HTTP_200_OK)
        self.assertEqual(self.stock(self.cupboard, item_variant=self.size_s), 5)

    def test_correction_can_be_reversed(self):
        count = self.start()
        self.count_everything(count, cap=17)
        self.resolve(count, self.shelf, {"resolution": "adjust"}, item=self.cap)
        self.assertEqual(self.book(count).status_code, status.HTTP_200_OK)
        correction = Transaction.objects.get(transaction_type="ADJUST")
        role(self.manager, self.dept, "change_transaction", "view_transaction", name="reverse")
        self.client.force_authenticate(get_user_model().objects.get(pk=self.manager.pk))
        response = self.client.post(
            f"/api/v1/inventory/transactions/{correction.pk}/reverse/", {"reason": "falsch"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(self.stock(self.shelf, item=self.cap), 15)

    def test_loan_resolution_needs_the_issue_right(self):
        count = self.start()
        self.count_everything(count, s=7)
        booker = get_user_model().objects.create_user(username="booker", password="pw12345")
        role(booker, self.dept, "view_stockcount", "book_stockcount", "add_transaction", name="booker")
        line = count.lines.get(item_variant=self.size_s)
        self.client.force_authenticate(booker)
        response = self.client.post(
            f"{BASE}{count.pk}/lines/{line.pk}/resolve/",
            {"resolution": "loan", "member": self.member.pk},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_cancelled_count_accepts_no_more_counting(self):
        count = self.start()
        self.client.force_authenticate(self.manager)
        self.assertEqual(self.client.post(f"{BASE}{count.pk}/cancel/").status_code, status.HTTP_200_OK)
        response = self.record(count, self.cupboard, item_variant=self.size_s.pk, delta=1)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
