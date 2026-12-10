"""Optional modules can be switched off by system administration (CFG-MOD)."""

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase
from rest_framework.test import APIClient

from settings_manager.modules import MODULES, is_enabled


class ModuleSwitchTests(TestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_user(username="synthetic-modules-admin")
        self.admin.user_permissions.add(
            *Permission.objects.filter(
                content_type__app_label="settings_manager", codename__in=["view_all_settings", "change_all_settings"]
            )
        )
        self.client = APIClient()
        self.client.force_authenticate(self.admin)

    def switch(self, **values):
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.patch("/api/v1/settings/modules/", values, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        return response

    def test_all_modules_are_on_by_default_and_reported_to_the_client(self):
        self.assertEqual(self.client.get("/api/v1/settings/modules/").data, {m.key: m.default for m in MODULES})
        defaults = self.client.get("/api/v1/settings/client-defaults/").data
        self.assertEqual(defaults["modules"], {m.key: m.default for m in MODULES})

    def test_switching_off_hides_the_api_and_switching_on_restores_it(self):
        superuser = get_user_model().objects.create_superuser(username="synthetic-modules-root", password="x")
        user_client = APIClient()
        user_client.force_authenticate(superuser)
        self.assertEqual(user_client.get("/api/v1/equipment/groups/").status_code, 200)

        self.switch(equipment=False)
        self.assertFalse(is_enabled("equipment"))
        response = user_client.get("/api/v1/equipment/groups/")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()["code"], "module_disabled")
        self.assertEqual(user_client.get("/api/v1/equipment/overview/").status_code, 404)
        self.assertFalse(user_client.get("/api/v1/settings/client-defaults/").data["modules"]["equipment"])
        # Other modules stay untouched.
        self.assertTrue(user_client.get("/api/v1/settings/client-defaults/").data["modules"]["mpf"])
        self.assertNotEqual(user_client.get("/api/v1/members/").status_code, 404)

        self.switch(equipment=True)
        self.assertEqual(user_client.get("/api/v1/equipment/groups/").status_code, 200)

    def test_only_system_administration_may_switch_modules(self):
        user = get_user_model().objects.create_user(username="synthetic-modules-general")
        user.user_permissions.add(
            *Permission.objects.filter(
                content_type__app_label="settings_manager",
                codename__in=["view_general_settings", "change_general_settings"],
            )
        )
        client = APIClient()
        client.force_authenticate(user)
        self.assertEqual(
            client.patch("/api/v1/settings/modules/", {"equipment": False}, format="json").status_code, 403
        )
        self.assertNotIn("modules", client.get("/api/v1/settings/catalog/").data["categories"])
        self.assertTrue(is_enabled("equipment"))

    def test_catalog_describes_each_switch(self):
        fields = self.client.get("/api/v1/settings/catalog/").data["categories"]["modules"]["fields"]
        self.assertEqual(set(fields), {m.key for m in MODULES})
        self.assertEqual(fields["equipment"]["type"], "boolean")
        self.assertEqual(fields["equipment"]["label"], "Geräte & PSA")
        self.assertIn("Prüffristen", fields["equipment"]["validation"])

    def test_unknown_field_is_rejected(self):
        response = self.client.patch("/api/v1/settings/modules/", {"football": False}, format="json")
        self.assertEqual(response.status_code, 400)
