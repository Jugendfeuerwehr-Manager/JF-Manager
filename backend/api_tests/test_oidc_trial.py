"""Trial login of the SSO setup assistant (#77, phase 4)."""

import time
from unittest.mock import Mock, patch
from urllib.parse import parse_qs, urlparse

import requests
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.core.management import call_command
from django.test import Client, SimpleTestCase, TestCase, override_settings

from api_tests.test_oidc_assurance import ISSUER, OTHER_KEY, PAR, AssuranceTestCase
from departments.models import Department, RoleGrant, UserDepartmentRole
from settings_manager.models import OIDCConfig, OIDCGroupMapping
from users import mfa
from users.models import MFADevice, UserSession
from users.services import oidc_checks, oidc_flow, oidc_trial

User = get_user_model()
START = "/api/v1/auth/oidc/test-login/start/"
REPORT = "/api/v1/auth/oidc/test-login/report/"
STATUS = "/api/v1/auth/oidc/setup-status/"
SETTINGS = "/api/v1/settings/oidc/"
AMR = {"mfa_mode": "provider_amr"}
ACR = {
    "mfa_mode": "provider_acr",
    "step_up_acr": "gold",
    "acr_mappings": [{"acr_value": "silver", "level": "aal1"}, {"acr_value": "gold", "level": "aal2"}],
}


def grant(user, *codenames):
    user.user_permissions.add(
        *Permission.objects.filter(content_type__app_label="settings_manager", codename__in=codenames)
    )


class TrialTestCase(AssuranceTestCase):
    def setUp(self):
        super().setUp()
        # The assistant runs before SSO is switched on.
        self.config.enabled = False
        self.config.save()
        self.editor = User.objects.create_user(username="editor", email="editor@example.test")
        grant(self.editor, "view_oidc_settings", "change_oidc_settings")
        self.client = self.browser(self.editor)

    def browser(self, user, *, confirmed=True):
        client = Client()
        client.force_login(user)
        session = client.session
        session[mfa.MFA_VERIFIED_KEY] = int(time.time())
        session[mfa.REAUTH_KEY] = int(time.time()) if confirmed else 0
        session.save()
        return client

    def start_trial(self, body=None):
        response = self.client.post(START, body or {}, content_type="application/json")
        self.assertEqual(response.status_code, 200, response.content)
        return self.requested(response.json()["authorization_url"])

    def callback(self, **params):
        response = self.client.get("/api/v1/auth/oidc/callback/", params)
        self.assertEqual(response.status_code, 302)
        location = urlparse(response["Location"])
        return location.path, {key: values[0] for key, values in parse_qs(location.query).items()}

    def finish(self, *, key=None, **claims):
        flow = self.client.session[oidc_flow.TRIAL_FLOW_KEY]
        now = int(time.time())
        token = {
            "iss": ISSUER, "aud": "client", "sub": "someone", "nonce": flow["nonce"], "iat": now, "exp": now + 300,
            "auth_time": now, "email": "new@example.test", "email_verified": True, **claims,
        }  # fmt: skip
        self.provider.sign({name: value for name, value in token.items() if value is not None}, key=key)
        return self.callback(code="synthetic", state=flow["state"])

    def report(self):
        response = self.client.post(REPORT)
        self.assertEqual(response.status_code, 200, response.content)
        self.assertIn("no-store", response["Cache-Control"])
        return response.json().get("report")

    def trial(self, body=None, **claims):
        self.start_trial(body)
        self.finish(**claims)
        return self.report()


