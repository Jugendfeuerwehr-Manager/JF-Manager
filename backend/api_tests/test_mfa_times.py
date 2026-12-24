"""Adjustable times for the second factor and confirmations (#77)."""

from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.cache import cache
from django.test import TestCase, override_settings

from settings_manager.models import SecurityPolicy
from users import mfa
from users.models import MFADevice

User = get_user_model()
PASSWORD = "Synthetic-Passw0rd!"
SECRET = "JBSWY3DPEHPK3PXPJBSWY3DPEHPK3PXP"
DATA_URL = "/api/v1/auth/devices/"
DAY = 86400


class MFATimeTests(TestCase):
    def setUp(self):
        cache.clear()
        self.now = float(int(mfa.time.time()))
        # The modules share one time module; patching it once is enough.
        patcher = patch("users.mfa.time.time", side_effect=lambda: self.now)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.leader = User.objects.create_user(username="leader", password=PASSWORD)
        self.leader.user_permissions.add(
            Permission.objects.get(content_type__app_label="members", codename="view_member")
        )
        MFADevice.objects.create(user=self.leader, secret=SECRET, confirmed_at="2026-01-01T00:00:00Z")

    def post(self, path, **data):
        return self.client.post(f"/api/v1/auth/{path}", data, content_type="application/json")

    def totp(self):
        return mfa.totp_at(SECRET, mfa.current_step())

    def login(self, name="leader"):
        self.assertTrue(self.post("session/login/", username=name, password=PASSWORD).json()["mfa_required"])
        self.assertTrue(self.post("session/mfa/", code=self.totp()).json()["authenticated"])

    def advance(self, seconds):
        self.now += seconds
        # Stay active: idle expiry is not under test here.
        session = self.client.session
        session["_session_last_activity"] = int(self.now)
        session.save()

    def test_second_factor_is_asked_again_exactly_after_the_limit(self):
        SecurityPolicy.objects.create(mfa_reverify_seconds=10 * DAY)
        self.login()
        self.advance(10 * DAY)
        self.assertEqual(self.client.get(DATA_URL).status_code, 200)
        self.advance(1)
        response = self.client.get(DATA_URL)
        self.assertEqual((response.status_code, response.json()["code"]), (403, "mfa_reverification_required"))
        # Nobody is signed out; status, own profile and confirmation stay reachable.
        self.assertTrue(self.client.get("/api/v1/auth/session/").json()["authenticated"])
        for path in ("/api/v1/auth/mfa/", "/api/v1/users/me/"):
            self.assertEqual(self.client.get(path).status_code, 200, path)
        self.assertEqual(self.client.patch("/api/v1/users/me/", {}, content_type="application/json").status_code, 403)
        self.assertEqual(self.post("mfa/disable/").status_code, 403)
        self.assertEqual(self.post("reauthenticate/", password=PASSWORD, code=self.totp()).status_code, 200)
        self.assertEqual(self.client.get(DATA_URL).status_code, 200)

    def test_password_alone_does_not_extend_the_second_factor(self):
        self.login()
        self.advance(30 * DAY + 1)
        self.assertEqual(self.post("reauthenticate/", password=PASSWORD).status_code, 400)
        self.assertEqual(self.client.get(DATA_URL).status_code, 403)

    def test_shorter_time_applies_to_running_sessions(self):
        self.login()
        self.advance(5 * DAY)
        self.assertEqual(self.client.get(DATA_URL).status_code, 200)
        SecurityPolicy.objects.create(mfa_reverify_seconds=2 * DAY)
        self.assertEqual(self.client.get(DATA_URL).status_code, 403)

    def test_step_up_in_between_restarts_the_time(self):
        SecurityPolicy.objects.create(mfa_reverify_seconds=2 * DAY)
        self.login()
        self.advance(DAY + 100)
        self.assertEqual(self.post("reauthenticate/", password=PASSWORD, code=self.totp()).status_code, 200)
        self.advance(DAY + 100)
        self.assertEqual(self.client.get(DATA_URL).status_code, 200)

    def test_account_without_second_factor_is_never_asked(self):
        User.objects.create_user(username="plain", password=PASSWORD)
        self.assertTrue(self.post("session/login/", username="plain", password=PASSWORD).json()["authenticated"])
        self.advance(31 * DAY)
        self.assertEqual(self.client.get(DATA_URL).status_code, 200)

    def test_privileged_account_needs_the_factor_at_every_login(self):
        SecurityPolicy.objects.create(mfa_reverify_seconds=30 * DAY)
        self.leader.is_superuser = True
        self.leader.save()
        self.login()
        self.post("session/logout/")
        self.advance(60)
        self.assertTrue(self.post("session/login/", username="leader", password=PASSWORD).json()["mfa_required"])

    def test_confirmation_time_is_adjustable(self):
        SecurityPolicy.objects.create(step_up_max_age_seconds=60)
        self.login()
        self.assertEqual(self.client.get("/api/v1/auth/mfa/").json()["step_up_max_age_seconds"], 60)
        self.advance(60)
        self.assertEqual(self.post("mfa/recovery-codes/").status_code, 200)
        self.advance(1)
        self.assertEqual(self.post("mfa/recovery-codes/").json()["code"], "reauthentication_required")

    @override_settings(CONFIGURATION_ENV_OVERRIDES=frozenset({"MFA_REVERIFY_SECONDS"}), MFA_REVERIFY_SECONDS=DAY)
    def test_environment_wins(self):
        SecurityPolicy.objects.create(mfa_reverify_seconds=30 * DAY)
        self.login()
        self.advance(DAY + 1)
        self.assertEqual(self.client.get(DATA_URL).status_code, 403)
