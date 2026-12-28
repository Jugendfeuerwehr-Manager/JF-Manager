"""SSO assurance levels, delegated MFA and confirmations at the provider (#77).

The provider is simulated at HTTP level with really signed tokens. The behaviour
follows dev/sso/claims-matrix.md (Keycloak: acr levels and PAR, authentik: amr).
"""

import json
import time
from unittest.mock import Mock, patch
from urllib.parse import parse_qs, urlparse

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.cache import cache
from django.test import TestCase, override_settings

from settings_manager.models import OIDCAcrMapping, OIDCConfig
from users import mfa
from users.mfa_policy import POLICY_KEY
from users.models import MFADevice, UserSession
from users.services import oidc_flow

User = get_user_model()
ISSUER = "https://idp.example.test"
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
PAR = {"pushed_authorization_request_endpoint": f"{ISSUER}/par"}
SECRET = "JBSWY3DPEHPK3PXPJBSWY3DPEHPK3PXP"
# Harmless endpoint that needs a session and MFA, and one that needs step-up.
DATA_URL = "/api/v1/auth/devices/"
STEP_UP_URL = "/api/v1/auth/mfa/recovery-codes/"


class FakeProvider:
    def __init__(self, extra_discovery=None):
        self.discovery = {
            "issuer": ISSUER,
            "authorization_endpoint": f"{ISSUER}/authorize",
            "token_endpoint": f"{ISSUER}/token",
            "jwks_uri": f"{ISSUER}/jwks",
            **(extra_discovery or {}),
        }
        self.kid, self.key = "one", KEY
        self.pushed, self.jwks_requests, self.id_token = [], 0, None
        self.par_status = 201

    def get(self, url, **kwargs):
        if url.endswith("/.well-known/openid-configuration"):
            return self._response(self.discovery)
        self.jwks_requests += 1
        jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(self.key.public_key()))
        return self._response({"keys": [{**jwk, "kid": self.kid, "use": "sig"}]})

    def post(self, url, data=None, **kwargs):
        if url == f"{ISSUER}/par":
            self.pushed.append(data)
            return self._response({"request_uri": f"urn:par:{len(self.pushed)}"}, self.par_status)
        return self._response({"id_token": self.id_token})

    @staticmethod
    def _response(data, status=200):
        response = Mock(status_code=status)
        response.json.return_value = data
        return response

    def sign(self, claims, *, key=None):
        self.id_token = jwt.encode(claims, key or self.key, algorithm="RS256", headers={"kid": self.kid})


@override_settings(
    FRONTEND_URL="https://app.example.test", ALLOWED_HOSTS=["testserver"], OIDC_ALLOW_MFA_DELEGATION=True
)
class AssuranceTestCase(TestCase):
    def setUp(self):
        cache.clear()
        self.provider = FakeProvider(PAR)
        for name in ("get", "post"):
            patcher = patch(f"users.services.oidc_tokens.requests.{name}", side_effect=getattr(self.provider, name))
            patcher.start()
            self.addCleanup(patcher.stop)
        self.config = OIDCConfig.get_or_create_default()
        self.config.enabled = True
        self.config.issuer_url = ISSUER
        self.config.client_id = "client"
        self.config.client_secret = "synthetic-secret"
        self.config.save()
        for value, level in (("aal1", "aal1"), ("aal2", "aal2")):
            OIDCAcrMapping.objects.create(oidc_config=self.config, acr_value=value, level=level)
        self.plain = self.account("plain")
        self.leader = self.account("leader")
        self.leader.user_permissions.add(
            Permission.objects.get(content_type__app_label="members", codename="view_member")
        )
        self.admin = self.account("admin", is_superuser=True, is_staff=True)

    def account(self, name, **flags):
        return User.objects.create_user(
            username=name, auth_source="oidc", oidc_issuer=ISSUER, oidc_subject=f"sub-{name}", **flags
        )

    def mode(self, mode):
        self.config.mfa_mode = mode
        self.config.step_up_acr = "aal2" if mode == "provider_acr" else ""
        self.config.save()

    def begin(self, **params):
        response = self.client.get("/api/v1/auth/oidc/login/", {"next": "/members", **params})
        self.assertEqual(response.status_code, 200, response.content)
        return self.requested(response.json()["authorization_url"])

    def requested(self, url):
        """Parameters the provider receives, wherever they travelled."""
        query = {key: values[0] for key, values in parse_qs(urlparse(url).query).items()}
        return self.provider.pushed[-1] if "request_uri" in query else query

    def answer(self, user, *, key=None, **claims):
        """Finish the running flow; returns ('retry', params) or ('done', result query)."""
        flow = self.client.session[oidc_flow.FLOW_KEY]
        now = int(time.time())
        token = {
            "iss": ISSUER, "aud": "client", "sub": user.oidc_subject, "nonce": flow["nonce"],
            "iat": now, "exp": now + 300, "auth_time": now, "sid": "provider-session", "email": "p@example.test", **claims,
        }  # fmt: skip
        self.provider.sign({name: value for name, value in token.items() if value is not None}, key=key)
        response = self.client.get("/api/v1/auth/oidc/callback/", {"code": "synthetic", "state": flow["state"]})
        self.assertEqual(response.status_code, 302)
        location = response["Location"]
        if location.startswith(ISSUER):
            return "retry", self.requested(location)
        page = "step-up/done" if flow["popup"] else "callback"
        self.assertTrue(location.startswith(f"https://app.example.test/auth/oidc/{page}?"), location)
        return "done", {key: values[0] for key, values in parse_qs(urlparse(location).query).items()}

    def signed_in(self):
        return self.client.get("/api/v1/auth/session/").json()["authenticated"]

    def code(self, response):
        self.assertEqual(response.status_code, 403, response.content)
        return response.json()["code"]

    def set_session(self, **values):
        session = self.client.session
        for key, value in values.items():
            session[key] = value
        session.save()


