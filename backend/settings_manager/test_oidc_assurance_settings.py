from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TestCase, TransactionTestCase, override_settings
from rest_framework.test import APIClient

from departments.models import Department, UserDepartmentRole
from settings_manager.models import OIDCAcrMapping, OIDCConfig, SecurityPolicy
from users import mfa
from users.services import oidc_trial

User = get_user_model()
URL = "/api/v1/settings/oidc/"
KEYCLOAK = {
    "mfa_mode": "provider_acr",
    "step_up_acr": "aal2",
    "acr_mappings": [{"acr_value": "aal1", "level": "aal1"}, {"acr_value": "aal2", "level": "aal2"}],
}


def permissions(*codenames):
    return Permission.objects.filter(content_type__app_label="settings_manager", codename__in=codenames)


def prove_factor(client, **connection):
    """As if the assistant had tested KEYCLOAK; see api_tests.test_oidc_trial for the real way."""
    values = {"issuer_url": "", "client_id": "", **connection, **KEYCLOAK}
    session = client.session
    now = int(mfa.time.time())
    session[oidc_trial.PROOF_KEY] = {
        "fingerprint": oidc_trial.fingerprint(values), "subject": "x", "count": 2, "at": now,
    }  # fmt: skip
    session.save()


@override_settings(OIDC_ALLOW_MFA_DELEGATION=True)
class OIDCAssuranceSettingsTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="oidc-editor")
        self.user.user_permissions.add(*permissions("view_oidc_settings", "change_oidc_settings"))
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def test_mode_and_levels_are_saved_together_and_logged(self):
        prove_factor(self.client)
        with self.assertLogs("security.settings", "WARNING") as logs:
            response = self.client.patch(URL, KEYCLOAK, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["acr_mappings"], KEYCLOAK["acr_mappings"])
        self.assertTrue(response.data["mfa_delegation_allowed"])
        self.assertIn("old=local new=provider_acr", " ".join(logs.output))
        self.assertEqual(self.client.get(URL).data["mfa_mode"], "provider_acr")

    def test_overview_contains_the_addresses_for_the_provider_as_well(self):
        overview = self.client.get("/api/v1/settings/").data["oidc"]
        self.assertTrue(overview["callback_url"].endswith("/api/v1/auth/oidc/callback/"))
        self.assertEqual(overview["callback_url"], self.client.get(URL).data["callback_url"])

    def test_requested_level_must_be_mapped_to_two_factors(self):
        for change in ({"step_up_acr": ""}, {"step_up_acr": "aal1"}, {"step_up_acr": "gold"}, {"acr_mappings": []}):
            response = self.client.patch(URL, {**KEYCLOAK, **change}, format="json")
            self.assertEqual(response.status_code, 400, change)
            self.assertIn("step_up_acr", response.data)
        self.assertFalse(OIDCAcrMapping.objects.exists())

    def test_duplicate_and_invalid_levels_are_rejected(self):
        twice = [{"acr_value": "aal2", "level": "aal2"}, {"acr_value": "aal2", "level": "aal1"}]
        for mappings in (twice, [{"acr_value": "x", "level": "aal3"}]):
            response = self.client.patch(URL, {"acr_mappings": mappings}, format="json")
            self.assertEqual(response.status_code, 400)
            self.assertIn("acr_mappings", response.data)

    @override_settings(OIDC_ALLOW_MFA_DELEGATION=False)
    def test_without_host_release_the_mode_is_rejected_with_the_command(self):
        response = self.client.patch(URL, KEYCLOAK, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("jfctl config set OIDC_ALLOW_MFA_DELEGATION true", str(response.data["mfa_mode"]))
        self.assertEqual(OIDCConfig.get_or_create_default().mfa_mode, "local")

    def test_withdrawn_release_falls_back_to_local_and_keeps_other_fields_editable(self):
        prove_factor(self.client, issuer_url="https://i.test", client_id="c")
        self.client.patch(
            URL, {**KEYCLOAK, "enabled": True, "issuer_url": "https://i.test", "client_id": "c"}, format="json"
        )
        config = OIDCConfig.get_or_create_default()
        self.assertEqual(config.effective_mfa_mode, "provider_acr")
        with override_settings(OIDC_ALLOW_MFA_DELEGATION=False):
            self.assertEqual(config.effective_mfa_mode, "local")
            self.assertEqual(self.client.patch(URL, {"provider_name": "Neu"}, format="json").status_code, 200)
            self.assertEqual(self.client.patch(URL, {"mfa_mode": "local"}, format="json").status_code, 200)

    def test_access_matrix(self):
        anonymous = APIClient()
        self.assertIn(anonymous.patch(URL, KEYCLOAK, format="json").status_code, (401, 403))

        reader = User.objects.create_user(username="reader")
        reader.user_permissions.add(*permissions("view_oidc_settings"))
        self.client.force_authenticate(reader)
        self.assertEqual(self.client.get(URL).status_code, 200)
        self.assertEqual(self.client.patch(URL, KEYCLOAK, format="json").status_code, 403)

        # A department role is no organisation-wide right, whatever department is sent along.
        scoped = User.objects.create_user(username="scoped")
        department = Department.objects.create(name="Fremde Wache", code="fremd")
        role = UserDepartmentRole.objects.create(user=scoped, department=department)
        group = Group.objects.create(name="Scoped OIDC")
        group.permissions.add(*permissions("view_oidc_settings", "change_oidc_settings"))
        role.groups.add(group)
        self.client.force_authenticate(scoped)
        self.assertEqual(self.client.get(f"{URL}?department={department.pk}").status_code, 403)
        self.assertEqual(
            self.client.patch(f"{URL}?department={department.pk}", KEYCLOAK, format="json").status_code, 403
        )
        self.assertEqual(OIDCConfig.get_or_create_default().mfa_mode, "local")

    def test_change_needs_a_recent_confirmation(self):
        client = APIClient()
        client.force_login(self.user)
        session = client.session
        session[mfa.MFA_VERIFIED_KEY] = int(mfa.time.time())
        session[mfa.REAUTH_KEY] = 0
        session.save()
        prove_factor(client)
        session = client.session
        response = client.patch(URL, KEYCLOAK, format="json")
        self.assertEqual((response.status_code, response.data["code"]), (403, "reauthentication_required"))
        session[mfa.REAUTH_KEY] = int(mfa.time.time())
        session.save()
        self.assertEqual(client.patch(URL, KEYCLOAK, format="json").status_code, 200)


class SecurityTimeSettingsTests(TestCase):
    def setUp(self):
        user = User.objects.create_user(username="policy-editor")
        user.user_permissions.add(*permissions("view_all_settings", "change_all_settings"))
        self.client = APIClient()
        self.client.force_authenticate(user)

    def test_bounds(self):
        url = "/api/v1/settings/security/"
        for name, low, high in (("mfa_reverify_seconds", 86400, 30 * 86400), ("step_up_max_age_seconds", 60, 900)):
            for value, expected in ((low - 1, 400), (low, 200), (high, 200), (high + 1, 400)):
                self.assertEqual(
                    self.client.patch(url, {name: value}, format="json").status_code, expected, (name, value)
                )

    def test_change_is_logged_with_old_and_new_value(self):
        with self.assertLogs("security.settings", "WARNING") as logs:
            self.client.patch("/api/v1/settings/security/", {"mfa_reverify_seconds": 864000}, format="json")
        self.assertEqual(len(logs.output), 1)
        self.assertIn("field=mfa_reverify_seconds old=2592000 new=864000", logs.output[0])
        self.assertEqual(SecurityPolicy.objects.get().mfa_reverify_seconds, 864000)


class TrustProviderMigrationTests(TransactionTestCase):
    """The former switch becomes the amr mode, and back."""

    before = [("settings_manager", "0013_privacy_settings_permissions")]
    after = [("settings_manager", "0016_remove_trust_provider_mfa")]

    def tearDown(self):
        MigrationExecutor(connection).migrate(self.after)

    def test_forwards_and_backwards(self):
        executor = MigrationExecutor(connection)
        executor.migrate(self.before)
        old = executor.loader.project_state(self.before).apps.get_model("settings_manager", "OIDCConfig")
        old.objects.all().delete()
        old.objects.create(pk=1, trust_provider_mfa=True)
        executor = MigrationExecutor(connection)
        executor.migrate(self.after)
        self.assertEqual(OIDCConfig.objects.get(pk=1).mfa_mode, "provider_amr")
        executor = MigrationExecutor(connection)
        executor.migrate(self.before)
        self.assertTrue(old.objects.get(pk=1).trust_provider_mfa)
