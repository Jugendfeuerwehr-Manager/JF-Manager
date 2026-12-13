"""Entries shown to parents ("Elternrückmeldungen", issue #58). Fictional data."""

from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.db import connection
from django.test import TestCase, override_settings
from django.utils import timezone
from dynamic_preferences.registries import global_preferences_registry
from rest_framework.test import APITestCase

from departments.models import Department, UserDepartmentRole
from members.models import Event, EventType, ExportAudit, Member, Parent
from notifications.models import EmailDelivery, InboxRecipient, NotificationPreference
from portal.models import AccountLink
from servicebook.models import Service
from users import mfa

User = get_user_model()
ENTRY_RIGHTS = ("view_event", "add_event", "change_event", "delete_event", "view_member")
NOTE = "<p><strong>Super Tag!</strong> Lena hat den Kreuzknoten geschafft.</p>"


def role(user, department, *codenames):
    group = Group.objects.create(name=f"{user.username}-{department.code}-{len(codenames)}")
    group.permissions.add(*Permission.objects.filter(content_type__app_label="members", codename__in=codenames))
    UserDepartmentRole.objects.create(user=user, department=department).groups.add(group)


def raw_columns(event_id):
    with connection.cursor() as cursor:
        cursor.execute("SELECT notes, notes_encrypted FROM members_event WHERE id = %s", [event_id])
        return cursor.fetchone()


class ParentNoteBase(APITestCase):
    def setUp(self):
        self.mitte = Department.objects.create(name="Mitte", code="pn-mitte")
        self.nord = Department.objects.create(name="Nord", code="pn-nord")
        self.child = Member.objects.create(
            name="Lena", lastname="Weber", birthday=date.today() - timedelta(days=11 * 365)
        )
        self.child.departments.add(self.mitte)
        self.feedback = EventType.objects.create(name="Rückmeldung Eltern", department=self.mitte, parent_visible=True)
        self.internal = EventType.objects.create(name="Interner Vermerk", department=self.mitte)
        start = timezone.now() - timedelta(hours=3)
        self.service = Service.objects.create(
            start=start, end=start + timedelta(hours=2), department=self.mitte, topic="Knoten und Stiche"
        )
        self.parent = Parent.objects.create(name="Maria", lastname="Weber", email="maria@example.invalid")
        self.parent.children.add(self.child)
        self.parent_user = User.objects.create_user(
            "maria@example.invalid", email="maria@example.invalid", password="x", account_kind="portal"
        )
        AccountLink.objects.create(user=self.parent_user, parent=self.parent, status=AccountLink.Status.CONFIRMED)

    def staff(self, name, department=None, *, notes=True):
        user = User.objects.create_user(name, password="x", first_name=name.title())
        role(user, department or self.mitte, *ENTRY_RIGHTS, *(("manage_parent_notes",) if notes else ()))
        return user

    def create(self, user, **data):
        payload = {
            "member": self.child.pk,
            "type_id": self.feedback.pk,
            "datetime": str(date.today()),
            "notes": NOTE,
            "service": self.service.pk,
            **data,
        }
        self.client.force_authenticate(user)
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post("/api/v1/events/", payload, format="json")


