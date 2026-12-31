"""Calendar links of a department for other systems: who may create them, and what they say."""

import json
import re
from datetime import timedelta
from importlib import import_module
from io import StringIO

from django.apps import apps
from django.contrib.auth.models import Permission
from django.core.cache import cache
from django.core.management import call_command
from django.test import Client, TestCase
from django.utils import timezone
from dynamic_preferences.registries import global_preferences_registry
from icalendar import Calendar
from rest_framework.test import APIClient

from departments.models import RoleTemplate
from departments.role_catalog import ROLE_SPECS
from participation import department_calendar
from participation.department_calendar import MAX_PER_DEPARTMENT, create_address, render_department_calendar
from participation.models import DepartmentCalendar
from participation.staff_responses import set_staff_response
from training.copying import copied_files, copy_session, snapshot_hash
from training.models import TrainingSession
from training.series import describe_changes, is_deviating, replace_plan

from .helpers import configure, future_day, make_session
from .staff_helpers import StaffWorld, User, make_role, make_staff, permission

RIGHT = "manage_department_calendar"


class DepartmentCalendarCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        StaffWorld.build(cls)
        cls.leading = make_role(
            "Leitung", department_calendar.RIGHT, "training.view_trainingsession", "training.can_manage_training"
        )
        cls.lead = make_staff("leitung", cls.dept, cls.leading)
        cls.other_lead = make_staff("leitung-nord", cls.other_dept, cls.leading)
        cls.portal = User.objects.create_user("p@example.invalid", password="x", account_kind="portal")

    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.switch(True)
        self.session = make_session(
            self.dept, day=future_day(10), title="Dienstabend", location="Gerätehaus", description="Knoten\nund Stiche"
        )

    def switch(self, on):
        global_preferences_registry.manager()["service__calendar_feed"] = on

    def path(self, department=None, pk=None):
        base = f"/api/v1/participation/departments/{(department or self.dept).pk}/calendars/"
        return f"{base}{pk}/" if pk else base

    def api(self, user, method, path=None, body=None):
        client = APIClient()
        if user is not None:
            client.force_authenticate(User.objects.get(pk=user.pk))
        return getattr(client, method)(path or self.path(), body, format="json")

    def link(self, department=None):
        address, token = create_address(department or self.dept, self.lead, "Monitor")
        return address, f"/api/v1/calendar/{token}.ics"

    def events(self, department=None):
        calendar = Calendar.from_ical(render_department_calendar(department or self.dept))
        return {str(event["summary"]): event for event in calendar.walk("VEVENT")}


class RightsTests(DepartmentCalendarCase):
    def test_every_endpoint(self):
        """Planning alone is not enough; the right counts only in the own department."""
        for user, code in (
            (None, 401),
            (self.portal, 403),
            (self.anna, 403),
            (self.planner, 403),
            (self.other_lead, 403),
        ):
            address, _url = self.link()
            for method, path in (("get", None), ("post", None), ("delete", self.path(pk=address.pk))):
                # A foreign ``department`` parameter must not widen anything.
                for suffix in ("", f"?department={self.other_dept.pk}"):
                    answer = self.api(user, method, (path or self.path()) + suffix, {"name": "x"})
                    self.assertEqual(answer.status_code, code, (user, method, suffix))
        count = DepartmentCalendar.objects.count()
        self.assertEqual(count, 5)
        self.assertEqual(self.api(self.lead, "get").status_code, 200)
        self.assertEqual(self.api(self.lead, "post", body={"name": "Monitor"}).status_code, 201)
        self.assertEqual(self.api(self.lead, "delete", self.path(pk=address.pk)).status_code, 204)

    def test_organisation_wide_lead_reaches_every_department(self):
        director = make_staff("jugendwart")
        director.user_permissions.add(permission(department_calendar.RIGHT))
        self.assertEqual(self.api(director, "get").status_code, 403)
        director.user_permissions.add(permission("departments.can_access_all_departments"))
        for department in (self.dept, self.other_dept):
            self.assertEqual(self.api(director, "get", self.path(department)).status_code, 200)

    def test_link_of_another_department_is_out_of_reach(self):
        address, url = self.link(self.other_dept)
        self.assertEqual(self.api(self.lead, "delete", self.path(pk=address.pk)).status_code, 404)
        self.assertEqual(self.client.get(url).status_code, 200)

    def test_standard_roles_start_with_the_department_youth_director(self):
        holders = {spec.key for spec in ROLE_SPECS if department_calendar.RIGHT in spec.permissions}
        self.assertEqual(holders, {"youth_director", "department_youth_director"})

    def test_update_grants_the_right_to_the_youth_directors_only(self):
        call_command("seed_role_templates", stdout=StringIO())
        right = Permission.objects.get(codename=RIGHT)
        right.group_set.clear()
        RoleTemplate.objects.filter(key="department_youth_director").update(template_version=15)
        RoleTemplate.objects.filter(key="youth_director").update(template_version=9)
        migration = import_module("participation.migrations.0009_grant_department_calendar_right")
        migration.let_youth_directors_share_calendars(apps, None)
        versions = dict(RoleTemplate.objects.values_list("key", "template_version"))
        self.assertEqual((versions["department_youth_director"], versions["youth_director"]), (16, 9))
        names = set(right.group_set.values_list("role_template__key", flat=True))
        self.assertEqual(names, {"youth_director", "department_youth_director"})


