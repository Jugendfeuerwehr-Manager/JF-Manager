"""CAL-01: calendar subscription. The address works without login, so most tests are about its limits."""

import json
import logging
import re
import uuid
from datetime import time, timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.sessions.models import Session
from django.core.cache import cache
from django.db import connection
from django.test import Client, SimpleTestCase, TestCase
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from dynamic_preferences.registries import global_preferences_registry
from icalendar import Calendar
from rest_framework.test import APIClient

from jf_manager_backend.log_safety import RedactSecretPaths
from participation import calendar_feed
from participation.calendar_feed import MAX_PER_ACCOUNT, create_subscription, render_calendar
from participation.models import CalendarSubscription, Registration
from participation.staff_responses import set_staff_response
from training.models import TrainingSession

from .helpers import configure, future_day, make_member, make_session
from .staff_helpers import StaffWorld, link_member

User = get_user_model()
OWN = "/api/v1/my/calendar/"


class FeedCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        StaffWorld.build(cls)
        cls.portal = User.objects.create_user("p@example.invalid", password="x", account_kind="portal")

    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.switch(True)
        self.session = make_session(self.dept, day=future_day(10), title="Dienstabend", location="Gerätehaus")
        self.config = configure(self.session, staff_request=True)

    def switch(self, on):
        global_preferences_registry.manager()["service__calendar_feed"] = on

    def api(self, user, method, path=OWN, body=None):
        client = APIClient()
        if user is not None:
            client.force_authenticate(User.objects.get(pk=user.pk))
        return getattr(client, method)(path, body, format="json")

    def subscribe(self, user=None, name="iPhone"):
        subscription, token = create_subscription(user or self.anna, name)
        return subscription, f"/api/v1/calendar/{token}.ics"

    def events(self, user=None, now=None):
        calendar = Calendar.from_ical(render_calendar(user or self.anna, now))
        return {str(event["uid"]).split("@")[0]: event for event in calendar.walk("VEVENT")}

    def event(self, session=None, user=None):
        return self.events(user).get(f"dienst-{(session or self.session).pk}")


class OwnSubscriptionTests(FeedCase):
    def test_rights(self):
        subscription, _url = self.subscribe()
        for user, expected in ((None, 401), (self.portal, 403), (self.anna, 200), (self.stranger, 200)):
            self.assertEqual(self.api(user, "get").status_code, expected)
        for user, expected in ((None, 401), (self.portal, 403), (self.anna, 201)):
            self.assertEqual(self.api(user, "post", body={"name": "Tablet"}).status_code, expected)
        for user, expected in ((None, 401), (self.portal, 403), (self.stranger, 404), (self.anna, 204)):
            self.assertEqual(self.api(user, "delete", f"{OWN}{subscription.pk}/").status_code, expected)

    def test_nobody_sees_or_ends_subscriptions_of_others(self):
        subscription, url = self.subscribe()
        self.planner.is_superuser = True
        self.planner.save()
        self.assertEqual(self.api(self.planner, "get").json()["subscriptions"], [])
        self.assertEqual(self.api(self.planner, "delete", f"{OWN}{subscription.pk}/").status_code, 404)
        self.assertEqual(self.client.get(url).status_code, 200)

    def test_address_is_shown_once_and_only_its_hash_is_stored(self):
        created = self.api(self.anna, "post", body={"name": "iPhone"})
        self.assertEqual(created["Cache-Control"], "no-store")
        token = re.fullmatch(r"https?://[^/]+/api/v1/calendar/([\w-]{43})\.ics", created.json()["url"]).group(1)
        self.assertNotIn(token, self.api(self.anna, "get").content.decode())
        row = CalendarSubscription.objects.values().get()
        self.assertNotIn(token, json.dumps(row, default=str))
        self.assertEqual(len(row["token_hash"]), 64)
        self.assertEqual(self.client.get(f"/api/v1/calendar/{token}.ics").status_code, 200)
        self.assertEqual(self.client.get(f"/api/v1/calendar/{row['token_hash'][:43]}.ics").status_code, 404)

    def test_creating_needs_a_fresh_confirmation(self):
        client = Client()
        client.force_login(self.anna)
        session = client.session
        session["_reauthenticated_at"] = 0
        session.save()
        answer = client.post(OWN, {"name": "iPhone"}, content_type="application/json")
        self.assertEqual((answer.status_code, answer.json()["code"]), (403, "reauthentication_required"))
        self.assertFalse(CalendarSubscription.objects.exists())
        subscription, _url = self.subscribe()
        # Ending access must never be harder than granting it.
        self.assertEqual(client.delete(f"{OWN}{subscription.pk}/").status_code, 204)

    def test_browser_session_needs_the_csrf_token(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.anna)
        self.assertEqual(client.post(OWN, {"name": "x"}, content_type="application/json").status_code, 403)
        self.assertFalse(CalendarSubscription.objects.exists())

    def test_limit_and_switch(self):
        for number in range(MAX_PER_ACCOUNT):
            self.subscribe(name=f"Gerät {number}")
        refused = self.api(self.anna, "post", body={"name": "Zu viel"})
        self.assertEqual((refused.status_code, refused.json()["code"]), (422, "limit"))
        # Expired ones make room.
        long_ago = timezone.now() - timedelta(days=200)
        CalendarSubscription.objects.filter(name="Gerät 0").update(created_at=long_ago)
        self.assertEqual(self.api(self.anna, "post", body={"name": "Passt"}).status_code, 201)
        self.switch(False)
        refused = self.api(self.bert, "post", body={"name": "Aus"})
        self.assertEqual((refused.status_code, refused.json()["code"]), (422, "calendar_off"))
        self.assertFalse(self.api(self.bert, "get").json()["enabled"])

    def test_off_by_default(self):
        from members.dynamic_preferences_registry import CalendarFeed

        self.assertFalse(CalendarFeed.default)


