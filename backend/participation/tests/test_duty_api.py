"""PART-05.3: API for own answers, answers of the staff, defaults and circles (issue #57)."""

from contextlib import contextmanager
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from departments.models import PersonalPermissionSet
from participation import service
from participation.models import ParticipationDefaults, SessionParticipation, StaffCircle, StaffResponse
from participation.signals import session_published, staff_asked
from participation.staff_responses import set_staff_response
from portal.models import AccountLink
from servicebook.models import Attendance, Service, StaffAttendance
from training.models import TrainingSession
from training.workflow import sync_linked_service

from .helpers import configure, future_day, make_member, make_session
from .staff_helpers import StaffWorld, link_member, make_role, make_staff

User = get_user_model()


class ApiCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        StaffWorld.build(cls)
        cls.portal = User.objects.create_user("p@example.invalid", password="x", account_kind="portal")

    def setUp(self):
        cache.clear()
        self.session = make_session(self.dept, day=future_day(10), title="Dienstabend")
        self.config = configure(self.session, staff_request=True)

    def call(self, user, method, path, body=None):
        client = APIClient()
        if user is not None:
            client.force_authenticate(User.objects.get(pk=user.pk))
        return getattr(client, method)(f"/api/v1/{path}", body, format="json")

    def assertStatuses(self, method, path, body, **expected):
        for name, status in expected.items():
            user = None if name == "anonymous" else getattr(self, name)
            response = self.call(user, method, path, body)
            self.assertEqual(response.status_code, status, f"{name}: {response.content[:300]}")

    @contextmanager
    def signals(self, signal):
        seen = []

        def listener(sender, **kwargs):
            seen.append(kwargs)

        signal.connect(listener)
        try:
            with self.captureOnCommitCallbacks(execute=True):
                yield seen
        finally:
            signal.disconnect(listener)