class AddressTests(DepartmentCalendarCase):
    def test_address_is_shown_once_and_only_its_hash_is_stored(self):
        created = self.api(self.lead, "post", body={"name": "Monitor Fahrzeughalle"})
        self.assertEqual(created["Cache-Control"], "no-store")
        token = re.fullmatch(r"https?://[^/]+/api/v1/calendar/([\w-]{43})\.ics", created.json()["url"]).group(1)
        self.assertNotIn(token, self.api(self.lead, "get").content.decode())
        self.assertNotIn(token, json.dumps(DepartmentCalendar.objects.values().get(), default=str))
        answer = self.client.get(f"/api/v1/calendar/{token}.ics")
        self.assertEqual((answer.status_code, answer["Content-Type"]), (200, "text/calendar; charset=utf-8"))
        self.assertIn("abteilungskalender.ics", answer["Content-Disposition"])
        self.assertFalse(answer.cookies)
        self.assertIsNotNone(DepartmentCalendar.objects.get().last_used_at)

    def test_creating_needs_a_fresh_confirmation(self):
        client = Client()
        client.force_login(self.lead)
        session = client.session
        session["_reauthenticated_at"] = 0
        session.save()
        answer = client.post(self.path(), {"name": "x"}, content_type="application/json")
        self.assertEqual((answer.status_code, answer.json()["code"]), (403, "reauthentication_required"))
        address, _url = self.link()
        self.assertEqual(client.delete(self.path(pk=address.pk)).status_code, 204)

    def test_every_way_to_end_it(self):
        address, url = self.link()

        def status():
            return self.client.get(url).status_code

        self.assertEqual(status(), 200)
        self.switch(False)
        self.assertEqual(status(), 404)
        self.assertEqual(self.api(self.lead, "post", body={"name": "x"}).json()["code"], "calendar_off")
        self.switch(True)
        self.dept.is_active = False
        self.dept.save()
        self.assertEqual(status(), 404)
        self.dept.is_active = True
        self.dept.save()
        DepartmentCalendar.objects.update(last_used_at=timezone.now() - timedelta(days=181))
        self.assertEqual(status(), 404)
        self.assertEqual(self.api(self.lead, "get").json()["subscriptions"], [])
        DepartmentCalendar.objects.update(last_used_at=timezone.now())
        self.assertEqual(status(), 200)
        self.api(self.lead, "delete", self.path(pk=address.pk))
        self.assertEqual(status(), 404)

    def test_link_stays_when_its_creator_leaves(self):
        _address, url = self.link()
        self.lead.is_active = False
        self.lead.save()
        self.assertEqual(self.client.get(url).status_code, 200)
        self.lead.delete()
        self.assertEqual(self.client.get(url).status_code, 200)
        successor = make_staff("nachfolge", self.dept, self.leading)
        self.assertIsNone(self.api(successor, "get").json()["subscriptions"][0]["created_by_name"])

    def test_limit_counts_per_department(self):
        for _ in range(MAX_PER_DEPARTMENT):
            self.link()
        self.assertEqual(self.api(self.lead, "post", body={"name": "x"}).json()["code"], "limit")
        self.assertEqual(self.api(self.other_lead, "post", self.path(self.other_dept), {"name": "x"}).status_code, 201)

    def test_daily_clean_up_deletes_unused_links(self):
        self.link()
        DepartmentCalendar.objects.update(created_at=timezone.now() - timedelta(days=181))
        self.link()
        call_command("purge_registration_notes", stdout=StringIO())
        self.assertEqual(DepartmentCalendar.objects.count(), 1)

    def test_throttled_separately_from_personal_subscriptions(self):
        _address, url = self.link()
        self.assertEqual({self.client.get(url).status_code for _ in range(70)}, {200})


