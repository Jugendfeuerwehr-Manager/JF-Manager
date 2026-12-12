"""Issue #56: departments hand out central articles (``department=NULL``) to their own members."""

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from rest_framework.test import APITestCase

from departments.models import Department, UserDepartmentRole
from inventory.models import Category, Item, Stock, StorageLocation, Transaction
from inventory.opening_stock import book_opening_stock
from members.models import Member

TRANSACTIONS = "/api/v1/inventory/transactions/"
BATCH_LOAN = f"{TRANSACTIONS}batch-loan/"
BATCH_RETURN = f"{TRANSACTIONS}batch-return/"
BOOKING_RIGHTS = ["view_item", "view_stock", "view_transaction", "view_storagelocation", "add_transaction"]


class CentralItemHandOutTests(APITestCase):
    def setUp(self):
        self.dept_a = Department.objects.create(name="Abteilung A", code="i56-a")
        self.dept_b = Department.objects.create(name="Abteilung B", code="i56-b")
        self.clerk = self.department_user("clerk-a", self.dept_a, BOOKING_RIGHTS)
        self.viewer = self.department_user("viewer-a", self.dept_a, ["view_item", "view_stock", "view_transaction"])

        category = Category.objects.create(name="Bekleidung")
        self.central_item = Item.objects.create(name="Poloshirt", category=category, department=None)
        self.central_store = StorageLocation.objects.create(name="Zentrallager", department=None)
        self.store_a = StorageLocation.objects.create(name="Lager A", department=self.dept_a)
        book_opening_stock(self.central_store, 5, item=self.central_item)

        self.member_a = self.member("Alex", self.dept_a)
        self.member_b = self.member("Bea", self.dept_b)

    def department_user(self, username, department, codenames):
        user = get_user_model().objects.create_user(username=username, password="pw12345")
        group = Group.objects.create(name=f"{username}-role")
        group.permissions.set(Permission.objects.filter(codename__in=codenames))
        role = UserDepartmentRole.objects.create(user=user, department=department)
        role.groups.add(group)
        return user

    def member(self, name, department):
        member = Member.objects.create(name=name, lastname="Synthetisch")
        member.departments.add(department)
        return member

    def issue(self, user, member, **line):
        self.client.force_authenticate(user)
        return self.client.post(
            BATCH_LOAN,
            {
                "member": member.pk,
                "items": [{"item": self.central_item.pk, "quantity": 2, **line}],
                "note": "",
                "order_missing": False,
            },
            format="json",
        )

    def held_by(self, member):
        stock = Stock.objects.filter(location__member=member, item=self.central_item).first()
        return stock.quantity if stock else 0

    def test_department_issues_central_item_to_own_member(self):
        response = self.issue(self.clerk, self.member_a)

        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(self.held_by(self.member_a), 2)
        self.assertEqual(Stock.objects.get(location=self.central_store, item=self.central_item).quantity, 3)

    def test_department_takes_central_item_back(self):
        self.issue(self.clerk, self.member_a)

        response = self.client.post(
            BATCH_RETURN,
            {"member": self.member_a.pk, "items": [{"item": self.central_item.pk, "quantity": 2}], "note": ""},
            format="json",
        )

        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(self.held_by(self.member_a), 0)
        self.assertEqual(Stock.objects.get(location=self.central_store, item=self.central_item).quantity, 5)

    def test_anonymous_cannot_issue(self):
        self.client.force_authenticate(None)
        response = self.client.post(BATCH_LOAN, {}, format="json")

        self.assertIn(response.status_code, (401, 403))

    def test_missing_booking_right_is_rejected(self):
        response = self.issue(self.viewer, self.member_a)

        self.assertEqual(response.status_code, 403, response.data)
        self.assertEqual(self.held_by(self.member_a), 0)

    def test_member_of_foreign_department_is_rejected(self):
        response = self.issue(self.clerk, self.member_b)

        self.assertEqual(response.status_code, 403, response.data)
        self.assertEqual(self.held_by(self.member_b), 0)

    def test_central_stock_on_department_location_is_not_used(self):
        # Only an organisation-wide booking can put central articles on a department location.
        Transaction.objects.create(
            transaction_type="MOVE", item=self.central_item, source=self.central_store, target=self.store_a, quantity=5
        )

        explicit = self.issue(self.clerk, self.member_a, source=self.store_a.pk)
        automatic = self.issue(self.clerk, self.member_a)

        self.assertEqual(explicit.status_code, 400, explicit.data)
        self.assertEqual(automatic.status_code, 400, automatic.data)
        self.assertEqual(self.held_by(self.member_a), 0)

    def test_department_cannot_otherwise_book_central_stock(self):
        self.client.force_authenticate(self.clerk)
        bookings = [
            {"transaction_type": "OUT", "source": self.central_store.pk},
            {"transaction_type": "IN", "target": self.central_store.pk},
            {"transaction_type": "MOVE", "source": self.central_store.pk, "target": self.store_a.pk},
            {"transaction_type": "DISCARD", "source": self.central_store.pk, "discard_reason": "DAMAGED"},
        ]
        for booking in bookings:
            with self.subTest(booking["transaction_type"]):
                response = self.client.post(
                    TRANSACTIONS, {"item": self.central_item.pk, "quantity": 1, **booking}, format="json"
                )
                self.assertEqual(response.status_code, 400, response.data)
                self.assertIn("item", response.data)
        self.assertEqual(Stock.objects.get(location=self.central_store, item=self.central_item).quantity, 5)

    def test_single_loan_to_foreign_member_location_is_rejected(self):
        foreign_location = StorageLocation.objects.create(
            name="Bea Synthetisch", is_member=True, member=self.member_b, department=self.dept_b
        )
        self.client.force_authenticate(self.clerk)

        response = self.client.post(
            TRANSACTIONS,
            {
                "transaction_type": "LOAN",
                "item": self.central_item.pk,
                "source": self.central_store.pk,
                "target": foreign_location.pk,
                "quantity": 1,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400, response.data)
        self.assertEqual(self.held_by(self.member_b), 0)
