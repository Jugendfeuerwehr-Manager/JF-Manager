"""Back-channel logout and the maximum age of SSO sessions (#77)."""

import time
from unittest.mock import patch
from urllib.parse import urlencode

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from django.contrib.auth import get_user_model
from django.test import Client, override_settings
from django.utils import timezone

from api_tests.test_oidc_assurance import ISSUER, SECRET, AssuranceTestCase
from settings_manager.models import SecurityPolicy
from users import session_policy
from users.models import MFADevice, UserSession
from users.services import oidc_flow
from users.services.oidc_tokens import LOGOUT_EVENT

User = get_user_model()
URL = "/api/v1/auth/oidc/backchannel-logout/"
SESSION_URL = "/api/v1/auth/session/"
ROGUE_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


class LogoutTestCase(AssuranceTestCase):
    def sign_in(self, user, sid):
        """Finish an SSO login in a browser of its own."""
        self.client = Client()
        self.begin()
        self.assertEqual(self.answer(user, sid=sid)[1].get("result"), "ok")
        return self.client

    def token(self, *, key=None, headers=None, **claims):
        now = int(time.time())
        self.counter = getattr(self, "counter", 0) + 1
        payload = {
            "iss": ISSUER, "aud": "client", "iat": now, "exp": now + 120, "jti": f"token-{self.counter}",
            "events": {LOGOUT_EVENT: {}}, **claims,
        }  # fmt: skip
        payload = {name: value for name, value in payload.items() if value is not None}
        return jwt.encode(
            payload, key or self.provider.key, algorithm="RS256", headers={"kid": self.provider.kid, **(headers or {})}
        )

    def logout(self, token=None, **claims):
        # A provider has neither cookies nor a CSRF token.
        body = urlencode({"logout_token": token or self.token(**claims)})
        return Client(enforce_csrf_checks=True).post(URL, body, content_type="application/x-www-form-urlencoded")

    def active(self, client):
        return client.get(SESSION_URL).json()["authenticated"]


