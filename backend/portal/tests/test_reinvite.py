"""An ended or deleted parent account releases its e-mail and username for a new invitation."""

from django.contrib.auth.models import Permission
from django.core import mail

from members.models import Parent
from portal.lifecycle import released_username
from portal.models import AccountLink
from users.models import UserSession

from .test_invitations import STRONG, InvitationTestBase, User, token_from_mail


class ReinviteTests(InvitationTestBase):
    EMAIL = "eva@example.invalid"

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.inviters.permissions.add(
            Permission.objects.get(codename="delete_parent"), Permission.objects.get(codename="view_parent")
        )

    def accept(self, token):
        data = {"token": token, "password": STRONG, "password_confirm": STRONG, "privacy_accepted": True}
        return self.client_class().post("/api/v1/portal/invitations/accept/", data, content_type="application/json")

    def invite_and_accept(self, parent):
        mail.outbox.clear()
        invited = self.invite_parent(parent)
        self.assertEqual(invited.status_code, 201, invited.content)
        accepted = self.accept(token_from_mail(mail.outbox[0]))
        self.assertEqual(accepted.status_code, 201, accepted.content)
        return User.objects.get(username__iexact=self.EMAIL)

    def assert_released(self, account):
        account.refresh_from_db()
        self.assertFalse(account.is_active)
        self.assertEqual(account.username, released_username(account))
        self.assertEqual(account.email, "")
        self.assertFalse(account.has_usable_password())
        self.assertFalse(UserSession.objects.filter(user=account).exists())

    def test_deleted_parent_can_be_created_and_invited_again(self):
        first = self.invite_and_accept(self.parent)
        self.client_class().force_login(first)
        response = self.client.delete(f"/api/v1/parents/{self.parent.pk}/")
        self.assertEqual(response.status_code, 204, response.content)
        self.assert_released(first)

        again = Parent.objects.create(name="Eva", lastname="Beispiel", email=self.EMAIL)
        again.children.add(self.child)
        second = self.invite_and_accept(again)
        self.assertNotEqual(first.pk, second.pk)
        self.assertEqual(AccountLink.objects.get(user=second).parent, again)

    def test_ended_access_can_be_invited_again(self):
        first = self.invite_and_accept(self.parent)
        response = self.client.post("/api/v1/portal/access/end/", {"parent": self.parent.pk}, format="json")
        self.assertEqual(response.status_code, 200, response.content)
        self.assert_released(first)
        self.assertNotEqual(self.invite_and_accept(self.parent).pk, first.pk)

    def test_accounts_ended_before_the_fix_are_released_on_invitation(self):
        stale = User.objects.create_user(self.EMAIL, email=self.EMAIL, account_kind="portal", is_active=False)
        self.invite_and_accept(self.parent)
        self.assert_released(stale)

    def test_suspended_account_keeps_its_address(self):
        first = self.invite_and_accept(self.parent)
        User.objects.filter(pk=first.pk).update(is_active=False)  # suspended: the link stays
        other = Parent.objects.create(name="Eva", lastname="Zweit", email=self.EMAIL)
        other.children.add(self.child)
        self.assertEqual(self.invite_parent(other).json()["code"], "account_exists")
        first.refresh_from_db()
        self.assertEqual(first.username, self.EMAIL)

    def test_staff_account_with_the_address_is_never_released(self):
        staff = User.objects.create_user("eva.staff", email=self.EMAIL, is_active=False)
        self.assertEqual(self.invite_parent().json()["code"], "account_exists")
        staff.refresh_from_db()
        self.assertEqual((staff.username, staff.email), ("eva.staff", self.EMAIL))

    def test_deleting_needs_the_right_and_the_department(self):
        self.invite_and_accept(self.parent)
        anonymous = self.client_class()
        self.assertIn(anonymous.delete(f"/api/v1/parents/{self.parent.pk}/").status_code, {401, 403})
        self.client.force_authenticate(self.staff_in(self.nord, "leitung.nord"))
        self.assertIn(self.client.delete(f"/api/v1/parents/{self.parent.pk}/").status_code, {403, 404})
        self.assertEqual(User.objects.get(username=self.EMAIL).is_active, True)
