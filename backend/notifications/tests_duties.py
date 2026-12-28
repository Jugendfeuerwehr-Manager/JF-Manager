"""PART-05.4 and NOTIF-04: notices to staff about their own services, quick actions and reminders."""

import json
from datetime import time, timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone

from notifications import actions, reminders
from notifications.dispatch import deliver_emails
from notifications.inbox import may_see
from notifications.models import (
    EmailDelivery,
    InboxItem,
    InboxRecipient,
    NotificationPreference,
    PushDelivery,
    PushSubscription,
    ReminderDispatch,
)
from notifications.reminders import due_times, run_due_reminders
from notifications.services import deliver_pending, enqueue_event
from participation.audience import set_restricted
from participation.models import ParticipationDefaults, SessionParticipation, StaffResponse
from participation.service import HARD_DEFAULTS, set_registration
from participation.staff_responses import set_staff_response
from participation.tests.helpers import berlin, configure, make_member, make_session
from participation.tests.staff_helpers import StaffWorld, link_member
from portal.models import AccountLink
from servicebook.models import Service
from training.models import TrainingSession
from training.workflow import sync_linked_service

User = get_user_model()
NOW = berlin(2030, 3, 1, 12)
DAY = berlin(2030, 3, 13).date()  # Wednesday


@override_settings(
    WEB_PUSH_PUBLIC_KEY="public",
    WEB_PUSH_PRIVATE_KEY="private",
    WEB_PUSH_SUBJECT="mailto:test@example.org",
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
)
class DutyCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        StaffWorld.build(cls)
        for user in (cls.planner, cls.anna, cls.bert, cls.reader):
            PushSubscription.objects.create(
                user=user, endpoint=f"https://fcm.googleapis.com/fcm/send/{user.pk}", p256dh="x", auth="y"
            )

    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)

    def at(self, moment):
        """Fixed clock for everything that asks ``timezone.now``."""
        patcher = patch("django.utils.timezone.now", return_value=moment)
        patcher.start()
        self.addCleanup(patcher.stop)
        return moment

    def commit(self):
        return self.captureOnCommitCallbacks(execute=True)

    def publish(self, **config):
        """A draft with its configuration, then published like the planner does it."""
        with self.commit():
            session = make_session(
                self.dept,
                day=DAY,
                start=time(19),
                end=time(21),
                title="Dienstabend",
                status="draft",
                created_by=self.planner,
            )
            configure(session, **{"staff_request": True, **config})
        with self.commit():
            session.status = "published"
            session.save()
        return session

    def mails(self, kind=None):
        rows = EmailDelivery.objects.all()
        return sorted((row.kind, row.user.username) for row in rows if kind in (None, row.kind))

    def pushes(self):
        with patch("pywebpush.webpush") as send, patch("notifications.services.validate_endpoint"):
            deliver_pending()
        return [json.loads(call.kwargs["data"]) for call in send.call_args_list]

    def forget(self):
        EmailDelivery.objects.all().delete()
        PushDelivery.objects.all().delete()