class BackchannelLogoutTests(LogoutTestCase):
    def test_sid_ends_exactly_this_session(self):
        phone, laptop = self.sign_in(self.plain, "phone"), self.sign_in(self.plain, "laptop")
        with self.assertLogs("security.oidc", "INFO") as logs:
            response = self.logout(sid="phone", sub="sub-plain")
        self.assertEqual((response.status_code, response.content), (200, b""))
        self.assertIn("no-store", response["Cache-Control"])
        self.assertFalse(self.active(phone))
        self.assertTrue(self.active(laptop))
        self.assertIn("by=sid sessions=1", logs.output[0])
        self.assertNotIn("sub-plain", logs.output[0])

    def test_subject_ends_all_sessions_of_this_account_only(self):
        first, second = self.sign_in(self.plain, "a"), self.sign_in(self.plain, "b")
        other = self.sign_in(self.leader, "c")
        # Same subject text, but not an account of this provider.
        User.objects.create_user(username="local", password="synthetic-pass-1", oidc_subject="sub-plain")
        local = Client()
        local.login(username="local", password="synthetic-pass-1")
        self.assertEqual(self.logout(sub="sub-plain").status_code, 200)
        self.assertEqual([self.active(item) for item in (first, second, other, local)], [False, False, True, True])

    def test_sid_of_another_account_or_provider_ends_nothing(self):
        browser = self.sign_in(self.plain, "one")
        self.assertEqual(self.logout(sid="one", sub="sub-leader").status_code, 200)
        self.assertEqual(self.logout(sid="unknown").status_code, 200)
        self.assertTrue(self.active(browser))
        User.objects.filter(pk=self.plain.pk).update(oidc_issuer="https://former.example.test")
        self.assertEqual(self.logout(sid="one").status_code, 200)
        self.assertTrue(self.active(browser))

    def test_invalid_tokens_are_refused_without_details(self):
        browser = self.sign_in(self.plain, "one")
        now = int(time.time())
        cases = {
            "signature": {"key": ROGUE_KEY},
            "audience": {"aud": "another-client"},
            "issuer": {"iss": "https://evil.example.test"},
            "nonce": {"nonce": "value"},
            "no events": {"events": None},
            "other event": {"events": {"http://schemas.openid.net/event/other": {}}},
            "events as text": {"events": LOGOUT_EVENT},
            "too old": {"iat": now - 400, "exp": now + 100},
            "from the future": {"iat": now + 400, "exp": now + 900},
            "expired": {"exp": now - 90},
            "no iat": {"iat": None},
            "no jti": {"jti": None},
            "empty sid": {"sid": ""},
            "sid is a list": {"sid": ["one"]},
        }
        for name, claims in cases.items():
            with self.subTest(name):
                response = self.logout(**{"sid": "one", "sub": "sub-plain", **claims})
                self.assertEqual((response.status_code, response.json()), (400, {"error": "invalid_request"}))
        self.assertEqual(self.logout().status_code, 400, "neither sid nor sub")
        self.assertTrue(self.active(browser))

    def test_unsigned_symmetric_and_malformed_tokens_are_refused(self):
        browser = self.sign_in(self.plain, "one")
        claims = jwt.decode(self.token(sid="one"), options={"verify_signature": False})
        for token in (
            jwt.encode(claims, None, algorithm="none"),
            jwt.encode(claims, "synthetic-secret-synthetic-secret", algorithm="HS256", headers={"kid": "one"}),
            "not-a-token",
            "a.b.c",
            "ü",
        ):
            self.assertEqual(self.logout(token).status_code, 400)
        self.assertEqual(self.logout(" ").status_code, 400)
        self.assertTrue(self.active(browser))

    def test_id_token_is_no_logout_token_and_vice_versa(self):
        browser = self.sign_in(self.plain, "one")
        self.assertEqual(self.logout(self.provider.id_token).status_code, 400)
        self.assertTrue(self.active(browser))
        self.client = Client()
        self.begin()
        with patch.object(self.provider, "sign", side_effect=lambda *a, **k: None):
            self.provider.id_token = self.token(sid="one", sub="sub-plain")
            self.assertEqual(self.answer(self.plain), ("done", {"error": "verification_failed"}))

    def test_token_works_once(self):
        token = self.token(sub="sub-plain")
        self.assertEqual(self.logout(token).status_code, 200)
        browser = self.sign_in(self.plain, "new")
        self.assertEqual(self.logout(token).status_code, 400)
        self.assertTrue(self.active(browser))

    def test_failed_delivery_may_be_repeated(self):
        browser = self.sign_in(self.plain, "one")
        token = self.token(sid="one")
        broken = patch("users.services.oidc_logout._end_sessions", side_effect=RuntimeError)
        with broken, self.assertRaises(RuntimeError):
            self.logout(token)
        self.assertEqual(self.logout(token).status_code, 200)
        self.assertFalse(self.active(browser))

    def test_only_post_and_only_while_sso_is_enabled(self):
        self.assertEqual(Client().get(URL).status_code, 405)
        self.config.enabled = False
        self.config.save()
        self.assertEqual(self.logout(sub="sub-plain").status_code, 400)

    def test_rotated_key_is_loaded_but_unknown_keys_do_not_flood_the_provider(self):
        browser = self.sign_in(self.plain, "one")
        self.provider.kid, self.provider.key = "two", ROGUE_KEY
        self.assertEqual(self.logout(sid="one").status_code, 200)
        self.assertFalse(self.active(browser))
        requests = self.provider.jwks_requests
        for number in range(5):
            self.logout(sid="one", headers={"kid": f"made-up-{number}"})
        self.assertEqual(self.provider.jwks_requests, requests)

    def test_only_refused_tokens_are_limited(self):
        for _ in range(70):
            self.assertEqual(self.logout(sub="sub-plain").status_code, 200)
        codes = [self.logout("not-a-token").status_code for _ in range(61)]
        self.assertEqual((codes[59], codes[60]), (400, 429))


class ReplacedProviderSessionTests(LogoutTestCase):
    """authentik ends its old session whenever a confirmation authenticates again."""

    def setUp(self):
        super().setUp()
        self.browser = self.sign_in(self.plain, "old")
        self.begin(confirm="1", popup="1")

    def device(self):
        return UserSession.objects.get(user=self.plain)

    def test_confirmation_survives_the_logout_of_the_replaced_session(self):
        self.assertEqual(self.logout(sid="old", sub="sub-plain").status_code, 200)
        self.assertTrue(self.active(self.browser))
        self.assertEqual(self.answer(self.plain, sid="new")[1]["result"], "ok")
        self.assertEqual((self.device().oidc_sid, self.device().ends_at), ("new", None))
        # A late report about the old session changes nothing, one about the new session counts.
        self.logout(sid="old")
        self.assertTrue(self.active(self.browser))
        self.logout(sid="new")
        self.assertFalse(self.active(self.browser))

    def test_session_ends_if_the_confirmation_never_arrives(self):
        self.logout(sid="old")
        deadline = self.device().ends_at
        self.assertLessEqual(deadline.timestamp(), time.time() + 300)
        # Starting over does not buy more time.
        self.begin(confirm="1")
        self.logout(sid="old")
        self.assertEqual(self.device().ends_at, deadline)
        UserSession.objects.update(ends_at=timezone.now())
        self.assertFalse(self.active(self.browser))

    def test_failed_confirmation_does_not_lift_the_deadline(self):
        self.logout(sid="old")
        self.assertEqual(self.answer(self.leader, sid="new")[1]["error"], "account_mismatch")
        self.assertIsNotNone(self.device().ends_at)

    def test_expired_confirmation_and_account_logout_end_at_once(self):
        self.logout(sub="sub-plain")
        self.assertFalse(self.active(self.browser))
        self.sign_in(self.plain, "old")
        self.begin(confirm="1")
        flow = self.client.session[oidc_flow.FLOW_KEY]
        self.set_session(**{oidc_flow.FLOW_KEY: {**flow, "started_at": flow["started_at"] - 301}})
        self.logout(sid="old")
        self.assertFalse(self.active(self.client))


