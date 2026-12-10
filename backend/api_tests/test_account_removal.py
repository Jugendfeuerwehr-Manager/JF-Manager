"""Superusers delete unused accounts or anonymize referenced ones at once (#46)."""

from unittest.mock import patch

from django.conf import settings
from django.contrib.admin.models import ADDITION, LogEntry
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.contrib.sessions.models import Session
from django.core.cache import cache
from rest_framework.test import APIClient, APITestCase

from departments.models import Department, UserDepartmentRole
from members.models import Parent
from portal.models import AccountLink
from stocktaking.models import StockCount
from users import mfa
from users.models import MFADevice, PasskeyCredential
from users.services import account_removal

from .test_mfa_reset import PASSWORD, SECRET, give_factors, signed_in

User = get_user_model()


class AccountRemovalTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.now = mfa.time.time()
        for target in ("users.mfa.time.time", "users.session_views.time.time", "users.session_policy.time.time"):
            patcher = patch(target, side_effect=lambda: self.now)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.admin = User.objects.create_superuser(username="chef", password=PASSWORD)
        MFADevice.objects.create(user=self.admin, secret=SECRET, confirmed_at="2026-01-01T00:00:00Z")
        self.department = Department.objects.create(name="Abteilung Nord", code="nord")
        self.target = User.objects.create_user(
            username="ehemalig",
            password=PASSWORD,
            first_name="Max",
            last_name="Muster",
            email="max@example.invalid",
            phone="0123",
            street="Musterweg 1",
            city="Musterstadt",
            email_signature="<p>Max</p>",
            is_staff=True,
        )
        self.target.groups.add(Group.objects.create(name="Betreuer"))
        UserDepartmentRole.objects.create(user=self.target, department=self.department)
        give_factors(self.target)
        self.target_session = signed_in(self.target)
        self.client = self.login(self.admin)

    def login(self, user):
        client = APIClient(enforce_csrf_checks=True)
        client.get("/api/v1/auth/session/")
        client.credentials(HTTP_X_CSRFTOKEN=client.cookies[settings.CSRF_COOKIE_NAME].value)
        client.post("/api/v1/auth/session/login/", {"username": user.username, "password": PASSWORD}, format="json")
        response = client.post(
            "/api/v1/auth/session/mfa/", {"code": mfa.totp_at(SECRET, mfa.current_step())}, format="json"
        )
        assert response.data["authenticated"], response.data
        client.credentials(HTTP_X_CSRFTOKEN=client.cookies[settings.CSRF_COOKIE_NAME].value)
        return client

    def preview(self, user, client=None):
        return (client or self.client).get(f"/api/v1/admin/users/{user.pk}/removal/")

    def remove(self, user, client=None):
        return (client or self.client).post(f"/api/v1/admin/users/{user.pk}/remove/")

    def refer(self, user):
        """A stock count started by the account: a history that must not lose its author."""
        return StockCount.objects.create(title="Inventur", department=self.department, created_by=user)

    # allowed cases

    def test_unused_account_is_deleted_with_its_own_rows(self):
        preview = self.preview(self.target)
        self.assertEqual(preview.status_code, 200, preview.content)
        self.assertEqual(preview.data, {"mode": "delete", "blocker": None, "detail": None, "references": []})
        with self.assertLogs("security.accounts", level="WARNING") as logs:
            response = self.remove(self.target)
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.data, {"result": "deleted"})
        self.assertFalse(User.objects.filter(pk=self.target.pk).exists())
        self.assertFalse(UserDepartmentRole.objects.filter(user_id=self.target.pk).exists())
        self.assertFalse(PasskeyCredential.objects.filter(user_id=self.target.pk).exists())
        self.assertFalse(Session.objects.filter(pk=self.target_session).exists())
        self.assertIn(f"target={self.target.pk} actor={self.admin.pk} mode=delete", logs.output[0])
        self.assertNotIn("ehemalig", logs.output[0])

    def test_referenced_account_is_anonymized_and_keeps_the_history(self):
        count = self.refer(self.target)
        preview = self.preview(self.target)
        self.assertEqual(preview.data["mode"], "anonymize")
        self.assertEqual(preview.data["references"], [{"label": "Inventuren", "count": 1}])
        response = self.remove(self.target)
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.data, {"result": "anonymized"})
        user = User.objects.get(pk=self.target.pk)
        count.refresh_from_db()
        self.assertEqual(count.created_by_id, user.pk)
        self.assertEqual(user.username, f"removed-{user.pk}@account.invalid")
        self.assertEqual(user.get_full_name(), f"Ehemaliges Konto {user.pk}")
        personal = (user.email, user.phone, user.street, user.city, user.email_signature)
        self.assertEqual(personal, ("", "", "", "", ""))
        self.assertFalse(user.is_active or user.is_staff or user.is_superuser)
        self.assertFalse(user.has_usable_password())
        self.assertFalse(user.groups.exists())
        self.assertFalse(UserDepartmentRole.objects.filter(user=user).exists())
        self.assertFalse(mfa.has_mfa(user))
        self.assertFalse(Session.objects.filter(pk=self.target_session).exists())

    def test_anonymized_account_frees_username_and_email(self):
        self.refer(self.target)
        self.remove(self.target)
        again = User.objects.create_user(username="ehemalig", email="max@example.invalid")
        self.assertNotEqual(again.pk, self.target.pk)

    def test_admin_log_entries_count_as_history(self):
        LogEntry.objects.create(user=self.target, action_flag=ADDITION, object_repr="Fahrzeug")
        self.assertEqual(self.remove(self.target).data, {"result": "anonymized"})
        self.assertTrue(LogEntry.objects.filter(user_id=self.target.pk).exists())

    def test_superuser_may_remove_another_superuser(self):
        other = User.objects.create_superuser(username="notfall", password=PASSWORD)
        self.assertEqual(self.remove(other).data, {"result": "deleted"})

    def test_every_account_own_relation_exists(self):
        relations = {account_removal._key(relation) for relation in account_removal._relations()}
        self.assertLessEqual(account_removal.ACCOUNT_OWN, relations)

    # refused cases

    def test_anonymous_is_refused(self):
        client = APIClient()
        self.assertIn(self.preview(self.target, client).status_code, (401, 403))
        self.assertIn(self.remove(self.target, client).status_code, (401, 403))
        self.assertTrue(User.objects.filter(pk=self.target.pk).exists())

    def test_user_administrator_without_superuser_is_refused(self):
        manager = User.objects.create_user(username="verwaltung", password=PASSWORD, is_staff=True)
        for codename in ("view_customuser", "change_customuser", "delete_customuser"):
            manager.user_permissions.add(Permission.objects.get(codename=codename))
        MFADevice.objects.create(user=manager, secret=SECRET, confirmed_at="2026-01-01T00:00:00Z")
        self.now += 60  # next TOTP step for the second login
        client = self.login(manager)
        self.assertEqual(self.preview(self.target, client).status_code, 403)
        self.assertEqual(self.remove(self.target, client).status_code, 403)
        self.assertEqual(User.objects.get(pk=self.target.pk).username, "ehemalig")

    def test_removal_needs_step_up(self):
        self.now += 301
        response = self.remove(self.target)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["code"], "reauthentication_required")
        self.assertTrue(User.objects.filter(pk=self.target.pk, username="ehemalig").exists())

    def test_own_account_is_refused(self):
        self.assertEqual(self.preview(self.admin).data["blocker"], "self")
        response = self.remove(self.admin)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["code"], "self")
        self.assertTrue(User.objects.get(pk=self.admin.pk).is_active)

    def test_linked_portal_account_is_ended_at_the_person(self):
        portal = User.objects.create_user(username="eltern@example.invalid", account_kind="portal")
        AccountLink.objects.create(user=portal, parent=Parent.objects.create(name="Eva", lastname="Beispiel"))
        self.assertEqual(self.preview(portal).data["blocker"], "portal_link")
        response = self.remove(portal)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["code"], "portal_link")
        self.assertTrue(User.objects.filter(pk=portal.pk, is_active=True).exists())

    def test_deactivation_keeps_working_as_before(self):
        response = self.client.delete(f"/api/v1/admin/users/{self.target.pk}/")
        self.assertEqual(response.status_code, 204)
        user = User.objects.get(pk=self.target.pk)
        self.assertFalse(user.is_active)
        self.assertEqual(user.email, "max@example.invalid")