class FeedAccessTests(FeedCase):
    def assertGone(self, url):
        """The same answer whatever the reason, so an address tells nothing about an account."""
        unknown = self.client.get("/api/v1/calendar/" + "A" * 43 + ".ics")
        answer = self.client.get(url)
        self.assertEqual((answer.status_code, answer.content), (404, b"Nicht gefunden."))
        self.assertEqual((answer.content, dict(answer.items())), (unknown.content, dict(unknown.items())))

    def test_answer(self):
        subscription, url = self.subscribe()
        answer = self.client.get(url)
        self.assertEqual(answer.status_code, 200)
        self.assertEqual(answer["Content-Type"], "text/calendar; charset=utf-8")
        self.assertEqual(answer["Cache-Control"], "private, no-store")
        self.assertEqual(answer["Referrer-Policy"], "no-referrer")
        self.assertIn("noindex", answer["X-Robots-Tag"])
        self.assertEqual(answer["X-Content-Type-Options"], "nosniff")
        self.assertNotIn("Access-Control-Allow-Origin", answer)
        subscription.refresh_from_db()
        self.assertIsNotNone(subscription.last_used_at)

    def test_every_way_to_end_it(self):
        _subscription, url = self.subscribe()
        self.switch(False)
        self.assertGone(url)
        self.switch(True)
        self.assertEqual(self.client.get(url).status_code, 200)
        User.objects.filter(pk=self.anna.pk).update(is_active=False)
        self.assertGone(url)
        User.objects.filter(pk=self.anna.pk).update(is_active=True)
        CalendarSubscription.objects.update(last_used_at=timezone.now() - timedelta(days=181))
        self.assertGone(url)
        CalendarSubscription.objects.update(last_used_at=timezone.now())
        self.api(self.anna, "delete", f"{OWN}{CalendarSubscription.objects.get().pk}/")
        self.assertGone(url)

    def test_deactivating_an_account_ends_its_addresses_for_good(self):
        _subscription, url = self.subscribe()
        self.anna.is_active = False
        self.anna.save()
        self.assertFalse(CalendarSubscription.objects.exists())
        self.anna.is_active = True
        self.anna.save()
        self.assertGone(url)

    def test_malformed_addresses(self):
        for token in ("x", "A" * 42, "A" * 44, "A" * 42 + "!", "%00" * 43, "' OR 1=1 --", "A" * 5000):
            self.assertEqual(self.client.get(f"/api/v1/calendar/{token}.ics").status_code, 404, token[:50])
        _subscription, url = self.subscribe()
        self.assertEqual(self.client.get(url.removesuffix(".ics")).status_code, 404)

    def test_portal_accounts_have_no_feed(self):
        with patch.object(calendar_feed, "feed_enabled", return_value=True):
            _subscription, url = self.subscribe(self.portal)
        self.assertGone(url)

    def test_reading_only(self):
        _subscription, url = self.subscribe()
        for method in ("post", "put", "patch", "delete", "options"):
            self.assertEqual(getattr(self.client, method)(url).status_code, 405, method)
        CalendarSubscription.objects.update(last_used_at=None)
        self.assertEqual(self.client.head(url).status_code, 200)

    def test_no_session_comes_from_the_address(self):
        _subscription, url = self.subscribe()
        answer = self.client.get(url)
        self.assertFalse(answer.cookies)
        self.assertFalse(Session.objects.exists())
        token = url.split("/")[-1].removesuffix(".ics")
        for headers in (
            {"authorization": f"Bearer {token}"},
            {"authorization": f"Token {token}"},
            {"cookie": f"sessionid={token}"},
        ):
            for path in ("/api/v1/my/duties/", "/api/v1/my/calendar/", "/api/v1/members/", "/api/v1/users/me/"):
                self.assertEqual(Client().get(path, headers=headers).status_code, 401, (path, headers))
        self.assertEqual(Client().get(f"/api/v1/my/duties/?token={token}").status_code, 401)

    def test_address_decides_even_if_somebody_else_is_signed_in(self):
        _subscription, url = self.subscribe(self.anna)
        set_staff_response(self.session.pk, self.anna.pk, "yes", actor=self.anna)
        client = Client()
        client.force_login(self.stranger)
        self.assertIn("(+) Dienstabend", client.get(url).content.decode())

    def test_throttled_per_subscription_and_address(self):
        _subscription, url = self.subscribe()
        answers = [self.client.get(url).status_code for _ in range(61)]
        self.assertEqual((answers[59], answers[60]), (200, 429))
        self.assertTrue(self.client.get(url)["Retry-After"].isdigit())
        other = self.subscribe(self.bert)[1]
        self.assertEqual(self.client.get(other).status_code, 200)
        unknown = "/api/v1/calendar/" + "B" * 43 + ".ics"
        self.assertIn(429, [self.client.get(unknown).status_code for _ in range(120)])

    def test_use_is_not_written_on_every_request(self):
        subscription, url = self.subscribe()
        self.client.get(url)
        first = CalendarSubscription.objects.get(pk=subscription.pk).last_used_at
        self.client.get(url)
        self.assertEqual(CalendarSubscription.objects.get(pk=subscription.pk).last_used_at, first)