class PendingLoginTests(LogoutTestCase):
    """JF-Manager checks the second factor itself, so the login waits here."""

    def setUp(self):
        super().setUp()
        MFADevice.objects.create(user=self.leader, secret=SECRET, confirmed_at=timezone.now())
        self.begin()
        self.assertEqual(self.answer(self.leader, sid="waiting")[1]["result"], "mfa_required")

    def finish(self):
        with patch("users.session_views.verify_second_factor", return_value=True):
            return self.client.post(f"{SESSION_URL}mfa/", {"code": "123456"}, content_type="application/json")

    def test_session_after_the_local_factor_ends_with_the_provider(self):
        self.assertEqual(self.finish().status_code, 200)
        self.assertEqual(UserSession.objects.get(user=self.leader).oidc_sid, "waiting")
        self.logout(sid="waiting")
        self.assertFalse(self.active(self.client))

    def test_logout_while_the_login_waits_prevents_the_session(self):
        self.logout(sid="waiting")
        response = self.finish()
        self.assertEqual((response.status_code, response.json()["code"]), (400, "mfa_login_expired"))
        self.assertFalse(self.active(self.client))


class SsoSessionAgeTests(LogoutTestCase):
    def policy(self, **values):
        SecurityPolicy.objects.update_or_create(pk=1, defaults=values)

    def test_sso_session_ends_after_its_own_maximum(self):
        self.policy(sso_session_max_age_seconds=2 * 86400)
        browser = self.sign_in(self.plain, "one")
        status = browser.get(SESSION_URL).json()
        # The idle limit never exceeds the absolute one.
        self.assertEqual(status["idle_timeout_seconds"], 2 * 86400)
        self.client = browser
        self.set_session(**{session_policy.STARTED_KEY: int(time.time()) - 2 * 86400 + 60})
        self.assertTrue(self.active(browser))
        self.set_session(**{session_policy.STARTED_KEY: int(time.time()) - 2 * 86400 - 1})
        self.assertFalse(self.active(browser))

    def test_shorter_profile_wins_and_local_accounts_are_unaffected(self):
        policy = dict(privileged_session_max_age_seconds=3600, sso_session_max_age_seconds=86400)
        self.policy(**policy)
        for privileged, sso, absolute in ((True, True, 3600), (False, True, 86400), (False, False, 90 * 86400)):
            session = {session_policy.PRIVILEGED_KEY: privileged, session_policy.SSO_KEY: sso}
            self.assertEqual(session_policy.lifetimes(session)[1], absolute)
        local = User.objects.create_user(username="local", password="synthetic-pass-1")
        self.client = Client()
        self.client.force_login(local)
        self.assertFalse(self.client.session[session_policy.SSO_KEY])

    def test_sessions_from_before_the_update_are_included(self):
        browser = self.sign_in(self.plain, "one")
        session = browser.session
        del session[session_policy.SSO_KEY]
        session[session_policy.STARTED_KEY] = int(time.time()) - 31 * 86400
        session[session_policy.PRIVILEGE_CHECKED_KEY] = 0
        session.save()
        self.assertFalse(self.active(browser))

    @override_settings(SSO_SESSION_MAX_AGE_SECONDS=7200, CONFIGURATION_ENV_OVERRIDES={"SSO_SESSION_MAX_AGE_SECONDS"})
    def test_environment_overrides_the_stored_value(self):
        self.policy(sso_session_max_age_seconds=86400)
        browser = self.sign_in(self.plain, "one")
        self.assertEqual(browser.get(SESSION_URL).json()["idle_timeout_seconds"], 7200)