class ProviderAcrTests(AssuranceTestCase):
    def setUp(self):
        super().setUp()
        self.mode("provider_acr")

    def test_account_without_mfa_duty_signs_in_with_one_factor(self):
        params = self.begin()
        self.assertNotIn("claims", params)
        self.assertNotIn("max_age", params)
        self.assertEqual(self.answer(self.plain, acr="aal1"), ("done", {"result": "ok", "next": "/members"}))
        self.assertEqual(self.client.get(DATA_URL).json()[0]["second_factor"], False)

    def test_leader_is_sent_back_once_for_the_second_level(self):
        self.begin()
        step, params = self.answer(self.leader, acr="aal1")
        self.assertEqual(step, "retry")
        self.assertEqual(json.loads(params["claims"]), {"id_token": {"acr": {"essential": True, "values": ["aal2"]}}})
        self.assertNotIn("max_age", params)
        self.assertFalse(self.signed_in())
        self.assertEqual(self.answer(self.leader, acr="aal2"), ("done", {"result": "ok", "next": "/members"}))
        device = self.client.get(DATA_URL).json()[0]
        self.assertTrue(device["second_factor"])
        self.assertEqual(UserSession.objects.get(user=self.leader).oidc_sid, "provider-session")

    def test_second_refusal_ends_the_login(self):
        self.begin()
        self.assertEqual(self.answer(self.leader, acr="aal1")[0], "retry")
        self.assertEqual(self.answer(self.leader, acr="aal1"), ("done", {"error": "assurance_insufficient"}))
        self.assertFalse(self.signed_in())

    def test_weak_evidence_never_counts_as_second_factor(self):
        now = int(time.time())
        for claims in (
            {"acr": "gold"},
            {"acr": None},
            {"acr": ["aal2"]},
            {"acr": "aal1", "amr": ["pwd", "otp"]},
            {"acr": "aal2", "auth_time": None},
            {"acr": "aal2", "auth_time": "soon"},
            {"acr": "aal2", "auth_time": True},
            {"acr": "aal2", "auth_time": now + 3600},
        ):
            with self.subTest(claims=claims):
                self.begin()
                self.assertEqual(self.answer(self.leader, **claims)[0], "retry")
                self.assertFalse(self.signed_in())

    def test_admin_needs_a_fresh_factor_even_if_the_first_answer_claims_level_two(self):
        self.begin()
        # Keycloak reports aal2 for a remembered factor after a password-only login.
        step, params = self.answer(self.admin, acr="aal2")
        self.assertEqual((step, params["max_age"]), ("retry", "10"))
        self.assertIn("claims", params)
        self.assertEqual(self.answer(self.admin, acr="aal2")[1]["result"], "ok")
        self.assertEqual(self.client.post(STEP_UP_URL).json()["code"], "mfa_managed_by_provider")

    def test_admin_with_old_provider_session_is_refused(self):
        self.begin()
        self.answer(self.admin, acr="aal1")
        old = int(time.time()) - 3600
        self.assertEqual(
            self.answer(self.admin, acr="aal2", auth_time=old), ("done", {"error": "assurance_insufficient"})
        )

    def test_requirements_travel_by_par_and_failure_does_not_fall_back(self):
        self.begin()
        self.answer(self.leader, acr="aal1")
        self.assertEqual(self.provider.pushed[-1]["client_secret"], "synthetic-secret")
        self.begin()
        self.provider.par_status = 400
        self.assertEqual(self.answer(self.leader, acr="aal1"), ("done", {"error": "unavailable"}))

    def test_par_endpoint_on_foreign_host_is_not_called(self):
        self.provider.discovery["pushed_authorization_request_endpoint"] = "https://collector.example/par"
        self.begin()
        self.assertEqual(self.answer(self.leader, acr="aal1"), ("done", {"error": "unavailable"}))
        self.assertEqual(self.provider.pushed, [])

    def test_local_factor_of_an_sso_account_is_kept_but_not_asked(self):
        MFADevice.objects.create(user=self.leader, secret=SECRET, confirmed_at="2026-01-01T00:00:00Z")
        self.begin()
        self.answer(self.leader, acr="aal1")
        self.assertEqual(self.answer(self.leader, acr="aal2")[1]["result"], "ok")
        self.assertTrue(mfa.has_totp(self.leader))

    def test_enrolment_is_closed_for_sso_accounts_only(self):
        self.begin()
        self.answer(self.plain, acr="aal1")
        for path in ("setup/", "confirm/", "recovery-codes/", "passkeys/register/begin/", "passkeys/register/finish/"):
            response = self.client.post(f"/api/v1/auth/mfa/{path}", {}, content_type="application/json")
            self.assertEqual(self.code(response), "mfa_managed_by_provider", path)
        self.assertTrue(self.client.get("/api/v1/auth/mfa/").json()["managed_by_provider"])
        local = User.objects.create_user(username="local", password="Synthetic-Passw0rd!")
        self.client.force_login(local)
        self.assertEqual(self.client.post("/api/v1/auth/mfa/setup/").status_code, 200)

    def test_new_duty_during_a_session_asks_the_provider(self):
        self.begin()
        self.answer(self.plain, acr="aal1")
        self.assertEqual(self.client.get(DATA_URL).status_code, 200)
        self.plain.user_permissions.add(
            Permission.objects.get(content_type__app_label="members", codename="view_member")
        )
        session = self.client.session
        session.pop(POLICY_KEY)
        session.save()
        self.assertEqual(self.code(self.client.get(DATA_URL)), "mfa_reverification_required")
        self.begin(confirm="1")
        self.assertEqual(self.answer(self.plain, acr="aal2")[1]["confirmed"], "1")
        self.assertEqual(self.client.get(DATA_URL).status_code, 200)

    def test_withdrawn_delegation_requires_a_local_factor_again(self):
        self.begin()
        self.answer(self.leader, acr="aal1")
        self.answer(self.leader, acr="aal2")
        self.assertEqual(self.client.get(DATA_URL).status_code, 200)
        session = self.client.session
        session.pop(POLICY_KEY)
        session.save()
        with override_settings(OIDC_ALLOW_MFA_DELEGATION=False):
            self.assertEqual(self.code(self.client.get(DATA_URL)), "mfa_setup_required")
            self.assertTrue(self.client.get("/api/v1/auth/session/").json()["mfa_setup_required"])
            self.client.logout()
            self.begin()
            self.assertEqual(self.answer(self.leader, acr="aal2")[1]["result"], "ok")
            self.assertTrue(self.client.get("/api/v1/auth/session/").json()["mfa_setup_required"])

    def test_foreign_signature_nonce_and_audience_are_rejected(self):
        for change in ({"key": OTHER_KEY}, {"nonce": "x"}, {"aud": "other"}, {"iss": "https://evil.example"}):
            with self.subTest(change=list(change)):
                self.begin()
                self.assertEqual(self.answer(self.plain, **change), ("done", {"error": "verification_failed"}))

    def test_rotated_signing_key_is_loaded_once(self):
        self.begin()
        self.answer(self.plain)
        self.begin()
        self.answer(self.plain)
        self.assertEqual(self.provider.jwks_requests, 1)
        self.provider.kid, self.provider.key = "two", OTHER_KEY
        self.begin()
        self.assertEqual(self.answer(self.plain)[1]["result"], "ok")
        self.assertEqual(self.provider.jwks_requests, 2)