class DutyTests(ApiCase):
    def test_rights(self):
        url = f"my/duties/{self.session.pk}/"
        everybody = {"anonymous": 401, "portal": 403, "anna": 200, "stranger": 404, "reader": 404, "planner": 404}
        self.assertStatuses("get", url, None, **everybody)
        self.assertStatuses("put", url + "response/", {"state": "yes"}, **everybody)
        self.assertStatuses("get", "my/duties/", None, anonymous=401, portal=403, anna=200, stranger=200)
        self.assertEqual(
            self.call(self.stranger, "get", "my/duties/").json(), {"duties": [], "member_open": [], "open_count": 0}
        )

    def test_answer_and_see_the_result(self):
        listed = self.call(self.anna, "get", "my/duties/").json()
        self.assertEqual((listed["open_count"], listed["duties"][0]["state"]), (1, "open"))
        body = {"state": "no", "reason_category": "urlaub", "reason_note": "Ostsee", "version": 0}
        answer = self.call(self.anna, "put", f"my/duties/{self.session.pk}/response/", body).json()
        self.assertEqual((answer["state"], answer["reason_note"], answer["version"]), ("no", "Ostsee", 1))
        self.assertEqual(answer["counts"], {"yes": 0, "no": 1, "open": 1, "total": 2})
        # Colleagues see the answer, never the reason.
        seen = self.call(self.bert, "get", f"my/duties/{self.session.pk}/")
        self.assertEqual(
            {p["id"]: p["state"] for p in seen.json()["people"]}, {self.anna.pk: "no", self.bert.pk: "open"}
        )
        self.assertNotIn("Ostsee", seen.content.decode())
        self.assertNotIn("urlaub", seen.content.decode())
        stale = self.call(self.anna, "put", f"my/duties/{self.session.pk}/response/", {"state": "yes", "version": 0})
        self.assertEqual((stale.status_code, stale.json()["current"]["state"]), (409, "no"))

    def test_names_need_the_right_to_see_the_exercise(self):
        self.config.staff_users.add(self.buyer, self.anna)
        detail = self.call(self.buyer, "get", f"my/duties/{self.session.pk}/").json()
        self.assertIsNone(detail["people"])
        self.assertEqual(detail["counts"]["total"], 2)
        self.assertFalse(detail["may_open_plan"])

    def test_required_reason(self):
        ParticipationDefaults.objects.create(department=self.dept, decline_reason_required=True)
        url = f"my/duties/{self.session.pk}/response/"
        response = self.call(self.anna, "put", url, {"state": "no"})
        self.assertEqual((response.status_code, response.json()["code"]), (422, "reason_required"))
        self.assertEqual(self.call(self.anna, "put", url, {"state": "vielleicht"}).status_code, 400)

    def test_list_leaves_out_what_is_not_concerned(self):
        make_session(self.dept, day=future_day(3), status="draft")
        other = make_session(self.dept, day=future_day(4))
        configure(other, staff_request=False)
        gone = make_session(self.dept, day=future_day(5), title="Abgesagt")
        configure(gone, staff_request=True)
        set_staff_response(gone.pk, self.anna.pk, "yes", actor=self.anna)
        TrainingSession.objects.filter(pk=gone.pk).update(status="cancelled")
        titles = [d["title"] for d in self.call(self.anna, "get", "my/duties/").json()["duties"]]
        self.assertEqual(titles, ["Abgesagt", "Dienstabend"])
        titles = [d["title"] for d in self.call(self.bert, "get", "my/duties/").json()["duties"]]
        self.assertEqual(titles, ["Dienstabend"])

    def test_list_does_not_need_more_queries_for_more_services(self):
        link_member(self.anna, self.dept)
        configure(make_session(self.dept, day=future_day(20)), mode="opt_in", staff_request=False)
        from django.db import connection
        from django.test.utils import CaptureQueriesContext

        def queries():
            with CaptureQueriesContext(
                connection,
            ) as context:
                self.call(self.anna, "get", "my/duties/")
            return len(context)

        queries()  # fills the settings cache
        few = queries()
        for day in range(11, 17):
            configure(make_session(self.dept, day=future_day(day)), staff_request=True)
            configure(make_session(self.dept, day=future_day(day)), mode="opt_in", staff_request=False)
        self.assertEqual(queries(), few)

    def test_open_answers_as_linked_member(self):
        def listed(user=self.anna):
            body = self.call(user, "get", "my/duties/").json()
            return [row["title"] for row in body["member_open"]], body["open_count"]

        evening = make_session(self.dept, day=future_day(4), title="Zeltlager")
        config = configure(evening, mode="opt_in", staff_request=False)
        foreign = make_session(self.other_dept, day=future_day(4), title="Fremd")
        configure(foreign, mode="opt_in", staff_request=False)
        self.assertEqual(listed(), ([], 1))  # no linked member: only the staff question
        member = link_member(self.anna, self.dept)
        # The service asked for as staff is not counted a second time.
        self.assertEqual(listed(), (["Zeltlager"], 2))
        self.assertEqual(listed(self.bert), ([], 1))

        config.mode = "opt_out"  # expected without an answer
        config.save()
        self.assertEqual(listed(), ([], 1))
        config.mode, config.portal_visible = "opt_in", False
        config.save()
        self.assertEqual(listed(), ([], 1))
        config.portal_visible = True
        config.save()
        TrainingSession.objects.filter(pk=evening.pk).update(restricted=True)
        self.assertEqual(listed(), ([], 1))
        TrainingSession.objects.filter(pk=evening.pk).update(restricted=False)
        service.set_registration(evening.pk, member.pk, "registered", actor=None, source="staff")
        self.assertEqual(listed(), ([], 1))

    def test_unconfirmed_link_shows_nothing(self):
        configure(make_session(self.dept, day=future_day(4)), mode="opt_in", staff_request=False)
        link_member(self.anna, self.dept)
        AccountLink.objects.filter(user=self.anna).update(status="pending")
        self.assertEqual(self.call(self.anna, "get", "my/duties/").json()["member_open"], [])

    def test_one_person_is_asked_in_one_place(self):
        member = link_member(self.anna, self.dept)
        own = f"my/sessions/?person={member.pk}"
        self.assertEqual(self.call(self.anna, "get", own).json()["sessions"], [])
        rows = self.call(self.planner, "get", f"participation/sessions/{self.session.pk}/registrations/").json()
        self.assertTrue(rows["members"][0]["asked_as_staff"])
        self.assertEqual(rows["counts"]["expected"], 0)
        service.set_registration(self.session.pk, member.pk, "cancelled", actor=None, source="staff")
        service.set_registration(self.session.pk, member.pk, "registered", actor=None, source="staff")
        self.assertEqual(len(self.call(self.anna, "get", own).json()["sessions"]), 1)
        self.assertEqual(self.call(self.anna, "get", "my/duties/").json()["duties"], [])


