"""NOTIF-03: push names the service and its time, opens it, and never contains a person's name."""

import json
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone
from dynamic_preferences.registries import global_preferences_registry

from departments.models import Department, UserDepartmentRole
from members.models import Member
from notifications.inbox import notify
from notifications.models import InboxItem, PushDelivery, PushSubscription
from notifications.services import deliver_pending, enqueue_event
from participation import service
from participation.signals import response_requested, session_changed, session_published
from participation.tests.helpers import berlin, configure, future_day, make_session
from portal.models import AccountLink
from servicebook.models import Service

User = get_user_model()


@override_settings(
    WEB_PUSH_PUBLIC_KEY="public",
    WEB_PUSH_PRIVATE_KEY="private",
    WEB_PUSH_SUBJECT="mailto:test@example.org",
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
)
class PushTextTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.dept = Department.objects.create(name="Mitte")
        planners = Group.objects.create(name="Planung")
        planners.permissions.add(
            Permission.objects.get(codename="can_manage_training"), Permission.objects.get(codename="view_service")
        )
        self.leader = User.objects.create_user("leitung", email="l@example.invalid", password="x")
        UserDepartmentRole.objects.create(user=self.leader, department=self.dept).groups.add(planners)
        self.member = Member.objects.create(name="Annegret", lastname="Mustermann")
        self.member.departments.add(self.dept)
        self.portal = User.objects.create_user("p@example.invalid", password="x", account_kind="portal")
        AccountLink.objects.create(user=self.portal, member=self.member, status="confirmed")
        for user in (self.leader, self.portal):
            PushSubscription.objects.create(
                user=user, endpoint=f"https://fcm.googleapis.com/fcm/send/{user.pk}", p256dh="x", auth="y"
            )
        self.day = future_day(10)
        with self.captureOnCommitCallbacks(execute=True):
            self.session = make_session(self.dept, day=self.day, title="Dienstabend", created_by=self.leader)
        PushDelivery.objects.all().delete()

    def when(self):
        return f"{self.day:%d.%m.}, 18:00 Uhr"

    def sent(self):
        with patch("pywebpush.webpush") as send, patch("notifications.services.validate_endpoint"):
            deliver_pending()
        self.calls = [call.kwargs for call in send.call_args_list]
        return [json.loads(call["data"]) for call in self.calls]

    def test_portal_texts_name_service_and_time_but_no_person(self):
        configure(self.session, mode="opt_in", portal_visible=True)
        session_published.send(sender=None, session=self.session)
        response_requested.send(sender=None, session=self.session, member_ids=[self.member.pk])
        session_changed.send(
            sender=None,
            session=self.session,
            kind="cancelled",
            old={"date": self.day},
            new={},
            member_ids=[self.member.pk],
        )
        payloads = self.sent()
        self.assertEqual(
            {p["body"].split(":")[0] for p in payloads}, {"Neuer Termin", "Bitte um Rückmeldung", "Abgesagt"}
        )
        for payload in payloads:
            self.assertIn("Dienstabend · ", payload["body"])
            self.assertIn(self.when(), payload["body"])
            self.assertNotIn("Annegret", json.dumps(payload))
            self.assertEqual(payload["url"], f"/portal/termine/{self.session.pk}")

    def test_staff_texts_name_no_person(self):
        configure(self.session, mode="opt_in")
        with self.captureOnCommitCallbacks(execute=True):
            service.set_registration(self.session.pk, self.member.pk, "registered", actor=None, source="staff")
            service.set_registration(self.session.pk, self.member.pk, "cancelled", actor=None, source="staff")
        payloads = [p for p in self.sent() if p["url"].startswith("/training")]
        self.assertTrue(payloads)
        for payload in payloads:
            self.assertRegex(payload["body"], r"^(\d An|\d Ab)meldung")
            self.assertNotIn("Annegret", json.dumps(payload))
            self.assertNotIn("Mustermann", json.dumps(payload))

    def test_service_opens_the_service_itself(self):
        start = timezone.localtime().replace(hour=19, minute=0) + timedelta(days=3)
        entry = Service.objects.create(
            start=start, end=start + timedelta(hours=2), topic="Funkübung", department=self.dept
        )
        PushDelivery.objects.all().delete()
        enqueue_event("services", entry.pk)
        payload = next(p for p in self.sent() if p["url"] == f"/servicebook/{entry.pk}")
        self.assertIn(f"Funkübung · {['Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa', 'So'][start.weekday()]}", payload["body"])
        self.assertIn("19:00 Uhr", payload["body"])

    def test_title_can_be_left_out(self):
        global_preferences_registry.manager()["service__push_show_title"] = False
        configure(self.session, mode="opt_in", portal_visible=True)
        session_published.send(sender=None, session=self.session)
        start = berlin(self.day.year, self.day.month, self.day.day, 18)
        entry = Service.objects.create(
            start=start, end=start + timedelta(hours=2), topic="Dienstabend", department=self.dept
        )
        enqueue_event("services", entry.pk)
        payloads = self.sent()
        self.assertGreaterEqual(len(payloads), 2)
        for payload in payloads:
            self.assertNotIn("Dienstabend", payload["body"])
            self.assertIn(self.when(), payload["body"])

    def test_bundled_entry_pushes_the_latest_text(self):
        for count in (1, 2):
            item = notify(
                kind="reg_received",
                category=InboxItem.Category.REGISTRATIONS,
                title=f"{count} für Annegret",
                push_text=f"Stand {count}",
                recipients=[self.leader],
                group_key="bundle",
            )
        self.assertEqual((item.count, item.push_text), (2, "Stand 2"))

    def test_entry_without_push_text_stays_general_and_reminders_live_longer(self):
        subscription = PushSubscription.objects.get(user=self.leader)
        plain = notify(kind="x", category="requests", title="Annegret", recipients=[self.leader])
        soon = notify(
            kind="y",
            category="requests",
            title="Annegret",
            push_text="Kurz",
            push_expires_at=timezone.now() + timedelta(hours=5),
            recipients=[self.leader],
        )
        for item in (plain, soon):
            PushDelivery.objects.create(subscription=subscription, kind="requests", object_id=item.pk)
        first, second = self.sent()
        self.assertEqual(first["body"], "Es gibt einen neuen Antrag zur Prüfung.")
        self.assertEqual(second["body"], "Kurz")
        self.assertEqual(self.calls[0]["ttl"], 3600)
        self.assertAlmostEqual(self.calls[1]["ttl"], 5 * 3600, delta=30)