class ContentTests(DepartmentCalendarCase):
    def test_title_and_details_without_answers(self):
        configure(self.session, staff_request=True, public_note="Notiz Mia")
        set_staff_response(self.session.pk, self.anna.pk, "yes", actor=self.anna)
        TrainingSession.objects.filter(pk=self.session.pk).update(notes="Interne Notiz")
        event = self.events()["Dienstabend"]
        self.assertEqual(str(event["location"]), "Gerätehaus")
        self.assertEqual(str(event["description"]), "Knoten\nund Stiche")
        self.assertEqual(str(event["status"]), "CONFIRMED")
        self.assertNotIn("url", event)
        text = render_department_calendar(self.dept).decode().replace("\r\n ", "")
        for absent in ("(+)", "(-)", "(?)", "Interne", "Mia", "anna", "Rückmeldung"):
            self.assertNotIn(absent, text)

    def test_what_stays_inside(self):
        make_session(self.dept, day=future_day(3), title="Entwurf", status="draft")
        make_session(self.dept, day=future_day(4), title="Verborgen", restricted=True)
        make_session(self.dept, day=future_day(5), title="Ohne Haken", in_calendar_feed=False)
        make_session(self.other_dept, day=future_day(6), title="Fremde Abteilung")
        make_session(self.dept, day=future_day(-31), title="Zu alt")
        make_session(self.dept, day=future_day(7), title="Fällt aus", status="cancelled")
        self.assertEqual(set(self.events()), {"Dienstabend", "Abgesagt: Fällt aus"})
        self.assertEqual(str(self.events()["Abgesagt: Fällt aus"]["status"]), "CANCELLED")

    def test_text_cannot_add_calendar_entries(self):
        evil = "A\r\nEND:VEVENT\rBEGIN:VEVENT\u2028ATTENDEE:mailto:a@b\x07"
        TrainingSession.objects.filter(pk=self.session.pk).update(title=evil, description=evil, location=evil)
        lines = re.split(r"\r\n(?! )|\r|\n(?! )", render_department_calendar(self.dept).decode())
        self.assertEqual(sum(line == "BEGIN:VEVENT" for line in lines), 1)
        self.assertFalse([line for line in lines if line.startswith("ATTENDEE")])


class TickTests(DepartmentCalendarCase):
    def test_planners_change_it_and_it_is_on_by_default(self):
        url = f"/api/v1/training/sessions/{self.session.pk}/"
        self.assertIs(self.api(self.planner, "get", url).json()["in_calendar_feed"], True)
        self.assertEqual(self.api(self.anna, "patch", url, {"in_calendar_feed": False}).status_code, 403)
        self.assertEqual(self.api(self.planner, "patch", url, {"in_calendar_feed": False}).status_code, 200)
        self.assertEqual(self.events(), {})

    def test_whole_plan_carries_it(self):
        url = f"/api/v1/training/sessions/{self.session.pk}/plan/"
        saved = self.api(self.planner, "get", url).json()
        names = ("title", "date", "start_time", "end_time", "department", "status")
        session = {**{name: saved[name] for name in names}, "in_calendar_feed": False}
        body = {"expected_revision": saved["revision"], "session": session, "blocks": []}
        answer = self.api(self.planner, "put", url, body)
        self.assertEqual((answer.status_code, answer.json()["in_calendar_feed"]), (200, False), answer.content)

    def test_copies_and_series_keep_it(self):
        before = snapshot_hash(self.session)
        self.session.in_calendar_feed = False
        self.session.save()
        self.assertNotEqual(snapshot_hash(self.session), before)
        with copied_files() as files:
            copy = copy_session(self.session, future_day(20), self.planner, files)
            self.assertFalse(copy.in_calendar_feed)
            # A single date without the tick counts as deviating, so "this and following" keeps it by default.
            other = make_session(self.dept, day=future_day(17), original_date=future_day(17))
            other.series_baseline_hash = snapshot_hash(other)
            self.assertFalse(is_deviating(other))
            other.in_calendar_feed = False
            self.assertTrue(is_deviating(other))
            other.in_calendar_feed = True
            self.assertIn("Im Kalender-Link der Abteilung: nein", describe_changes(self.session, other))
            replace_plan(other, self.session, self.planner, files)
        other.refresh_from_db()
        self.assertFalse(other.in_calendar_feed)