class ProviderAmrTests(AssuranceTestCase):
    def setUp(self):
        super().setUp()
        self.provider.discovery.pop("pushed_authorization_request_endpoint")
        self.mode("provider_amr")

    def test_interactive_login_with_mfa_needs_no_second_round(self):
        for user in (self.leader, self.admin):
            self.begin()
            self.assertEqual(self.answer(user, amr=["pwd", "otp", "mfa"])[1]["result"], "ok")

    def test_remembered_factor_is_asked_again_and_then_refused(self):
        self.begin()
        step, params = self.answer(self.leader, amr=["pwd"], acr="aal2")
        self.assertEqual((step, params["max_age"]), ("retry", "10"))
        self.assertEqual(self.answer(self.leader, amr=["pwd"]), ("done", {"error": "assurance_insufficient"}))

    def test_admin_with_old_authentication_must_repeat_it(self):
        self.begin()
        step, params = self.answer(self.admin, amr=["mfa"], auth_time=int(time.time()) - 60)
        self.assertEqual((step, params["max_age"]), ("retry", "10"))


class ConfirmationTests(AssuranceTestCase):
    def setUp(self):
        super().setUp()
        self.mode("provider_acr")
        self.begin()
        self.answer(self.leader, acr="aal1")
        self.answer(self.leader, acr="aal2")
        self.key = self.client.session.session_key

    def confirmed(self):
        return mfa.REAUTH_KEY in self.client.session

    def test_login_without_forced_authentication_is_no_confirmation(self):
        self.assertFalse(self.confirmed())

    def test_confirmation_changes_only_the_time_stamps(self):
        self.leader.user_permissions.add(Permission.objects.get(codename="change_oidc_settings"))
        response = self.client.patch(
            "/api/v1/settings/oidc/", {"provider_name": "Neu"}, content_type="application/json"
        )
        self.assertEqual(self.code(response), "reauthentication_required")
        params = self.begin(confirm="1")
        self.assertEqual(params["max_age"], "10")
        self.assertIn("claims", params)
        self.assertEqual(
            self.answer(self.leader, acr="aal2"), ("done", {"result": "ok", "confirmed": "1", "next": "/members"})
        )
        self.assertEqual(self.client.session.session_key, self.key)
        response = self.client.patch(
            "/api/v1/settings/oidc/", {"provider_name": "Neu"}, content_type="application/json"
        )
        self.assertEqual(response.status_code, 200, response.content)

    def test_popup_ends_on_its_own_page_and_the_session_reports_the_confirmation(self):
        status = self.client.get("/api/v1/auth/session/").json()
        self.assertIsNone(status["step_up_confirmed_at"])
        self.begin(confirm="1", popup="1")
        self.assertEqual(self.answer(self.admin, acr="aal2"), ("done", {"error": "account_mismatch"}))
        self.begin(confirm="1", popup="1")
        self.assertEqual(self.answer(self.leader, acr="aal1"), ("done", {"error": "assurance_insufficient"}))
        self.assertIsNone(self.client.get("/api/v1/auth/session/").json()["step_up_confirmed_at"])
        self.begin(confirm="1", popup="1")
        self.assertEqual(self.answer(self.leader, acr="aal2")[1]["result"], "ok")
        self.assertGreater(self.client.get("/api/v1/auth/session/").json()["step_up_confirmed_at"], 0)
        self.assertEqual(self.client.session.session_key, self.key)

    def test_popup_is_ignored_for_a_login(self):
        self.client.logout()
        self.assertNotIn("step_up_confirmed_at", self.client.get("/api/v1/auth/session/").json())
        self.begin(confirm="1", popup="1")
        self.assertFalse(self.client.session[oidc_flow.FLOW_KEY]["popup"])

    def test_insufficient_or_stale_evidence_confirms_nothing(self):
        for claims in (
            {"acr": "aal1"},
            {"acr": "aal2", "auth_time": int(time.time()) - 60},
            {"acr": "aal2", "auth_time": None},
        ):
            with self.subTest(claims=claims):
                self.begin(confirm="1")
                self.assertEqual(self.answer(self.leader, **claims), ("done", {"error": "assurance_insufficient"}))
                self.assertFalse(self.confirmed())
                self.assertTrue(self.signed_in())

    def test_other_provider_account_is_refused_and_session_stays(self):
        self.begin(confirm="1")
        self.assertEqual(self.answer(self.admin, acr="aal2"), ("done", {"error": "account_mismatch"}))
        self.assertFalse(self.confirmed())
        self.assertEqual(self.client.get("/api/v1/users/me/").json()["username"], "leader")

    def test_confirmation_after_logout_does_not_sign_in(self):
        self.begin(confirm="1")
        flow = self.client.session[oidc_flow.FLOW_KEY]
        self.client.logout()
        self.client.get("/api/v1/auth/session/")
        session = self.client.session
        session[oidc_flow.FLOW_KEY] = flow
        session.save()
        self.client.cookies["sessionid"] = session.session_key
        self.assertEqual(self.answer(self.leader, acr="aal2"), ("done", {"error": "expired"}))
        self.assertFalse(self.signed_in())

    def test_password_endpoint_points_to_the_provider(self):
        response = self.client.post("/api/v1/auth/reauthenticate/", {}, content_type="application/json")
        self.assertEqual((response.status_code, response.json()["code"]), (400, "sso_reauthentication_required"))

    def test_expired_second_factor_is_renewed_at_the_provider(self):
        self.set_session(**{mfa.MFA_VERIFIED_KEY: int(time.time()) - 31 * 86400})
        self.assertEqual(self.code(self.client.get(DATA_URL)), "mfa_reverification_required")
        self.begin(confirm="1")
        self.answer(self.leader, acr="aal2")
        self.assertEqual(self.client.get(DATA_URL).status_code, 200)