class TrialAccessTests(TrialTestCase):
    def test_access_matrix(self):
        scoped = User.objects.create_user(username="scoped")
        department = Department.objects.create(name="Fremde Wache", code="fremd")
        group = Group.objects.create(name="Scoped OIDC")
        group.permissions.add(*Permission.objects.filter(codename="change_oidc_settings"))
        UserDepartmentRole.objects.create(user=scoped, department=department).groups.add(group)
        reader = User.objects.create_user(username="reader")
        grant(reader, "view_oidc_settings")
        for method, url in (("post", START), ("post", REPORT), ("get", STATUS)):
            self.assertIn(getattr(Client(), method)(url).status_code, (401, 403), url)
            for user in (reader, scoped):
                response = getattr(self.browser(user), method)(f"{url}?department={department.pk}")
                self.assertEqual(response.status_code, 403, (url, user.username))
                self.assertNotIn("reauthentication_required", response.content.decode())
            self.assertEqual(getattr(self.client, method)(url).status_code, 200, url)

    def test_start_needs_a_recent_confirmation(self):
        response = self.browser(self.editor, confirmed=False).post(START)
        self.assertEqual((response.status_code, response.json()["code"]), (403, "reauthentication_required"))

    def test_start_needs_a_stored_connection(self):
        self.config.issuer_url = ""
        self.config.save()
        self.assertEqual(self.client.post(START).status_code, 400)

    def test_report_belongs_to_the_session_and_can_be_read_once(self):
        self.start_trial()
        self.assertIsNone(self.report())
        self.finish()
        other = self.browser(self.editor)
        self.assertEqual(other.post(REPORT).json(), {"status": "pending"})
        self.assertTrue(self.report()["ok"])
        self.assertIsNone(self.report())

    def test_lost_right_ends_the_trial(self):
        self.start_trial()
        self.editor.user_permissions.clear()
        self.assertEqual(self.finish(), ("/auth/oidc/test/done", {"error": "expired"}))
        self.assertNotIn(oidc_trial.REPORT_KEY, self.client.session)

    def test_another_account_in_the_same_browser_gets_no_report(self):
        self.start_trial()
        flow = self.client.session[oidc_flow.TRIAL_FLOW_KEY]
        self.client = self.browser(User.objects.create_superuser("other", "o@example.test", "x"))
        session = self.client.session
        session[oidc_flow.TRIAL_FLOW_KEY] = flow
        session.save()
        self.assertEqual(self.finish()[1], {"error": "expired"})
        self.assertIsNone(self.report())