class NoticeTests(DutyCase):
    def setUp(self):
        super().setUp()
        self.at(NOW)

    def test_invitation_is_listed_in_the_inbox_of_the_department(self):
        self.publish()
        self.client.force_login(self.anna)
        for department, expected in ((self.dept, 1), (self.other_dept, 0)):
            data = self.client.get("/api/v1/notifications/inbox/", {"department": department.pk}).json()
            self.assertEqual(len([row for row in data["results"] if "Dienstabend" in row["title"]]), expected)

    def test_publishing_asks_the_circle_even_if_the_portal_does_not_show_the_service(self):
        session = self.publish(portal_visible=False)
        self.assertEqual(self.mails(), [("staff_invited", "anna"), ("staff_invited", "bert")])
        entry = InboxItem.objects.get(recipients__user=self.anna, kind="staff_invited")
        self.assertEqual(entry.link, f"/ich/dienste/{session.pk}")
        self.assertEqual(entry.push_text, "Bist du dabei?: Dienstabend · Mi 13.03., 19:00 Uhr".replace("?:", "?"))
        self.assertEqual({p["url"] for p in self.pushes()}, {entry.link})

    def test_nothing_is_sent_when_staff_are_not_asked(self):
        self.publish(staff_request=False)
        self.publish(staff_request=None)
        self.assertEqual(self.mails("staff_invited"), [])

    def test_one_push_per_new_service(self):
        session = self.publish()
        sync_linked_service(session)
        self.forget()
        entry = Service.objects.get(training_session=session)
        enqueue_event("services", entry.pk, asked_are_told=True)
        told = set(PushDelivery.objects.filter(kind="services").values_list("subscription__user__username", flat=True))
        self.assertEqual(told, {"leser"})
        # Whoever switched the invitation off still hears of the new service.
        NotificationPreference.objects.create(user=self.anna, kind="staff_invited", push=False)
        enqueue_event("services", entry.pk, asked_are_told=True)
        told = set(PushDelivery.objects.filter(kind="services").values_list("subscription__user__username", flat=True))
        self.assertEqual(told, {"leser", "anna"})

    def test_member_with_a_staff_account_is_not_invited_twice(self):
        link_member(self.anna, self.dept)
        self.publish(portal_visible=True)
        self.assertEqual(self.mails(), [("staff_invited", "anna"), ("staff_invited", "bert")])

    def test_moving_and_cancelling(self):
        session = self.publish()
        with self.commit():
            set_staff_response(session.pk, self.anna.pk, "yes", actor=self.anna)
            set_staff_response(session.pk, self.bert.pk, "no", actor=self.bert)
        self.forget()
        with self.commit():
            session.start_time = time(18)
            session.save()
        self.assertEqual(self.mails("staff_changed"), [("staff_changed", "anna"), ("staff_changed", "bert")])
        texts = {m.to[0]: m.body for m in self.deliver()}
        self.assertIn("Deine Zusage bleibt bestehen", texts["anna@example.invalid"])
        self.assertIn("Du hattest abgesagt", texts["bert@example.invalid"])
        self.forget()
        with self.commit():
            session.status = "cancelled"
            session.save()
        self.assertEqual(self.mails("staff_changed"), [("staff_changed", "anna")])
        item = InboxItem.objects.get(recipients__user=self.anna, object_id=session.pk, link__startswith="/ich")
        self.assertEqual((item.title[:8], item.count), ("Abgesagt", 1))

    def deliver(self):
        mail.outbox.clear()
        deliver_emails(now=timezone.now() + timedelta(minutes=10))
        return mail.outbox

    def test_planners_read_the_chosen_reason_but_never_the_free_text(self):
        session = self.publish()
        self.forget()
        with self.commit():
            set_staff_response(session.pk, self.anna.pk, "yes", actor=self.anna)
        self.assertEqual(self.mails(), [])  # an agreement is only shown in the inbox
        item = InboxItem.objects.get(kind="staff_response")
        self.assertIn("1 zugesagt, 0 abgesagt, 1 offen", item.title)
        with self.commit():
            set_staff_response(
                session.pk, self.bert.pk, "no", actor=self.bert, reason_category="krankheit", reason_note="Grippe"
            )
        self.assertEqual(self.mails(), [("staff_response", "planung")])
        self.assertNotIn("Grippe", json.dumps(EmailDelivery.objects.get().context))
        (push,) = self.pushes()
        self.assertIn("Absage im Betreuungsteam: Dienstabend", push["body"])
        self.assertNotIn("bert", push["body"].lower())
        self.assertNotIn("krankheit", push["body"].lower())
        self.assertEqual(InboxItem.objects.filter(kind="staff_response").count(), 1)
        (sent,) = self.deliver()
        self.assertIn("1 zugesagt, 1 abgesagt, 0 offen", sent.body)
        self.assertIn("Grund: Krankheit", sent.body)
        self.assertNotIn("Grippe", sent.body + sent.alternatives[0][0])

    def test_reason_is_left_out_without_a_choice_or_the_right_to_read_it(self):
        session = self.publish()
        self.forget()
        with self.commit():
            set_staff_response(session.pk, self.bert.pk, "no", actor=self.bert)
        self.assertNotIn("Grund", self.deliver()[0].body)
        with self.commit():
            set_staff_response(session.pk, self.bert.pk, "yes", actor=self.bert)
        self.forget()
        # Leads a service without the planning right: hears of it, but may not read reasons (D4).
        with patch("participation.staff_views.can_read_notes", return_value=False), self.commit():
            set_staff_response(session.pk, self.bert.pk, "no", actor=self.bert, reason_category="krankheit")
        (sent,) = self.deliver()
        self.assertIn("Absage", sent.subject)
        self.assertNotIn("Krankheit", sent.body)

    def test_answering_marks_the_invitation_read(self):
        session = self.publish()
        rows = InboxRecipient.objects.filter(user=self.anna, item__kind="staff_invited", read_at__isnull=True)
        self.assertEqual(rows.count(), 1)
        with self.commit():
            set_staff_response(session.pk, self.anna.pk, "yes", actor=self.anna)
        self.assertEqual(rows.count(), 0)

    def test_entry_of_a_hidden_service_disappears_with_the_selection(self):
        session = self.publish()
        item = InboxItem.objects.get(recipients__user=self.anna, kind="staff_invited")
        config = SessionParticipation.objects.get(session=session)
        set_restricted(session, True)
        self.assertTrue(may_see(self.anna, item))
        config.staff_users.set([self.bert])
        self.assertFalse(may_see(User.objects.get(pk=self.anna.pk), item))

    def test_series_arrives_as_one_mail(self):
        import uuid

        series = uuid.uuid4()
        with self.commit():
            for week in range(3):
                session = make_session(
                    self.dept, day=DAY + timedelta(weeks=week), title="Reihe", status="draft", series_uuid=series
                )
                configure(session, staff_request=True)
                session.status = "published"
                session.save()
        self.assertEqual([m.to[0] for m in self.deliver()], ["anna@example.invalid", "bert@example.invalid"])
        self.assertIn("20.03.2030", mail.outbox[0].body)


