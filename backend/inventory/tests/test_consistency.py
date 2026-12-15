"""Returns go back where they came from, members shared between departments keep one
personal location, and stock lists are complete and follow the department context."""

from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase

from departments.models import Department
from inventory.models import Category, Item, ItemVariant, Stock, StorageLocation, Transaction
from inventory.opening_stock import book_opening_stock
from members.models import Member

from .test_shared_locations import grant

LOCATIONS = "/api/v1/inventory/locations/"
STOCKS = "/api/v1/inventory/stocks/"
TRANSACTIONS = "/api/v1/inventory/transactions/"
BOOKING_RIGHTS = (
    "view_item",
    "view_stock",
    "view_transaction",
    "add_transaction",
    "view_storagelocation",
    "add_storagelocation",
    "can_rent",
)


class InventoryConsistencyBase(APITestCase):
    def setUp(self):
        users = get_user_model()
        self.youth = Department.objects.create(name="Jugend", code="jfl")
        self.active = Department.objects.create(name="Einsatzabteilung", code="e")
        self.other = Department.objects.create(name="Kinder", code="k")
        self.youth_manager = users.objects.create_user(username="youth", password="pw12345")
        self.active_manager = users.objects.create_user(username="active", password="pw12345")
        self.outsider = users.objects.create_user(username="outsider", password="pw12345")
        self.admin = users.objects.create_superuser(username="admin", password="pw12345")
        grant(self.youth_manager, self.youth, *BOOKING_RIGHTS)
        grant(self.active_manager, self.active, *BOOKING_RIGHTS)
        grant(self.outsider, self.other, *BOOKING_RIGHTS)

        category = Category.objects.create(name="Kleidung")
        self.jacket = Item.objects.create(
            name="Jacke", category=category, department=self.youth, is_variant_parent=True
        )
        self.size_m = ItemVariant.objects.create(parent_item=self.jacket, variant_attributes={"größe": "M"})
        self.helmet = Item.objects.create(name="Helm", category=category, department=self.active)

        self.wardrobe = StorageLocation.objects.create(name="Kleiderkammer", department=self.youth)
        self.cellar = StorageLocation.objects.create(name="Keller", department=self.youth)
        # Old structure: a folder "Ausgeliehen" that only groups personal locations.
        self.issued_folder = StorageLocation.objects.create(name="Ausgeliehen", department=self.youth)
        self.active_store = StorageLocation.objects.create(name="Gerätehaus", department=self.active)

        self.member = Member.objects.create(name="Mia", lastname="Muster")
        self.member.departments.add(self.youth)
        self.member_location = StorageLocation.objects.create(
            name="Mia Muster", is_member=True, member=self.member, department=self.youth, parent=self.issued_folder
        )
        book_opening_stock(self.wardrobe, 5, item_variant=self.size_m)
        book_opening_stock(self.cellar, 1, item_variant=self.size_m)
        book_opening_stock(self.active_store, 3, item=self.helmet)

    def loan(self, user, *, source=None, **identity):
        self.client.force_authenticate(user)
        line = {"quantity": 1, **{key: value.pk for key, value in identity.items()}}
        if source is not None:
            line["source"] = source.pk
        return self.client.post(
            f"{TRANSACTIONS}batch-loan/", {"member": self.member.pk, "items": [line]}, format="json"
        )

    def give_back(self, user, target=None, **identity):
        self.client.force_authenticate(user)
        line = {"quantity": 1, **{key: value.pk for key, value in identity.items()}}
        if target is not None:
            line["target"] = target.pk
        return self.client.post(
            f"{TRANSACTIONS}batch-return/", {"member": self.member.pk, "items": [line]}, format="json"
        )

    def held(self, location, **identity):
        row = Stock.objects.filter(location=location, **identity).first()
        return row.quantity if row else 0


class ReturnTargetTest(InventoryConsistencyBase):
    def test_return_without_target_goes_back_to_where_it_was_issued(self):
        self.assertEqual(self.loan(self.youth_manager, source=self.cellar, item_variant=self.size_m).status_code, 201)
        response = self.give_back(self.youth_manager, item_variant=self.size_m)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(self.held(self.cellar, item_variant=self.size_m), 1)
        self.assertEqual(self.held(self.issued_folder, item_variant=self.size_m), 0)

    def test_explicit_target_still_wins(self):
        self.loan(self.youth_manager, source=self.cellar, item_variant=self.size_m)
        response = self.give_back(self.youth_manager, target=self.wardrobe, item_variant=self.size_m)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(self.held(self.wardrobe, item_variant=self.size_m), 6)

    def test_without_known_issue_it_goes_where_most_of_the_article_is_kept(self):
        # Material put straight onto the member (no issue booking) and a loan out of the folder.
        book_opening_stock(self.member_location, 1, item_variant=self.size_m)
        response = self.give_back(self.youth_manager, item_variant=self.size_m)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(self.held(self.wardrobe, item_variant=self.size_m), 6)
        self.assertEqual(self.held(self.issued_folder, item_variant=self.size_m), 0)

    def test_without_any_storage_place_the_target_must_be_chosen(self):
        cap = Item.objects.create(name="Mütze", category=self.jacket.category, department=self.youth)
        book_opening_stock(self.member_location, 1, item=cap)
        response = self.give_back(self.youth_manager, item=cap)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("Lagerort", str(response.data))
        self.assertEqual(self.held(self.member_location, item=cap), 1)

    def test_origin_outside_the_users_reach_is_refused(self):
        self.loan(self.youth_manager, source=self.cellar, item_variant=self.size_m)
        response = self.give_back(self.outsider, item_variant=self.size_m)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.held(self.member_location, item_variant=self.size_m), 1)