class StaffResponsesTests(ApiCase):
    def url(self, user=None):
        base = f"participation/sessions/{self.session.pk}/staff-responses/"
        return f"{base}{user.pk}/" if user else base

    def test_rights(self):
        self.assertStatuses("get", self.url(), None, anonymous=401, portal=403, stranger=403, buyer=403, reader=200)
        self.assertStatuses(
            "put",
            self.url(self.anna),
            {"state": "yes"},
            anonymous=401,
            portal=403,
            stranger=403,
            reader=403,
            anna=403,
            planner=200,
        )

    def test_reasons_are_for_planners(self):
        set_staff_response(
            self.session.pk, self.anna.pk, "no", actor=self.anna, reason_category="krankheit", reason_note="Grippe"
        )
        planner = self.call(self.planner, "get", self.url()).json()
        row = next(p for p in planner["people"] if p["user_id"] == self.anna.pk)
        self.assertEqual((row["reason_category"], row["reason_note"]), ("krankheit", "Grippe"))
        text = self.call(self.reader, "get", self.url()).content.decode()
        self.assertNotIn("krankheit", text)
        self.assertNotIn("Grippe", text)

    def test_planner_records_an_answer(self):
        body = self.call(self.planner, "put", self.url(self.anna), {"state": "no"}).json()
        self.assertEqual(body["counts"], {"yes": 0, "no": 1, "open": 1, "total": 2})
        self.assertEqual(StaffResponse.objects.get().source, "staff")
        refused = self.call(self.planner, "put", self.url(self.buyer), {"state": "yes"})
        self.assertEqual((refused.status_code, refused.json()["code"]), (422, "not_asked"))

    def test_ask_again_reaches_only_open_answers_and_once_an_hour(self):
        set_staff_response(self.session.pk, self.anna.pk, "yes", actor=self.anna)
        url = f"participation/sessions/{self.session.pk}/request-response/"
        self.assertStatuses("post", url, {"audience": "staff"}, anonymous=401, portal=403, anna=403, stranger=403)
        with self.signals(staff_asked) as seen:
            response = self.call(self.planner, "post", url, {"audience": "staff"})
        self.assertEqual((response.status_code, response.json()["asked"]), (200, 1))
        self.assertEqual((seen[0]["user_ids"], seen[0]["reason"]), ([self.bert.pk], "asked"))
        self.assertEqual(self.call(self.planner, "post", url, {"audience": "staff"}).status_code, 429)
        # The members have their own limit.
        self.assertEqual(self.call(self.planner, "post", url).status_code, 200)

    def test_answers_count_as_news(self):
        news = f"participation/sessions/news/?ids={self.session.pk}"
        set_staff_response(self.session.pk, self.anna.pk, "yes", actor=self.anna)
        self.assertEqual(self.call(self.planner, "get", news).json()["sessions"], {str(self.session.pk): 1})
        self.assertEqual(self.call(self.anna, "get", news).json()["sessions"], {})


class ConfigTests(ApiCase):
    def put(self, body, user=None):
        self.config.refresh_from_db()
        body = {"revision": self.config.revision, **body}
        return self.call(user or self.planner, "put", f"participation/sessions/{self.session.pk}/config/", body)

    def test_choose_people_and_ask_the_new_ones(self):
        circle = StaffCircle.objects.create(name="Führung", department=self.dept)
        circle.users.add(self.anna, self.planner)
        with self.signals(staff_asked) as seen:
            response = self.put({"staff_circles": [circle.pk], "reminders": {"open": [24, 72, 24], "start": []}})
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["staff_circles"], [circle.pk])
        self.assertEqual(response.json()["effective"]["reminders"], {"open": [72, 24], "start": []})
        self.assertEqual([(s["user_ids"], s["reason"]) for s in seen], [([self.planner.pk], "added")])
        with self.signals(staff_asked) as seen:
            self.put({"public_note": "Hallo"})
        self.assertEqual(seen, [])

    def test_hide_and_show(self):
        sync_linked_service(self.session)
        response = self.put({"restricted": True, "staff_users": [self.anna.pk]})
        self.assertTrue(response.json()["restricted"])
        self.assertTrue(Service.objects.get().restricted)
        self.assertEqual(
            self.call(self.reader, "get", f"participation/sessions/{self.session.pk}/config/").status_code, 404
        )
        with self.signals(session_published) as seen:
            self.put({"restricted": False})
        self.assertEqual([s["members_only"] for s in seen], [True])
        self.assertFalse(Service.objects.get().restricted)

    def test_a_service_with_registrations_cannot_be_hidden(self):
        member = make_member(self.dept)
        configure(self.session, mode="opt_in")
        service.set_registration(self.session.pk, member.pk, "registered", actor=None, source="staff")
        self.assertIn("restricted", self.put({"restricted": True}).json())

    def test_invalid_values(self):
        foreign = StaffCircle.objects.create(name="Nord", department=self.other_dept)
        late = service.session_start(self.session) + timedelta(hours=1)
        for body in (
            {"staff_circles": [foreign.pk]},
            {"staff_users": [self.stranger.pk]},
            {"staff_response_closes_at": late.isoformat()},
            {"reminders": {"open": [400], "start": []}},
            {"reminders": {"open": [1, 2, 3, 4, 5, 6, 7], "start": []}},
            {"reminders": {"open": ["1"], "start": []}},
            {"reminders": {"open": []}},
        ):
            self.assertEqual(self.put(body).status_code, 400, body)
        self.assertEqual(self.put({"staff_users": []}, user=self.anna).status_code, 403)