class TrialReportTests(TrialTestCase):
    def test_trial_signs_nobody_in_and_writes_nothing(self):
        call_command("seed_role_templates", verbosity=0)
        self.mapping("leaders", "department_youth_director")
        self.config.admin_group = "admins"
        self.config.save()
        before = (User.objects.count(), RoleGrant.objects.count(), UserDepartmentRole.objects.count())
        with self.assertLogs("security.oidc", "INFO") as logs:
            self.start_trial()
            path, query = self.finish(groups=["leaders", "admins", "choir"], preferred_username="nina")
        self.assertEqual((path, query), ("/auth/oidc/test/done", {}))
        self.assertEqual(before, (User.objects.count(), RoleGrant.objects.count(), UserDepartmentRole.objects.count()))
        self.assertEqual(self.client.get("/api/v1/users/me/").json()["username"], "editor")
        # Neither the log nor the session keep what the provider sent.
        self.assertNotIn("nina", " ".join(logs.output))
        self.assertNotIn("choir", str(dict(self.client.session.items())))
        report = self.report()
        self.assertEqual(report["account"], "new")
        self.assertEqual(report["unmapped_groups"], ["choir"])
        self.assertEqual(report["roles"][0]["department"], "Wache 1")
        self.assertEqual(len(report["roles"][0]["roles"]), 1)
        self.assertTrue(report["superuser"] and report["privileged"] and report["second_factor_required"])
        self.assertIn("preferred_username", report["claims"])
        self.assertNotIn("nina", str(report))

    def mapping(self, claim, role):
        department, _ = Department.objects.get_or_create(code="wache-1", defaults={"name": "Wache 1"})
        mapping = OIDCGroupMapping.objects.create(
            oidc_config=self.config, group_claim_value=claim, department=department
        )
        mapping.auth_groups.set([Group.objects.get(role_template__key=role)])
        return mapping

    @override_settings(OIDC_SUPERUSER_FROM_CLAIM=False)
    def test_superuser_only_if_the_host_allows_it(self):
        self.config.admin_group = "admins"
        self.config.save()
        report = self.trial(groups=["admins"])
        self.assertFalse(report["superuser"] or report["privileged"] or report["second_factor_required"])

    def test_problems_of_the_account_are_named(self):
        def problem(**claims):
            report = self.trial(**claims)
            self.assertEqual(bool(report["account_problem"]), bool(report["account_problem_text"]))
            self.assertEqual(report["account"] == "rejected", bool(report["account_problem"]))
            return report["account_problem"]

        self.assertEqual(problem(email_verified=False), "email_unverified")
        self.assertEqual(problem(email=None), "no_email")
        self.assertEqual(problem(email="editor@example.test"), "email_taken")
        self.assertEqual(self.trial(sub="sub-plain", email_verified=None)["account"], "existing")
        self.plain.is_active = False
        self.plain.save()
        self.assertEqual(problem(sub="sub-plain"), "inactive")
        self.config.require_group_mapping = True
        self.config.save()
        self.assertEqual(problem(groups=["choir"]), "no_mapping")

    def test_missing_groups_claim_is_reported(self):
        self.assertFalse(self.trial()["groups_sent"])
        self.assertTrue(self.trial(groups=[])["groups_sent"])

    def test_failures_are_reported_with_their_cause(self):
        flow_state = self.start_trial()["state"]
        path, query = self.callback(error="access_denied", state=flow_state)
        self.assertEqual((path, query), ("/auth/oidc/test/done", {"error": "provider_error"}))
        self.assertEqual(self.report(), {"ok": False, "error": "provider_error", "provider_error": "access_denied"})

        state = self.start_trial()["state"]
        self.callback(error="<b>evil</b>", state=state)
        self.assertEqual(self.report(), {"ok": False, "error": "provider_error"})

        self.start_trial()
        self.finish(key=OTHER_KEY)
        self.assertEqual(self.report()["error"], "verification_failed")

        state = self.start_trial()["state"]
        refused = requests.HTTPError(response=Mock(status_code=401))
        with patch("users.services.oidc_tokens.exchange_code", side_effect=refused):
            self.callback(code="x", state=state)
        self.assertEqual(self.report()["error"], "client_rejected")

    def test_state_works_once_and_only_for_the_trial(self):
        state = self.start_trial()["state"]
        self.finish()
        self.assertTrue(self.report()["ok"])
        path, query = self.callback(code="x", state=state)
        self.assertEqual((path, query), ("/auth/oidc/callback", {"error": "expired"}))
        # A foreign state neither ends the trial nor reaches the login.
        self.start_trial()
        self.assertEqual(self.callback(code="x", state="ü")[1], {"error": "expired"})
        self.assertIn(oidc_flow.TRIAL_FLOW_KEY, self.client.session)

    def test_expired_trial_is_reported(self):
        self.start_trial()
        with patch("users.services.oidc_flow.time.time", return_value=time.time() + 301):
            self.finish()
        self.assertEqual(self.report()["error"], "expired")

    def test_sso_account_testing_with_itself_stays_bound_to_the_new_session(self):
        grant(self.plain, "change_oidc_settings")
        MFADevice.objects.create(user=self.plain, secret="JBSWY3DPEHPK3PXP", confirmed_at="2026-01-01T00:00:00Z")
        self.client = self.browser(self.plain)
        self.client.get("/api/v1/auth/devices/")
        device = UserSession.objects.get(user=self.plain)
        self.start_trial()
        deadline = oidc_flow.confirmation_deadline(self.client.session)
        self.assertGreater(deadline, time.time())
        self.finish(sub="sub-plain", sid="fresh")
        device.refresh_from_db()
        self.assertEqual(device.oidc_sid, "fresh")