class SharedMemberLocationTest(InventoryConsistencyBase):
    def setUp(self):
        super().setUp()
        self.member.departments.add(self.active)

    def test_second_department_issues_onto_the_same_personal_location(self):
        response = self.loan(self.active_manager, item=self.helmet)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(self.held(self.member_location, item=self.helmet), 1)
        self.assertEqual(StorageLocation.objects.filter(member=self.member).count(), 1)

    def test_second_department_takes_its_material_back(self):
        self.loan(self.active_manager, item=self.helmet)
        response = self.give_back(self.active_manager, item=self.helmet)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(self.held(self.active_store, item=self.helmet), 3)

    def test_second_department_sees_the_personal_location_but_only_its_material(self):
        self.loan(self.youth_manager, source=self.wardrobe, item_variant=self.size_m)
        self.loan(self.active_manager, item=self.helmet)
        self.client.force_authenticate(self.active_manager)
        names = {row["name"] for row in self.client.get(LOCATIONS, {"limit": 500}).data["results"]}
        self.assertIn("Mia Muster", names)
        response = self.client.get(f"{LOCATIONS}member-equipment/{self.member.pk}/")
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual([row["item"] for row in response.data["equipment"]], [self.helmet.pk])

    def test_department_without_the_member_cannot_issue(self):
        response = self.loan(self.outsider, item=self.helmet)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.held(self.member_location, item=self.helmet), 0)

    def test_department_without_the_member_does_not_see_the_location(self):
        self.client.force_authenticate(self.outsider)
        names = {row["name"] for row in self.client.get(LOCATIONS, {"limit": 500}).data["results"]}
        self.assertNotIn("Mia Muster", names)
        response = self.client.get(f"{LOCATIONS}member-equipment/{self.member.pk}/")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_free_booking_onto_the_shared_personal_location(self):
        self.client.force_authenticate(self.active_manager)
        response = self.client.post(
            TRANSACTIONS,
            {
                "transaction_type": "LOAN",
                "item": self.helmet.pk,
                "source": self.active_store.pk,
                "target": self.member_location.pk,
                "quantity": 1,
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)


class StockListTest(InventoryConsistencyBase):
    def test_anonymous_gets_no_stock(self):
        self.assertIn(self.client.get(STOCKS).status_code, (401, 403))

    def test_pages_are_complete_and_stable(self):
        for index in range(120):
            location = StorageLocation.objects.create(name=f"Fach {index:03d}", department=self.youth)
            book_opening_stock(location, 1, item_variant=self.size_m)
        self.client.force_authenticate(self.admin)
        seen = []
        url, params = STOCKS, {"limit": 50}
        while url:
            response = self.client.get(url, params)
            self.assertEqual(response.status_code, status.HTTP_200_OK)
            seen += [row["id"] for row in response.data["results"]]
            url, params = response.data["next"], None
        self.assertEqual(len(seen), len(set(seen)))
        self.assertEqual(set(seen), set(Stock.objects.values_list("id", flat=True)))

    def test_department_context_shows_that_departments_material(self):
        self.client.force_authenticate(self.admin)
        rows = self.client.get(STOCKS, {"limit": 500, "department": self.active.pk}).data["results"]
        self.assertEqual({row["location"] for row in rows}, {self.active_store.pk})
        rows = self.client.get(STOCKS, {"limit": 500}).data["results"]
        self.assertEqual(len(rows), 3)

    def test_foreign_department_context_is_refused(self):
        self.client.force_authenticate(self.youth_manager)
        response = self.client.get(STOCKS, {"department": self.active.pk})
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_department_context_never_widens(self):
        self.client.force_authenticate(self.youth_manager)
        rows = self.client.get(STOCKS, {"limit": 500, "department": self.youth.pk}).data["results"]
        self.assertNotIn(self.active_store.pk, {row["location"] for row in rows})

    def test_history_follows_the_department_context(self):
        self.client.force_authenticate(self.admin)
        rows = self.client.get(TRANSACTIONS, {"limit": 500, "department": self.active.pk}).data["results"]
        self.assertTrue(rows)
        self.assertEqual({row["item"] for row in rows}, {self.helmet.pk})
        self.assertEqual(Transaction.objects.count(), 3)