class LogTests(FeedCase):
    def captured(self, action):
        """Everything that reaches the console handler, formatted as in production."""
        lines = []

        class Collect(logging.Handler):
            def emit(self, record):
                lines.append(self.format(record))

        handler = Collect(level=logging.DEBUG)
        handler.addFilter(RedactSecretPaths())
        loggers = [logging.getLogger(name) for name in (None, "django", "django.request")]
        levels = [log.level for log in loggers]
        for log in loggers:
            log.addHandler(handler)
            log.setLevel(logging.INFO)
        try:
            action()
        finally:
            for log, level in zip(loggers, levels, strict=True):
                log.removeHandler(handler)
                log.setLevel(level)
        return "\n".join(lines)

    def test_address_never_reaches_the_log(self):
        subscription, url = self.subscribe()
        token = url.split("/")[-1].removesuffix(".ics")

        def use():
            self.client.get(url)
            self.client.post(url)
            with patch.object(calendar_feed, "render_calendar", side_effect=RuntimeError("defekt")):
                self.assertEqual(self.client.get(url).status_code, 503)
            self.api(self.anna, "post", body={"name": "neu"})
            self.api(self.anna, "delete", f"{OWN}{subscription.pk}/")
            self.client.get(url)

        text = self.captured(use)
        self.assertNotIn(token, text)
        self.assertIn("/api/v1/calendar/[redacted]", text)
        self.assertIn(f"calendar feed failed subscription={subscription.pk}", text)
        self.assertIn(f"calendar subscription revoked user={self.anna.pk}", text)

    def test_console_handler_uses_the_filter(self):
        from django.conf import settings

        self.assertIn("redact_secret_paths", settings.LOGGING["handlers"]["console"]["filters"])


