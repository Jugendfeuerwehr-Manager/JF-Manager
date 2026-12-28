"""Optional modules can be switched off by system administration (CFG-MOD)."""

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase
from rest_framework.test import APIClient

from jf_manager_backend.test_runner import restore_modules, switch_modules_on
from settings_manager.modules import MODULES, is_enabled

FIRE_MODULES = ("equipment", "operations", "briefings", "readiness", "accidents", "awards", "contacts", "mpf")


class ShippedDefaultsTests(TestCase):
    """The test runner switches preview modules on; here the shipped defaults count."""

    def setUp(self):
        restore_modules({entry: False for entry in switch_modules_on()})
        self.addCleanup(switch_modules_on)
        self.client = APIClient()
        self.client.force_authenticate(get_user_model().objects.create_superuser("synthetic-shipped", password="x"))

    def test_fire_brigade_modules_are_off_until_someone_needs_them(self):
        modules = self.client.get("/api/v1/settings/client-defaults/").data["modules"]
        self.assertEqual({key: modules[key] for key in FIRE_MODULES}, dict.fromkeys(FIRE_MODULES, False))
        self.assertTrue(modules["annual_report"])
        for path in ("equipment/assets/", "equipment/workshops/", "operations/", "operations/briefings/", "contacts/"):
            response = self.client.get(f"/api/v1/{path}")
            self.assertEqual((response.status_code, response.json()["code"]), (404, "module_disabled"), path)

    def test_handing_in_evidence_is_off_everywhere(self):
        for path in ("qualifications/submissions/", "my/evidence/", "portal/evidence/", "accidents/"):
            response = self.client.get(f"/api/v1/{path}")
            self.assertEqual((response.status_code, response.json()["code"]), (404, "module_disabled"), path)
        self.assertEqual(self.client.get("/api/v1/qualifications/").status_code, 200)

    def test_every_preview_module_ships_switched_off(self):
        self.assertEqual({m.key for m in MODULES if m.preview}, set(FIRE_MODULES))
        self.assertFalse(any(m.default for m in MODULES if m.preview))

    def test_an_installation_that_uses_a_module_keeps_it(self):
        from dynamic_preferences.registries import global_preferences_registry

        global_preferences_registry.manager()["modules__equipment"] = True
        self.assertTrue(is_enabled("equipment"))
        self.assertFalse(is_enabled("operations"))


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

    def test_switches_are_reported_to_the_client(self):
        expected = {m.key: m.default or m.preview for m in MODULES}
        self.assertEqual(self.client.get("/api/v1/settings/modules/").data, expected)
        self.assertEqual(self.client.get("/api/v1/settings/client-defaults/").data["modules"], expected)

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

    def test_fire_brigade_modules_switch_independently(self):
        superuser = get_user_model().objects.create_superuser(username="synthetic-modules-fire", password="x")
        client = APIClient()
        client.force_authenticate(superuser)
        paths = {
            "operations": "/api/v1/operations/",
            "briefings": "/api/v1/operations/briefings/",
            "awards": "/api/v1/awards/rules/",
            "contacts": "/api/v1/contacts/",
        }
        for path in paths.values():
            self.assertNotEqual(client.get(path).status_code, 404, path)

        # Einsätze off: the briefings below the same URL prefix keep working (most specific prefix wins).
        self.switch(operations=False)
        self.assertEqual(client.get(paths["operations"]).json()["code"], "module_disabled")
        self.assertEqual(client.get(paths["briefings"]).status_code, 200)

        self.switch(operations=True, briefings=False, awards=False, contacts=False)
        self.assertEqual(client.get(paths["operations"]).status_code, 200)
        for key in ("briefings", "awards", "contacts"):
            self.assertEqual(client.get(paths[key]).status_code, 404, key)
        modules = client.get("/api/v1/settings/client-defaults/").data["modules"]
        self.assertEqual(
            {key: modules[key] for key in paths},
            {"operations": True, "briefings": False, "awards": False, "contacts": False},
        )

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