class QuickActionTests(DutyCase):
    def setUp(self):
        super().setUp()
        self.at(NOW)
        self.session = self.publish()

    def token(self, user, action):
        return actions.make_link_token(user, action, {"s": self.session.pk})

    def test_confirm_and_decline(self):
        token = self.token(self.anna, "staff_confirm")
        self.assertEqual(actions.resolve(self.anna, token)["state"], actions.READY)
        self.assertFalse(StaffResponse.objects.exists())  # opening the link changes nothing
        self.assertEqual(actions.execute(self.anna, token)["state"], actions.DONE)
        self.assertEqual(StaffResponse.objects.get().state, "yes")
        decline = self.token(self.anna, "staff_decline")
        self.assertTrue(actions.resolve(self.anna, decline)["payload_fields"][0]["optional"])
        actions.execute(self.anna, decline, {"reason_category": "urlaub"})
        response = StaffResponse.objects.get()
        self.assertEqual((response.state, response.reason_category), ("no", "urlaub"))

    def test_required_reason(self):
        ParticipationDefaults.objects.create(department=self.dept, decline_reason_required=True)
        decline = self.token(self.anna, "staff_decline")
        self.assertFalse(actions.resolve(self.anna, decline)["payload_fields"][0]["optional"])
        self.assertNotEqual(actions.execute(self.anna, decline)["state"], actions.DONE)
        self.assertFalse(StaffResponse.objects.exists())

    def test_link_ends_with_the_selection_and_belongs_to_one_account(self):
        token = self.token(self.anna, "staff_confirm")
        with self.assertRaises(actions.WrongAccount):
            actions.execute(self.bert, token)
        SessionParticipation.objects.get(session=self.session).staff_users.set([self.bert])
        with self.assertRaises(actions.Gone):
            actions.execute(self.anna, token)
        self.assertFalse(StaffResponse.objects.exists())


class DueTimeTests(TestCase):
    def test_hours_before_the_anchor(self):
        self.assertEqual(
            due_times(berlin(2030, 3, 13, 19), [24, 2], HARD_DEFAULTS),
            [berlin(2030, 3, 12, 19), berlin(2030, 3, 13, 17)],
        )

    def test_quiet_hours_move_to_the_evening_before(self):
        anchor = berlin(2030, 3, 13, 9)
        # 07:00 on the same day and 23:00 the evening before both become 20:00 the evening before.
        self.assertEqual(due_times(anchor, [2, 10], HARD_DEFAULTS), [berlin(2030, 3, 12, 20)])

    def test_edges_of_the_quiet_hours(self):
        self.assertEqual(due_times(berlin(2030, 3, 13, 9), [1], HARD_DEFAULTS), [berlin(2030, 3, 13, 8)])
        self.assertEqual(due_times(berlin(2030, 3, 13, 22), [1], HARD_DEFAULTS), [berlin(2030, 3, 13, 20)])
        off = {"quiet_from": time(0), "quiet_until": time(0)}
        self.assertEqual(due_times(berlin(2030, 3, 13, 5), [2], off), [berlin(2030, 3, 13, 3)])

    def test_daylight_saving_keeps_real_hours(self):
        # Clocks go forward on 31 March 2030 at 02:00: 24 real hours before 19:00 is 18:00.
        self.assertEqual(due_times(berlin(2030, 3, 31, 19), [24], HARD_DEFAULTS), [berlin(2030, 3, 30, 18)])