class FactorProofTests(TrialTestCase):
    def factor(self, body=ACR, *, age=0, **claims):
        claims = claims or {"acr": "gold"}
        now = int(time.time())
        return self.trial(body, **{"auth_time": now - age, **claims})["factor"]

    def save(self, body):
        return self.client.patch(SETTINGS, body, content_type="application/json")

    def test_mode_can_only_be_saved_after_two_separate_confirmations(self):
        self.assertEqual(self.save(ACR).status_code, 400)
        first = self.factor(age=9)
        self.assertEqual((first["accepted"], first["confirmations"]), (True, 1))
        self.assertIn("mfa_mode", self.save(ACR).json())
        self.assertEqual(self.factor(age=5)["confirmations"], 2)
        response = self.save(ACR)
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(OIDCConfig.get_or_create_default().mfa_mode, "provider_acr")
        # Unrelated changes need no new proof.
        session = self.client.session
        del session[oidc_trial.PROOF_KEY]
        session.save()
        self.assertEqual(self.save({"provider_name": "Neu"}).status_code, 200)
        self.assertEqual(self.save({"mfa_mode": "local"}).status_code, 200)

    def test_level_is_requested_through_the_server(self):
        params = self.start_trial(ACR)
        self.assertEqual(params["max_age"], "10")
        self.assertIn("gold", params["claims"])
        self.assertTrue(self.provider.pushed)

    def test_same_authentication_does_not_count_twice(self):
        now = int(time.time())
        self.factor(acr="gold", auth_time=now - 2)
        second = self.factor(acr="gold", auth_time=now - 2)
        self.assertEqual((second["problem"], second["confirmations"]), ("same_authentication", 1))
        self.assertEqual(self.save(ACR).status_code, 400)

    def test_a_trial_login_of_a_moment_ago_is_no_confirmation(self):
        now = int(time.time())
        self.trial(acr="gold", auth_time=now - 3)
        first = self.factor(acr="gold", auth_time=now - 3)
        self.assertEqual((first["problem"], first["confirmations"]), ("same_authentication", 0))
        self.assertNotIn(oidc_trial.PROOF_KEY, self.client.session)

    def test_weak_evidence_starts_over(self):
        for claims, problem in (
            ({"acr": "silver"}, "no_second_factor"),
            ({"acr": "unknown"}, "no_second_factor"),
            ({"acr": None}, "no_second_factor"),
            ({"acr": "gold", "auth_time": None}, "no_auth_time"),
            ({"acr": "gold", "auth_time": int(time.time()) - 3600}, "not_fresh"),
        ):
            session = self.client.session
            session.pop(oidc_trial.SEEN_KEY, None)
            session.save()
            self.assertEqual(self.factor(age=9)["confirmations"], 1)
            weak = self.factor(**claims)
            self.assertEqual((weak["accepted"], weak["problem"], weak["confirmations"]), (False, problem, 0))
            self.assertNotIn(oidc_trial.PROOF_KEY, self.client.session)

    def test_proof_counts_for_one_account_only(self):
        self.factor(age=9)
        self.assertEqual(self.factor(acr="gold", sub="another")["confirmations"], 1)

    def test_proof_covers_exactly_the_tested_settings_and_expires(self):
        self.factor(age=9)
        self.factor(age=5)
        swapped = [{"acr_value": "silver", "level": "aal2"}, {"acr_value": "gold", "level": "aal2"}]
        for change in (
            {"acr_mappings": swapped},
            {"step_up_acr": "silver", "acr_mappings": swapped},
            {"issuer_url": "https://other.example.test"},
            {"client_id": "other"},
            {"mfa_mode": "provider_amr"},
        ):
            self.assertEqual(self.save({**ACR, **change}).status_code, 400, change)
        session = self.client.session
        proof = session[oidc_trial.PROOF_KEY]
        session[oidc_trial.PROOF_KEY] = {**proof, "at": proof["at"] - oidc_trial.PROOF_SECONDS - 5}
        session.save()
        self.assertEqual(self.save(ACR).status_code, 400)
        session[oidc_trial.PROOF_KEY] = proof
        session.save()
        self.assertEqual(self.save(ACR).status_code, 200)
        # The provider behind an active delegation cannot be exchanged untested.
        self.assertEqual(self.save({"issuer_url": "https://other.example.test"}).status_code, 400)

    def test_amr_mode(self):
        now = int(time.time())
        self.assertEqual(self.factor(AMR, amr=["pwd"], auth_time=now - 9)["problem"], "no_second_factor")
        self.factor(AMR, amr=["pwd", "mfa"], auth_time=now - 5)
        self.factor(AMR, amr=["pwd", "mfa"], auth_time=now)
        self.assertEqual(self.save(AMR).status_code, 200)

    def test_plain_trial_gives_no_proof(self):
        self.assertNotIn("factor", self.trial(acr="gold", amr=["mfa"]))
        self.assertNotIn(oidc_trial.PROOF_KEY, self.client.session)

    @override_settings(OIDC_ALLOW_MFA_DELEGATION=False)
    def test_not_without_the_release_on_the_host(self):
        response = self.client.post(START, ACR, content_type="application/json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("jfctl", str(response.json()["mfa_mode"]))

    def test_refused_client_is_explained(self):
        self.provider.par_status = 401
        response = self.client.post(START, ACR, content_type="application/json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("Client Secret", response.json()["detail"])


class SetupStatusTests(TrialTestCase):
    def test_emergency_admin_needs_local_password_and_second_factor(self):
        # The SSO superuser of the base class never counts.
        MFADevice.objects.create(user=self.admin, secret="JBSWY3DPEHPK3PXP", confirmed_at="2026-01-01T00:00:00Z")
        self.assertFalse(self.client.get(STATUS).json()["emergency_admin"])
        root = User.objects.create_superuser("root", "root@example.test", "local-password")
        self.assertFalse(self.client.get(STATUS).json()["emergency_admin"])
        MFADevice.objects.create(user=root, secret="JBSWY3DPEHPK3PXP", confirmed_at="2026-01-01T00:00:00Z")
        self.assertEqual(self.client.get(STATUS).json(), {"emergency_admin": True, "superuser_from_claim": True})


class ProviderCheckTests(SimpleTestCase):
    good = {
        "issuer": ISSUER + "/",
        "authorization_endpoint": f"{ISSUER}/a",
        "token_endpoint": f"{ISSUER}/t",
        "jwks_uri": f"{ISSUER}/j",
        "id_token_signing_alg_values_supported": ["RS256"],
        "code_challenge_methods_supported": ["plain", "S256"],
        "backchannel_logout_supported": True,
        "acr_values_supported": ["aal1", "aal2"],
        "claims_parameter_supported": True,
        **PAR,
    }

    def failing(self, **change):
        checks = oidc_checks.provider_checks({**self.good, **change}, ISSUER)
        return {item["id"]: item["status"] for item in checks if item["status"] != "ok"}

    def test_statuses(self):
        self.assertEqual(self.failing(), {})
        self.assertEqual(self.failing(issuer="https://evil.example"), {"issuer": "error"})
        self.assertEqual(self.failing(token_endpoint="https://evil.example/t"), {"endpoints": "error"})
        self.assertEqual(self.failing(jwks_uri=None), {"endpoints": "error"})
        self.assertEqual(self.failing(id_token_signing_alg_values_supported=["HS256"]), {"signature": "error"})
        self.assertEqual(self.failing(code_challenge_methods_supported=None), {"pkce": "warning"})
        self.assertEqual(self.failing(backchannel_logout_supported="yes"), {"logout": "warning"})
        self.assertEqual(self.failing(claims_parameter_supported=False), {"levels": "optional"})
        self.assertEqual(self.failing(pushed_authorization_request_endpoint=None), {"par": "optional"})


class DiscoveryEndpointTests(TestCase):
    def test_result_contains_checks_and_unusable_addresses_are_explained(self):
        user = User.objects.create_superuser("root", "root@example.test", "x")
        self.client.force_login(user)
        session = self.client.session
        session[mfa.MFA_VERIFIED_KEY] = int(time.time())
        session.save()
        MFADevice.objects.create(user=user, secret="JBSWY3DPEHPK3PXP", confirmed_at="2026-01-01T00:00:00Z")
        url = SETTINGS + "test-discovery/"
        response = self.client.post(url, {"issuer_url": "http://idp.example.test"})
        self.assertEqual((response.status_code, response.json()["ok"]), (200, False))
        self.assertIn("HTTPS", response.json()["detail"])
        with patch("users.services.oidc_tokens.requests.get") as get:
            get.return_value.json.return_value = ["no", "object"]
            self.assertFalse(self.client.post(url, {"issuer_url": ISSUER}).json()["ok"])
            get.return_value.json.return_value = ProviderCheckTests.good
            body = self.client.post(url, {"issuer_url": ISSUER}).json()
        self.assertEqual(body["acr_values_supported"], ["aal1", "aal2"])
        self.assertEqual({item["status"] for item in body["checks"]}, {"ok"})