class DefaultsTests(ApiCase):
    def setUp(self):
        super().setUp()
        self.chief = make_staff("chef")
        for name in ("can_access_all_departments", "can_manage_training"):
            self.chief.user_permissions.add(Permission.objects.get(codename=name))

    def test_rights(self):
        body = {"values": {"staff_request": True}, "version": 0}
        self.assertStatuses("get", "participation/defaults/", None, anonymous=401, portal=403, anna=403, planner=200)
        for scope, planner, chief in ((self.dept.pk, 200, 409), (self.other_dept.pk, 403, 200), ("org", 403, 200)):
            self.assertStatuses(
                "put",
                f"participation/defaults/{scope}/",
                body,
                anonymous=401,
                portal=403,
                anna=403,
                planner=planner,
                chief=chief,
            )

    def test_department_inherits_until_it_has_own_values(self):
        def rows():
            data = self.call(self.planner, "get", "participation/defaults/").json()
            return data["organization"], data["departments"]

        organization, departments = rows()
        self.assertEqual([d["name"] for d in departments], ["Mitte"])
        self.assertFalse(
            organization["editable"] or departments[0]["own"] or departments[0]["effective"]["staff_request"]
        )
        values = {"staff_request": True, "reminders_open": [24, 72], "quiet_from": "22:00"}
        self.call(self.chief, "put", "participation/defaults/org/", {"values": values, "version": 0})
        effective = rows()[1][0]["effective"]
        self.assertEqual((effective["staff_request"], effective["reminders_open"]), (True, [72, 24]))
        own = {"values": {"staff_request": False}, "version": 0}
        self.call(self.planner, "put", f"participation/defaults/{self.dept.pk}/", own)
        effective = rows()[1][0]["effective"]
        # A new row starts with the inherited values.
        self.assertEqual((effective["staff_request"], effective["quiet_from"]), (False, "22:00"))
        self.assertEqual(
            self.call(self.planner, "put", f"participation/defaults/{self.dept.pk}/", own).status_code, 409
        )
        self.call(self.planner, "put", f"participation/defaults/{self.dept.pk}/", {"values": None, "version": 1})
        self.assertTrue(rows()[1][0]["effective"]["staff_request"])

    def test_invalid_values(self):
        for values in ({"reminders_start": [0]}, {"reminders_open": list(range(1, 9))}, {"mode": "x"}):
            response = self.call(
                self.planner, "put", f"participation/defaults/{self.dept.pk}/", {"values": values, "version": 0}
            )
            self.assertEqual(response.status_code, 400, values)
        response = self.call(self.chief, "put", "participation/defaults/org/", {"values": None, "version": 0})
        self.assertEqual(response.status_code, 400)