class ReminderTests(DutyCase):
    """Service on Wednesday 13.03.2030, 19:00; response deadline Monday 11.03., 19:00."""

    def setUp(self):
        super().setUp()
        self.clock = patch("django.utils.timezone.now", return_value=NOW)
        self.clock.start()
        self.addCleanup(self.clock.stop)
        with patch("django.utils.timezone.now", return_value=NOW):
            ParticipationDefaults.objects.create(
                department=self.dept, staff_request=True, reminders_open=[48, 24], reminders_start=[24, 2]
            )

    def go(self, *when):
        """Run the worker at ``when``; returns the reminders queued as (kind, account)."""
        self.clock.stop()
        self.clock = patch("django.utils.timezone.now", return_value=berlin(2030, 3, *when))
        self.clock.start()
        self.addCleanup(self.clock.stop)
        EmailDelivery.objects.all().delete()
        count = run_due_reminders()
        found = self.mails()
        self.assertEqual(count, len(found))
        return found

    def test_off_by_default(self):
        ParticipationDefaults.objects.all().delete()
        self.publish()
        for day in range(9, 14):
            self.assertEqual(self.go(day, 19, 1), [])

    def test_open_answers_of_staff(self):
        session = self.publish(portal_visible=False)
        set_staff_response(session.pk, self.anna.pk, "yes", actor=self.anna, now=NOW)
        self.assertEqual(self.go(9, 18, 59), [])
        self.assertEqual(self.go(9, 19, 1), [("reminder_open", "bert")])
        self.assertEqual(self.go(9, 19, 2), [])  # only once
        self.assertEqual(self.go(10, 19, 1), [("reminder_open", "bert")])
        item = InboxItem.objects.get(recipients__user=self.bert)
        self.assertEqual((item.kind, item.count), ("reminder_open", 1))
        self.assertEqual(
            item.push_text, "Rückmeldung offen: Dienstabend · Mi 13.03., 19:00 Uhr. Bitte bis Mo 11.03., 19:00 Uhr"
        )
        self.assertEqual(item.push_expires_at, berlin(2030, 3, 11, 19))

    def test_reminder_before_the_service_for_those_who_agreed(self):
        session = self.publish(portal_visible=False)
        set_staff_response(session.pk, self.anna.pk, "yes", actor=self.anna, now=NOW)
        set_staff_response(session.pk, self.bert.pk, "no", actor=self.bert, now=NOW)
        self.assertEqual(self.go(12, 19, 1), [("reminder_start", "anna")])
        self.assertEqual(self.go(13, 17, 1), [("reminder_start", "anna")])
        self.assertEqual(self.go(13, 19, 1), [])

    def test_agreeing_after_the_moment_is_not_answered_with_a_reminder(self):
        session = self.publish(portal_visible=False)
        set_staff_response(session.pk, self.anna.pk, "yes", actor=self.anna, now=berlin(2030, 3, 12, 20))
        self.assertEqual(self.go(12, 20, 1), [])

    def test_only_the_latest_missed_reminder_and_never_after_twelve_hours(self):
        self.publish(portal_visible=False, reminders={"open": [30, 28, 26], "start": []})
        self.assertEqual(self.go(10, 18), [("reminder_open", "anna"), ("reminder_open", "bert")])
        self.assertEqual(ReminderDispatch.objects.first().due_at, berlin(2030, 3, 10, 17))
        self.assertEqual(self.go(10, 18, 1), [])
        ReminderDispatch.objects.all().delete()
        InboxItem.objects.all().delete()
        self.assertEqual(self.go(11, 8), [])

    def test_nothing_at_night(self):
        self.publish(portal_visible=False)
        self.assertEqual(self.go(9, 22), [])  # the worker was down at 19:00
        self.assertEqual(self.go(10, 7), [])

    def test_published_late(self):
        self.clock.stop()
        self.clock = patch("django.utils.timezone.now", return_value=berlin(2030, 3, 9, 20))
        self.clock.start()
        self.publish(portal_visible=False)
        self.assertEqual(self.go(9, 20, 1), [])  # the moment at 19:00 passed before it was published
        self.assertEqual(len(self.go(10, 19, 1)), 2)

    def test_moving_starts_again_and_cancelling_ends(self):
        session = self.publish(portal_visible=False)
        self.assertEqual(len(self.go(9, 19, 1)), 2)
        with self.commit():
            session.date = DAY + timedelta(days=7)
            session.save()
        self.assertEqual(self.go(10, 19, 1), [])
        self.assertEqual(len(self.go(16, 19, 1)), 2)
        with self.commit():
            session.status = "cancelled"
            session.save()
        self.assertEqual(self.go(17, 19, 1), [])

    def test_leaving_the_department_or_the_circle_ends_reminders(self):
        self.publish(portal_visible=False)
        self.anna.department_roles.all().delete()
        User.objects.filter(pk=self.bert.pk).update(is_active=False)
        self.assertEqual(self.go(9, 19, 1), [])

    def test_two_workers_send_once(self):
        self.publish(portal_visible=False)
        self.go(9, 19, 1)
        EmailDelivery.objects.all().delete()
        InboxItem.objects.update(updated_at=NOW)
        with patch.object(reminders, "_done", return_value=set()):  # the other worker has not committed yet
            self.assertEqual(run_due_reminders(), 0)
        self.assertEqual(self.mails(), [])

    def test_one_broken_service_does_not_stop_the_others(self):
        broken, fine = self.publish(portal_visible=False), self.publish(portal_visible=False)
        original = reminders._remind_session

        def explode(session, *args):
            if session.pk == broken.pk:
                raise RuntimeError("defekt")
            return original(session, *args)

        with patch.object(reminders, "_remind_session", side_effect=explode), self.assertLogs("security.notifications"):
            self.go(9, 19, 1)
        self.assertEqual(set(ReminderDispatch.objects.values_list("session_id", flat=True)), {fine.pk})

    # ------------------------------------------------------------------ members
    def portal_account(self, name="Mia"):
        member = make_member(self.dept, name)
        user = User.objects.create_user(f"{name.lower()}@example.invalid", email=f"{name}@example.invalid")
        User.objects.filter(pk=user.pk).update(account_kind="portal")
        AccountLink.objects.create(user=user, member=member, status="confirmed")
        return member, user.username

    def member_service(self, mode, **config):
        return self.publish(mode=mode, staff_request=False, portal_visible=True, **config)

    def test_members_without_registration(self):
        mia, mia_name = self.portal_account("Mia")
        _tom, tom_name = self.portal_account("Tom")
        session = self.member_service("opt_in")
        set_registration(session.pk, mia.pk, "registered", actor=None, source="staff", now=NOW)
        self.assertEqual(self.go(9, 19, 1), [("reminder_open", tom_name)])
        self.assertEqual(self.go(12, 19, 1), [("reminder_start", mia_name)])

    def test_opt_out_only_knows_the_reminder_before_the_service(self):
        mia, _name = self.portal_account("Mia")
        _tom, tom_name = self.portal_account("Tom")
        session = self.member_service("opt_out")
        set_registration(session.pk, mia.pk, "cancelled", actor=None, source="staff", now=NOW)
        self.assertEqual(self.go(9, 19, 1), [])
        self.assertEqual(self.go(12, 19, 1), [("reminder_start", tom_name)])
        self.assertIn("Tom", InboxItem.objects.get(kind="reminder_start").title)
        self.assertNotIn("Tom", InboxItem.objects.get(kind="reminder_start").push_text)

    def test_hidden_and_unlisted_services_do_not_remind_members(self):
        self.portal_account("Mia")
        self.member_service("opt_out")
        SessionParticipation.objects.update(portal_visible=False)
        self.assertEqual(self.go(12, 19, 1), [])
        SessionParticipation.objects.update(portal_visible=True)
        TrainingSession.objects.update(restricted=True)
        self.assertEqual(self.go(12, 19, 2), [])

    def test_mails_can_be_rendered(self):
        self.portal_account("Mia")
        session = self.publish(mode="opt_in", portal_visible=True)
        set_staff_response(session.pk, self.anna.pk, "yes", actor=self.anna, now=NOW)
        bodies = []
        for moment in ((9, 19, 1), (12, 19, 1)):
            self.go(*moment)
            mail.outbox.clear()
            deliver_emails(now=timezone.now() + timedelta(minutes=10))
            bodies += [message.body for message in mail.outbox]
        self.assertEqual(len(bodies), 3)
        self.assertTrue(any("Mia fehlt noch eine Rückmeldung" in body for body in bodies))
        self.assertTrue(any("Du hast für" in body for body in bodies))