class NginxTests(SimpleTestCase):
    def setUp(self):
        from api_tests.test_csp_policy import FRONTEND_DIR

        if not (FRONTEND_DIR / "nginx.conf").exists():
            self.skipTest("frontend/ is not part of this checkout")
        self.main = (FRONTEND_DIR / "nginx.conf").read_text()
        self.site = (FRONTEND_DIR / "conf.d" / "default.conf").read_text()

    def test_access_log_masks_the_address(self):
        self.assertIn('"~^(?<jf_log_head>/api/v1/calendar/)" "${jf_log_head}[redacted]";', self.main)

    def test_location_drops_cookies_and_writes_no_error_log(self):
        block = re.search(r"location \^~ /api/v1/calendar/ \{(.*?)\n    \}", self.site, re.S).group(1)
        for line in (
            "error_log /dev/null crit;",
            'proxy_set_header Cookie "";',
            'proxy_set_header Authorization "";',
            "proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;",
        ):
            self.assertIn(line, block)


class ContentTests(FeedCase):
    def test_marks_and_status(self):
        event = self.event()
        self.assertEqual((str(event["summary"]), str(event["status"])), ("(?) Dienstabend", "TENTATIVE"))
        set_staff_response(self.session.pk, self.anna.pk, "yes", actor=self.anna)
        event = self.event()
        self.assertEqual((str(event["summary"]), str(event["status"])), ("(+) Dienstabend", "CONFIRMED"))
        set_staff_response(
            self.session.pk, self.anna.pk, "no", actor=self.anna, reason_category="krankheit", reason_note="Grippe"
        )
        event = self.event()
        self.assertEqual((str(event["summary"]), str(event["transp"])), ("(-) Dienstabend", "TRANSPARENT"))
        self.assertTrue(str(event["url"]).endswith(f"/ich/dienste/{self.session.pk}"))

    def test_events_are_not_marked_private(self):
        """Google hides title and place of private events in subscribed calendars (#95)."""
        event = self.event()
        self.assertNotIn("class", event)
        self.assertEqual((str(event["summary"]), str(event["location"])), ("(?) Dienstabend", "Gerätehaus"))

    def test_no_names_and_no_reasons(self):
        set_staff_response(
            self.session.pk, self.anna.pk, "no", actor=self.anna, reason_category="krankheit", reason_note="Grippe"
        )
        User.objects.filter(pk=self.bert.pk).update(first_name="Bertram", last_name="Beispiel")
        set_staff_response(self.session.pk, self.bert.pk, "yes", actor=self.bert)
        self.config.public_note = "Notiz mit Namen Mia"
        self.config.save()
        TrainingSession.objects.filter(pk=self.session.pk).update(description="Interne Beschreibung")
        text = render_calendar(self.anna).decode().replace("\r\n ", "")
        for secret in ("Grippe", "rankheit", "Bertram", "Beispiel", "Mia", "Interne", "anna", "example.invalid"):
            self.assertNotIn(secret, text)

    def test_hidden_service_leaves_without_title_and_place(self):
        TrainingSession.objects.filter(pk=self.session.pk).update(restricted=True)
        text = render_calendar(self.anna).decode()
        self.assertIn("(?) Dienst für ausgewählte Personen", text.replace("\r\n ", ""))
        self.assertNotIn("Dienstabend", text)
        self.assertNotIn("Gerätehaus", text)
        self.assertEqual(self.events(self.reader), {})

    def test_only_own_services(self):
        for user in (self.reader, self.buyer, self.stranger, self.planner):
            self.assertEqual(self.events(user), {}, user.username)
        self.anna.department_roles.all().delete()
        self.assertEqual(self.events(User.objects.get(pk=self.anna.pk)), {})

    def test_moving_and_cancelling(self):
        before = self.event()
        self.session.start_time = time(17)
        self.session.revision += 1
        self.session.save()
        after = self.event()
        self.assertEqual(str(before["uid"]), str(after["uid"]))
        self.assertGreater(after["sequence"], before["sequence"])
        self.session.status = "cancelled"
        self.session.save()
        event = self.event()
        self.assertEqual((str(event["summary"]), str(event["status"])), ("Abgesagt: Dienstabend", "CANCELLED"))

    def test_window(self):
        for days in (-29, -31, 364, 366):
            configure(make_session(self.dept, day=future_day(days), title=f"Tag {days}"), staff_request=True)
        configure(make_session(self.dept, day=future_day(3), title="Entwurf", status="draft"), staff_request=True)
        titles = {str(event["summary"])[4:] for event in self.events().values()}
        self.assertEqual(titles, {"Dienstabend", "Tag -29", "Tag 364"})

    def test_text_cannot_add_calendar_entries(self):
        evil = "Übung\r\nEND:VEVENT\nBEGIN:VEVENT\rSUMMARY:Falsch;x,y\\n\x07\u2028ATTENDEE:mailto:a@b"
        TrainingSession.objects.filter(pk=self.session.pk).update(title=evil, location="A\r\nATTACH:http://x")
        raw = render_calendar(self.anna).decode()
        lines = re.split(r"\r\n(?! )|\r|\n(?! )", raw)
        self.assertEqual(sum(line == "BEGIN:VEVENT" for line in lines), 1)
        self.assertFalse([line for line in lines if line.startswith(("ATTENDEE", "ATTACH"))])
        self.assertEqual(len(self.events()), 1)
        self.assertIn("Falsch;x,y", str(self.event()["summary"]))

    def test_time_is_correct_in_summer_and_winter(self):
        for day in (timezone.localdate().replace(month=1, day=15), timezone.localdate().replace(month=7, day=15)):
            day = day if day > timezone.localdate() else day.replace(year=day.year + 1)
            session = make_session(self.dept, day=day, start=time(19), end=time(21))
            configure(session, staff_request=True)
            start = timezone.localtime(self.event(session)["dtstart"].dt)
            self.assertEqual((start.date(), start.time()), (day, time(19)))

    def test_as_linked_member(self):
        self.config.staff_request = False
        self.config.save()
        member = link_member(self.anna, self.dept)
        self.assertEqual(str(self.event()["summary"]), "(+) Dienstabend")  # "Abmeldung": expected
        self.config.mode = "opt_in"
        self.config.save()
        self.assertEqual(str(self.event()["summary"]), "(?) Dienstabend")
        Registration.objects.create(
            session=self.session, member=member, state="registered", source="staff", state_changed_at=timezone.now()
        )
        self.assertEqual(str(self.event()["summary"]), "(+) Dienstabend")
        self.config.portal_visible = False
        self.config.save()
        self.assertIsNone(self.event())

    def test_children_are_not_part_of_the_calendar(self):
        self.config.staff_request = False
        self.config.save()
        make_member(self.dept, "Mia")
        self.assertEqual(self.events(), {})

    def test_number_of_queries_does_not_grow(self):
        link_member(self.anna, self.dept)

        def count():
            with CaptureQueriesContext(connection) as context:
                render_calendar(self.anna)
            return len(context)

        count()
        few = count()
        for day in range(11, 17):
            session = make_session(self.dept, day=future_day(day), series_uuid=uuid.uuid4())
            configure(session, staff_request=bool(day % 2))
        self.assertLessEqual(count(), few + 2)
