"""Storage locations shared with other departments: visibility, editing and booking."""

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from rest_framework import status
from rest_framework.test import APITestCase

from departments.models import Department, UserDepartmentRole
from inventory.models import Category, Item, Stock, StorageLocation
from inventory.opening_stock import book_opening_stock

LOCATIONS = "/api/v1/inventory/locations/"
TRANSACTIONS = "/api/v1/inventory/transactions/"


def grant(user, department, *codenames):
    group = Group.objects.create(name=f"{user.username}-{department.code}")
    group.permissions.set(Permission.objects.filter(codename__in=codenames))
    assignment, _created = UserDepartmentRole.objects.get_or_create(user=user, department=department)
    assignment.groups.add(group)


class SharedLocationTest(APITestCase):
    def setUp(self):
        users = get_user_model()
        self.dept_a = Department.objects.create(name="Abteilung A", code="a")
        self.dept_b = Department.objects.create(name="Abteilung B", code="b")
        self.dept_c = Department.objects.create(name="Abteilung C", code="c")
        self.owner = users.objects.create_user(username="owner", password="pw12345")
        self.guest = users.objects.create_user(username="guest", password="pw12345")
        self.viewer = users.objects.create_user(username="viewer", password="pw12345")
        self.outsider = users.objects.create_user(username="outsider", password="pw12345")
        self.admin = users.objects.create_superuser(username="admin", password="pw12345")
        location_rights = ("view_storagelocation", "add_storagelocation", "change_storagelocation")
        booking_rights = ("view_item", "view_stock", "view_transaction", "add_transaction")
        grant(self.owner, self.dept_a, *location_rights, *booking_rights)
        grant(self.guest, self.dept_b, *location_rights, *booking_rights)
        grant(self.viewer, self.dept_a, "view_storagelocation")
        grant(self.outsider, self.dept_c, *location_rights, *booking_rights)

        category = Category.objects.create(name="Gerät")
        self.item_b = Item.objects.create(name="Schlauch B", category=category, department=self.dept_b)
        self.room = StorageLocation.objects.create(name="Gerätehaus", department=self.dept_a)
        self.shelf = StorageLocation.objects.create(name="Regal 1", department=self.dept_a, parent=self.room)
        self.central = StorageLocation.objects.create(name="Halle", department=None)
        self.home_b = StorageLocation.objects.create(name="Lager B", department=self.dept_b)
        book_opening_stock(self.home_b, 10, item=self.item_b)

    def share(self, user, location, *departments):
        self.client.force_authenticate(user)
        return self.client.patch(
            f"{LOCATIONS}{location.pk}/", {"shared_with": [d.pk for d in departments]}, format="json"
        )

    def names(self, user, **params):
        self.client.force_authenticate(user)
        response = self.client.get(LOCATIONS, {"limit": 500, **params})
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        return {row["name"] for row in response.data["results"]}

    def move(self, user, target):
        self.client.force_authenticate(user)
        return self.client.post(
            TRANSACTIONS,
            {
                "transaction_type": "MOVE",
                "item": self.item_b.pk,
                "source": self.home_b.pk,
                "target": target.pk,
                "quantity": 2,
            },
            format="json",
        )

    def test_anonymous_cannot_share(self):
        response = self.share(None, self.room, self.dept_b)
        self.assertIn(response.status_code, (401, 403))
        self.assertFalse(self.room.shared_with.exists())

    def test_user_without_change_right_cannot_share(self):
        response = self.share(self.viewer, self.room, self.dept_b)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertFalse(self.room.shared_with.exists())

    def test_foreign_department_cannot_share_or_edit(self):
        self.assertEqual(self.share(self.guest, self.room, self.dept_b).status_code, status.HTTP_404_NOT_FOUND)
        self.share(self.owner, self.room, self.dept_b)
        # Shared means usable, not editable: the guest still cannot change the location.
        self.client.force_authenticate(self.guest)
        response = self.client.patch(f"{LOCATIONS}{self.room.pk}/", {"name": "Meins"}, format="json")
        self.assertIn(response.status_code, (403, 404))
        self.room.refresh_from_db()
        self.assertEqual(self.room.name, "Gerätehaus")

    def test_owner_shares_a_location_with_its_sublocations(self):
        response = self.share(self.owner, self.room, self.dept_b)
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual(response.data["shared_with"], [self.dept_b.pk])
        self.assertEqual(response.data["shared_with_names"], ["Abteilung B"])
        self.assertEqual(list(self.shelf.shared_with.all()), [self.dept_b])

        self.assertIn("Gerätehaus", self.names(self.guest))
        self.assertIn("Regal 1", self.names(self.guest, department=self.dept_b.pk))
        self.assertNotIn("Gerätehaus", self.names(self.outsider))

    def test_new_sublocation_takes_over_the_sharing(self):
        self.share(self.owner, self.room, self.dept_b, self.dept_c)
        self.client.force_authenticate(self.owner)
        response = self.client.post(
            LOCATIONS, {"name": "Regal 2", "parent": self.room.pk, "department": self.dept_a.pk}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(set(response.data["shared_with"]), {self.dept_b.pk, self.dept_c.pk})

    def test_owner_department_is_dropped_and_central_locations_need_no_sharing(self):
        response = self.share(self.owner, self.room, self.dept_a, self.dept_b)
        self.assertEqual(response.data["shared_with"], [self.dept_b.pk])
        response = self.share(self.admin, self.central, self.dept_b)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("shared_with", response.data)

    def test_department_cannot_hand_a_location_to_a_foreign_department(self):
        self.client.force_authenticate(self.owner)
        response = self.client.patch(f"{LOCATIONS}{self.room.pk}/", {"department": self.dept_b.pk}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.room.refresh_from_db()
        self.assertEqual(self.room.department, self.dept_a)

    def test_admin_moves_a_location_with_its_sublocations(self):
        self.share(self.owner, self.room, self.dept_c)
        self.client.force_authenticate(self.admin)
        response = self.client.patch(
            f"{LOCATIONS}{self.room.pk}/", {"department": self.dept_b.pk, "shared_with": []}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.shelf.refresh_from_db()
        self.assertEqual(self.shelf.department, self.dept_b)
        self.assertFalse(self.shelf.shared_with.exists())

        response = self.client.patch(f"{LOCATIONS}{self.room.pk}/", {"department": None}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.shelf.refresh_from_db()
        self.assertIsNone(self.shelf.department)

    def test_material_may_be_stored_on_shared_and_central_locations_only(self):
        self.assertEqual(self.move(self.guest, self.room).status_code, status.HTTP_400_BAD_REQUEST)
        self.share(self.owner, self.room, self.dept_b)
        response = self.move(self.guest, self.room)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(Stock.objects.get(location=self.room, item=self.item_b).quantity, 2)
        response = self.move(self.guest, self.central)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)

    def test_sharing_does_not_open_the_location_to_foreign_material(self):
        self.share(self.owner, self.room, self.dept_c)
        self.assertEqual(self.move(self.guest, self.room).status_code, status.HTTP_400_BAD_REQUEST)

    def test_share_departments_list_all_active_departments_for_location_managers(self):
        Department.objects.create(name="Aufgelöst", code="x", is_active=False)
        self.client.force_authenticate(self.owner)
        response = self.client.get(f"{LOCATIONS}share-departments/")
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        names = [row["name"] for row in response.data["results"]]
        self.assertEqual(names, ["Abteilung A", "Abteilung B", "Abteilung C"])

    def test_share_departments_need_the_right_to_change_locations(self):
        self.client.force_authenticate(self.viewer)
        self.assertEqual(self.client.get(f"{LOCATIONS}share-departments/").status_code, status.HTTP_403_FORBIDDEN)
        self.client.force_authenticate(None)
        self.assertIn(self.client.get(f"{LOCATIONS}share-departments/").status_code, (401, 403))