class CircleTests(ApiCase):
    def body(self, **kw):
        return {"department": self.dept.pk, "name": "Führung", "users": [self.anna.pk], "roles": [], **kw}

    def test_rights(self):
        url = f"participation/circles/?department={self.dept.pk}"
        self.assertStatuses("get", url, None, anonymous=401, portal=403, anna=403, stranger=403, planner=200)
        self.assertStatuses(
            "post",
            "participation/circles/",
            self.body(),
            anonymous=401,
            portal=403,
            anna=403,
            stranger=403,
            planner=201,
        )
        circle = StaffCircle.objects.get()
        change = {**self.body(name="Leitung"), "version": 1}
        self.assertStatuses(
            "put",
            f"participation/circles/{circle.pk}/",
            change,
            anonymous=401,
            portal=403,
            anna=404,
            stranger=404,
            planner=200,
        )

    def test_people_and_roles_to_choose_from(self):
        private = make_role("privat-123", "orders.view_order")
        PersonalPermissionSet.objects.create(user=self.anna, department=self.dept, group=private)
        self.anna.department_roles.get().groups.add(private)
        data = self.call(self.planner, "get", f"participation/circles/?department={self.dept.pk}").json()
        self.assertEqual([r["name"] for r in data["roles"]], ["Bestellung", "Betreuung", "Lesen", "Planung"])
        self.assertNotIn(self.stranger.pk, [p["id"] for p in data["people"]])
        self.assertEqual(data["default_member_ids"], sorted([self.anna.pk, self.bert.pk]))

    def test_roles_people_default_and_archive(self):
        first = self.call(self.planner, "post", "participation/circles/", self.body(is_default=True)).json()
        self.assertEqual(first["member_ids"], [self.anna.pk])
        second = self.call(
            self.planner,
            "post",
            "participation/circles/",
            self.body(name="Lesende", users=[], roles=[self.reading.pk], is_default=True),
        ).json()
        self.assertEqual(second["member_ids"], [self.reader.pk])
        self.assertFalse(StaffCircle.objects.get(pk=first["id"]).is_default)
        url = f"participation/circles/{second['id']}/"
        change = {**self.body(name="Lesende", is_default=True, archived=True), "version": second["version"]}
        archived = self.call(self.planner, "put", url, change).json()
        self.assertEqual((archived["archived"], archived["is_default"]), (True, False))
        self.assertEqual(self.call(self.planner, "put", url, change).status_code, 409)

    def test_refused_input(self):
        self.call(self.planner, "post", "participation/circles/", self.body())
        for change in (
            {"name": "führung"},
            {"name": "<b>x</b>"},
            {"name": "Neu", "users": [self.stranger.pk]},
            {"name": "Neu", "roles": [make_role("Unbenutzt").pk]},
        ):
            response = self.call(self.planner, "post", "participation/circles/", self.body(**change))
            self.assertEqual(response.status_code, 400, change)


class ServiceBookTests(ApiCase):
    def setUp(self):
        super().setUp()
        sync_linked_service(self.session)
        self.entry = Service.objects.get()
        set_staff_response(self.session.pk, self.anna.pk, "no", actor=self.anna, reason_category="krankheit")
        set_staff_response(self.session.pk, self.bert.pk, "yes", actor=self.bert)

    def test_board_shows_the_answer_but_never_the_reason(self):
        response = self.call(self.bert, "get", f"servicebook/services/{self.entry.pk}/attendance_board/")
        rows = {row["id"]: row["response"] for row in response.json()["staff"]}
        self.assertEqual((rows[self.anna.pk], rows[self.bert.pk], rows[self.reader.pk]), ("no", "yes", None))
        self.assertNotIn("krankheit", response.content.decode())

    def test_take_over_declined_answers_only_on_request(self):
        url = f"servicebook/services/{self.entry.pk}/registrations/apply-excused/"
        self.assertStatuses("post", url, {"kind": "staff"}, anonymous=401, portal=403, reader=403, stranger=404)
        preview = self.call(self.bert, "post", url, {"kind": "staff", "dry_run": True}).json()
        self.assertEqual([row["user_id"] for row in preview["apply"]], [self.anna.pk])
        self.assertFalse(StaffAttendance.objects.exists())
        done = self.call(self.bert, "post", url, {"kind": "staff"}).json()
        self.assertEqual(done["applied"], 1)
        self.assertEqual(StaffAttendance.objects.get().state, "E")
        again = self.call(self.bert, "post", url, {"kind": "staff"}).json()
        self.assertEqual((again["applied"], again["skipped"][0]["reason"]), (0, "has_attendance"))

    def test_person_recorded_as_participant_is_left_alone(self):
        member = link_member(self.anna, self.dept)
        Attendance.objects.create(service=self.entry, person=member, state="A")
        url = f"servicebook/services/{self.entry.pk}/registrations/apply-excused/"
        done = self.call(self.bert, "post", url, {"kind": "staff"}).json()
        self.assertEqual((done["applied"], done["skipped"][0]["reason"]), (0, "counted_as_member"))


class FrozenTests(ApiCase):
    def test_started_service(self):
        TrainingSession.objects.filter(pk=self.session.pk).update(date=timezone.localdate() - timedelta(days=1))
        response = self.call(self.anna, "put", f"my/duties/{self.session.pk}/response/", {"state": "yes"})
        self.assertEqual((response.status_code, response.json()["code"]), (422, "deadline_passed"))
        self.assertFalse(SessionParticipation.objects.get().staff_requested_at)