@override_settings(OIDC_ALLOW_MFA_DELEGATION=False)
class LocalModeTests(AssuranceTestCase):
    def reauthenticated_at(self):
        return self.client.session.get(mfa.REAUTH_KEY)

    def test_silent_sso_login_is_no_confirmation_any_more(self):
        old = int(time.time()) - 3600
        self.begin()
        self.assertEqual(self.answer(self.leader, auth_time=old)[1]["result"], "ok")
        self.assertIsNone(self.reauthenticated_at())
        self.assertEqual(self.code(self.client.post("/api/v1/auth/mfa/setup/")), "reauthentication_required")
        # The confirmation asks the provider for a real authentication; then enrolment works.
        self.assertEqual(self.begin(confirm="1")["max_age"], "10")
        self.assertEqual(self.answer(self.leader, auth_time=old), ("done", {"error": "assurance_insufficient"}))
        self.begin(confirm="1")
        self.assertEqual(self.answer(self.leader)[1]["confirmed"], "1")
        self.assertEqual(self.client.post("/api/v1/auth/mfa/setup/").status_code, 200)

    def test_provider_without_auth_time_keeps_working(self):
        self.begin()
        self.answer(self.leader, auth_time=None)
        self.assertEqual(self.client.post("/api/v1/auth/mfa/setup/").status_code, 200)

    def test_confirmation_counts_from_the_authentication_time(self):
        stamp = int(time.time()) - 200
        self.begin()
        self.answer(self.plain, auth_time=stamp)
        self.assertEqual(self.reauthenticated_at(), stamp)

    def test_provider_evidence_does_not_replace_the_local_factor(self):
        self.mode("provider_amr")
        MFADevice.objects.create(user=self.leader, secret=SECRET, confirmed_at="2026-01-01T00:00:00Z")
        self.begin()
        self.assertEqual(self.answer(self.leader, amr=["mfa"])[1]["result"], "mfa_required")
        self.assertFalse(self.signed_in())
        code = mfa.totp_at(SECRET, mfa.current_step())
        self.client.post("/api/v1/auth/session/mfa/", {"code": code}, content_type="application/json")
        self.assertTrue(self.signed_in())
        self.assertIsNotNone(self.reauthenticated_at())
        response = self.client.get("/api/v1/auth/oidc/login/", {"confirm": "1"})
        self.assertEqual((response.status_code, response.json()["code"]), (400, "local_confirmation_required"))

    def test_local_account_cannot_confirm_at_the_provider(self):
        self.client.force_login(User.objects.create_user(username="local"))
        self.assertEqual(self.client.get("/api/v1/auth/oidc/login/", {"confirm": "1"}).status_code, 400)


class SuperuserClaimTests(AssuranceTestCase):
    def sign_in(self, user, groups):
        self.begin()
        return self.answer(user, groups=groups, email="p@example.test", email_verified=True)

    def setUp(self):
        super().setUp()
        self.config.admin_group = "admins"
        self.config.save()

    def test_claim_grants_and_revokes_by_default_and_is_logged(self):
        with self.assertLogs("security.oidc", "WARNING") as logs:
            self.sign_in(self.plain, ["admins"])
        self.plain.refresh_from_db()
        self.assertTrue(self.plain.is_superuser)
        self.assertIn(f"user={self.plain.pk} flag=is_superuser value=True", logs.output[0])
        self.assertNotIn("plain", logs.output[0])

    @override_settings(OIDC_SUPERUSER_FROM_CLAIM=False)
    def test_switched_off_the_provider_can_only_revoke(self):
        self.sign_in(self.plain, ["admins"])
        self.plain.refresh_from_db()
        self.assertFalse(self.plain.is_superuser)
        self.sign_in(self.admin, [])
        self.admin.refresh_from_db()
        self.assertFalse(self.admin.is_superuser)