@override_settings(MFA_REQUIRED_FOR_MEMBER_DATA=False)
class StaffSideTests(ParentNoteBase):
    def test_anonymous_gets_nothing(self):
        self.assertIn(self.client.get("/api/v1/events/").status_code, (401, 403))
        self.assertIn(self.client.post("/api/v1/events/", {}, format="json").status_code, (401, 403))

    def test_entry_rights_alone_cannot_create_or_see_parent_entries(self):
        without = self.staff("ohne", notes=False)
        self.assertEqual(self.create(without).status_code, 403)
        # The type's default would show it to parents, so even omitting the flag is refused.
        self.assertEqual(self.create(without, parent_visible=None).status_code, 400)
        self.assertEqual(self.create(without, parent_visible=False).status_code, 201)

        writer = self.staff("anna")
        created = self.create(writer).json()
        self.client.force_authenticate(without)
        ids = [row["id"] for row in self.client.get("/api/v1/events/").json()["results"]]
        self.assertNotIn(created["id"], ids)
        self.assertEqual(self.client.get(f"/api/v1/events/{created['id']}/").status_code, 404)
        self.assertEqual(self.client.get(f"/api/v1/events/{created['id']}/text/").status_code, 404)
        self.assertEqual(self.client.delete(f"/api/v1/events/{created['id']}/").status_code, 404)

    def test_foreign_department_cannot_reach_the_entry(self):
        created = self.create(self.staff("anna")).json()
        foreign = self.staff("nord", self.nord)
        self.client.force_authenticate(foreign)
        self.assertEqual(self.client.get(f"/api/v1/events/{created['id']}/text/").status_code, 404)
        self.assertEqual(self.create(foreign).status_code, 400)  # no entry rights for this member

    def test_right_holder_creates_entry_that_is_concealed_encrypted_and_announced(self):
        writer = self.staff("anna")
        response = self.create(writer)
        self.assertEqual(response.status_code, 201, response.content)
        data = response.json()
        self.assertTrue(data["parent_visible"])  # default of the type
        self.assertTrue(data["concealed"])
        self.assertIsNone(data["notes"])
        self.assertTrue(data["has_text"])
        self.assertIn("Knoten und Stiche", data["service_label"])
        self.assertIsNotNone(data["published_at"])

        plain, encrypted = raw_columns(data["id"])
        self.assertEqual(plain, "")
        self.assertNotIn("Kreuzknoten", encrypted)
        self.assertEqual(Event.objects.get(pk=data["id"]).text, NOTE)
        self.assertTrue(ExportAudit.objects.filter(action="parent_note_change", object_id=self.child.pk).exists())

        # Parents: inbox, mail and push without the text.
        recipient = InboxRecipient.objects.get(user=self.parent_user)
        self.assertEqual(recipient.item.title, "Neue Rückmeldung zu Lena")
        mail = EmailDelivery.objects.get(user=self.parent_user, kind="parent_note")
        self.assertNotIn("Kreuzknoten", str(mail.context))
        self.assertEqual(mail.context["note"]["topic"], "Knoten und Stiche")

    def test_reading_the_text_needs_a_fresh_confirmation_and_is_logged(self):
        created = self.create(self.staff("anna")).json()
        reader = self.staff("ben")
        self.client.force_authenticate(None)
        self.client.force_login(reader)
        session = self.client.session
        session[mfa.REAUTH_KEY] = 0
        session.save()
        stale = self.client.get(f"/api/v1/events/{created['id']}/text/")
        self.assertEqual(stale.status_code, 403)
        self.assertEqual(stale.json()["code"], "reauthentication_required")
        self.assertFalse(ExportAudit.objects.filter(action="parent_note_view").exists())

        self.client.force_authenticate(reader)
        response = self.client.get(f"/api/v1/events/{created['id']}/text/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["notes"], NOTE)
        self.assertEqual(response["Cache-Control"], "private, no-store")
        log = ExportAudit.objects.get(action="parent_note_view")
        self.assertEqual((log.actor_id, log.object_id), (reader.pk, self.child.pk))

    def test_edit_does_not_notify_again_and_delete_is_logged(self):
        writer = self.staff("anna")
        created = self.create(writer).json()
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.patch(
                f"/api/v1/events/{created['id']}/", {"notes": "<p>Korrigiert</p>"}, format="json"
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Event.objects.get(pk=created["id"]).text, "<p>Korrigiert</p>")
        self.assertEqual(EmailDelivery.objects.filter(kind="parent_note").count(), 1)
        self.assertEqual(self.client.delete(f"/api/v1/events/{created['id']}/").status_code, 204)
        self.assertTrue(ExportAudit.objects.filter(action="parent_note_delete").exists())

    def test_internal_entry_shown_to_parents_later_notifies_once(self):
        writer = self.staff("anna")
        created = self.create(writer, type_id=self.internal.pk).json()
        self.assertFalse(created["parent_visible"])
        self.assertFalse(EmailDelivery.objects.exists())
        with self.captureOnCommitCallbacks(execute=True):
            self.client.patch(f"/api/v1/events/{created['id']}/", {"parent_visible": True}, format="json")
        self.assertEqual(EmailDelivery.objects.filter(kind="parent_note").count(), 1)

    def test_switched_off_kind_sends_no_mail(self):
        NotificationPreference.objects.create(user=self.parent_user, kind="parent_note", email=False, push=False)
        self.create(self.staff("anna"))
        self.assertFalse(EmailDelivery.objects.exists())
        self.assertTrue(InboxRecipient.objects.filter(user=self.parent_user).exists())  # inbox stays

    def test_images_and_scripts_are_removed(self):
        writer = self.staff("anna")
        created = self.create(
            writer, notes='<p>Hallo<img src="https://example.invalid/x.png"><script>alert(1)</script></p>'
        ).json()
        self.assertEqual(Event.objects.get(pk=created["id"]).text, "<p>Hallo</p>")

    def test_service_of_another_department_is_refused(self):
        start = timezone.now()
        foreign = Service.objects.create(start=start, end=start, department=self.nord, topic="Nord")
        self.assertEqual(self.create(self.staff("anna"), service=foreign.pk).status_code, 400)

    def test_only_right_holders_mark_a_type_for_parents(self):
        without = self.staff("ohne", notes=False)
        group = without.department_roles.get().groups.get()
        group.permissions.add(*Permission.objects.filter(codename__in=("view_eventtype", "change_eventtype")))
        self.client.force_authenticate(without)
        url = f"/api/v1/event-types/{self.internal.pk}/"
        self.assertEqual(self.client.patch(url, {"parent_visible": True}, format="json").status_code, 403)
        self.assertEqual(self.client.patch(url, {"name": "Vermerk"}, format="json").status_code, 200)

    def test_capability_flags(self):
        self.client.force_authenticate(self.staff("anna"))
        self.assertTrue(self.client.get(f"/api/v1/members/{self.child.pk}/").json()["can_manage_parent_notes"])
        self.client.force_authenticate(self.staff("ohne", notes=False))
        self.assertFalse(self.client.get(f"/api/v1/members/{self.child.pk}/").json()["can_manage_parent_notes"])


class PortalSideTests(ParentNoteBase):
    def test_parent_reads_visible_entries_of_own_child_only(self):
        writer = self.staff("anna")
        self.create(writer)
        self.create(writer, type_id=self.internal.pk, notes="<p>Nur intern</p>")
        self.client.force_authenticate(self.parent_user)
        response = self.client.get(f"/api/v1/portal/feedback/?member={self.child.pk}")
        self.assertEqual(response.status_code, 200)
        rows = response.json()["results"]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["text"], NOTE)
        self.assertEqual(rows[0]["service"]["topic"], "Knoten und Stiche")
        self.assertEqual(rows[0]["author"], "Anna")
        self.assertFalse(rows[0]["edited"])

        stranger = Member.objects.create(name="Fremd")
        self.assertEqual(self.client.get(f"/api/v1/portal/feedback/?member={stranger.pk}").status_code, 404)

    def test_staff_accounts_and_anonymous_cannot_use_the_portal_endpoint(self):
        self.assertIn(self.client.get(f"/api/v1/portal/feedback/?member={self.child.pk}").status_code, (401, 403))
        self.client.force_authenticate(self.staff("anna"))
        self.assertEqual(self.client.get(f"/api/v1/portal/feedback/?member={self.child.pk}").status_code, 403)


class EncryptionSettingTests(TestCase):
    def setUp(self):
        self.member = Member.objects.create(name="Ida")
        self.prefs = global_preferences_registry.manager()

    def test_internal_texts_follow_the_setting_and_parent_texts_stay_encrypted(self):
        from members.services.parent_notes import reroute_internal_notes

        internal = Event.objects.create(member=self.member, datetime=date.today(), notes="Kommt nur jede 2. Woche")
        shown = Event.objects.create(member=self.member, datetime=date.today(), notes="Toll", parent_visible=True)
        self.assertEqual(raw_columns(internal.pk)[0], "")  # default: encrypted

        self.prefs["privacy__encrypt_entry_notes"] = False
        self.assertEqual(reroute_internal_notes(), 1)
        self.assertEqual(raw_columns(internal.pk)[0], "Kommt nur jede 2. Woche")
        self.assertEqual(raw_columns(shown.pk)[0], "")
        self.assertEqual(Event.objects.get(pk=shown.pk).text, "Toll")

        self.prefs["privacy__encrypt_entry_notes"] = True
        self.assertEqual(reroute_internal_notes(), 1)
        self.assertEqual(raw_columns(internal.pk)[0], "")
        self.assertEqual(Event.objects.get(pk=internal.pk).text, "Kommt nur jede 2. Woche")


@override_settings(MFA_REQUIRED_FOR_MEMBER_DATA=False)
class EncryptionSettingApiTests(APITestCase):
    def test_saving_the_setting_queues_the_conversion(self):
        from unittest import mock

        admin = User.objects.create_superuser("root", password="x")
        self.client.force_authenticate(admin)
        with mock.patch("members.tasks.reroute_event_notes_job.delay") as job:
            with self.captureOnCommitCallbacks(execute=True):
                response = self.client.patch("/api/v1/settings/privacy/", {"encrypt_entry_notes": False}, format="json")
            self.assertEqual(response.status_code, 200, response.content)
            self.assertFalse(response.json()["encrypt_entry_notes"])
            job.assert_called_once()
            with self.captureOnCommitCallbacks(execute=True):
                self.client.patch("/api/v1/settings/privacy/", {"encrypt_entry_notes": False}, format="json")
            job.assert_called_once()  # unchanged: nothing to convert
