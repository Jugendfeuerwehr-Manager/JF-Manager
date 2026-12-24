"""PART-05.1: who is asked, one question per person, and the answers of the staff (issue #57)."""

from datetime import timedelta

from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from participation import service
from participation.audience import asked_ids, audience_ids, members_asked_as_staff, sessions_for_staff
from participation.copying import copy_configuration
from participation.models import ParticipationDefaults, StaffCircle, StaffResponse
from participation.service import ParticipationError, session_start
from participation.staff_responses import count_states, responses_for, set_staff_response, staff_deadline
from training.models import TrainingSession, TrainingTemplate

from .helpers import configure, future_day, make_session
from .staff_helpers import StaffWorld, link_member, make_staff


class AudienceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        StaffWorld.build(cls)

    def setUp(self):
        self.session = make_session(self.dept, day=future_day(10))
        self.config = configure(self.session, staff_request=True)

    def circle(self, name="Führung", users=(), roles=(), department=None, **kw):
        circle = StaffCircle.objects.create(name=name, department=department or self.dept, **kw)
        circle.users.set(users)
        circle.roles.set(roles)
        return circle

    def assertAudience(self, *expected):
        """Both directions follow the same rules: one service -> people, one person -> services."""
        ids = {user.pk for user in expected}
        self.assertEqual(audience_ids(self.session, self.config), ids)
        for user in (self.planner, self.anna, self.bert, self.reader, self.buyer, self.stranger):
            found = sessions_for_staff(user).filter(pk=self.session.pk).exists()
            self.assertEqual(found, user.pk in ids, user.username)

    def test_built_in_circle_is_everybody_recording_attendance(self):
        self.assertAudience(self.anna, self.bert)

    def test_default_circle_replaces_the_built_in_one_only_when_filled(self):
        circle = self.circle(name="Betreuende", is_default=True)
        self.assertAudience(self.anna, self.bert)
        circle.users.add(self.reader)
        self.assertAudience(self.reader)
        circle.roles.add(self.planning)
        self.assertAudience(self.reader, self.planner)
        circle.archived_at = timezone.now()
        circle.save()
        self.assertAudience(self.anna, self.bert)

    def test_only_one_active_default_circle(self):
        self.circle(is_default=True)
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.circle(name="Zweiter", is_default=True)

    def test_circles_and_people_add_up(self):
        self.config.staff_circles.add(self.circle(users=[self.planner]))
        self.assertAudience(self.planner)
        self.config.staff_users.add(self.buyer)
        self.assertAudience(self.planner, self.buyer)

    def test_foreign_people_and_former_staff_are_not_reached(self):
        self.config.staff_circles.add(self.circle(users=[self.planner, self.stranger]))
        self.config.staff_users.add(self.stranger, self.anna)
        self.assertAudience(self.planner, self.anna)
        self.anna.department_roles.all().delete()
        self.assertAudience(self.planner)
        self.planner.is_active = False
        self.planner.save()
        self.assertEqual(audience_ids(self.session, self.config), set())

    def test_global_right_counts_only_with_a_role_in_the_department(self):
        chief = make_staff("chef")
        chief.groups.add(self.care)
        self.assertNotIn(chief.pk, audience_ids(self.session, self.config))
        self.assertFalse(sessions_for_staff(chief).exists())
        chief.department_roles.create(department=self.dept)
        self.assertIn(chief.pk, audience_ids(self.session, self.config))
        self.assertTrue(sessions_for_staff(chief).exists())

    def test_nobody_is_asked_until_switched_on(self):
        self.config.staff_request = None
        self.config.save()
        self.assertEqual(asked_ids(self.session), set())
        ParticipationDefaults.objects.create(department=self.dept, staff_request=True)
        self.assertEqual(asked_ids(self.session), {self.anna.pk, self.bert.pk})
        self.config.staff_request = False
        self.config.save()
        self.assertEqual(asked_ids(self.session), set())

    def test_one_person_is_asked_once(self):
        member = link_member(self.anna, self.dept)
        self.assertEqual(members_asked_as_staff(self.session, [member.pk]), {member.pk})
        service.set_registration(self.session.pk, member.pk, "cancelled", actor=None, source="staff")
        self.assertIn(self.anna.pk, asked_ids(self.session))
        service.set_registration(self.session.pk, member.pk, "registered", actor=None, source="staff")
        self.assertEqual(asked_ids(self.session), {self.bert.pk})
        self.assertEqual(members_asked_as_staff(self.session, [member.pk]), set())

    def test_copies_and_templates_keep_the_selection(self):
        circle = self.circle(users=[self.planner])
        self.config.staff_circles.add(circle)
        self.config.staff_users.add(self.anna)
        self.config.reminders = {"open": [24], "start": []}
        self.config.staff_response_closes_at = session_start(self.session) - timedelta(hours=5)
        self.config.save()
        target = make_session(self.dept, day=future_day(17), status="draft")
        copy = copy_configuration(self.session, target)
        self.assertEqual(audience_ids(target, copy), {self.planner.pk, self.anna.pk})
        self.assertEqual((copy.staff_request, copy.reminders), (True, {"open": [24], "start": []}))
        self.assertEqual(session_start(target) - copy.staff_response_closes_at, timedelta(hours=5))

        from participation.templates import session_to_template_participation, template_participation_to_session

        TrainingSession.objects.filter(pk=self.session.pk).update(restricted=True)
        self.session.refresh_from_db()
        template = TrainingTemplate.objects.create(
            title="V", department=self.dept, start_time=self.session.start_time, end_time=self.session.end_time
        )
        session_to_template_participation(self.session, template)
        again = make_session(self.dept, day=future_day(20), status="draft")
        row = template_participation_to_session(template, again)
        again.refresh_from_db()
        self.assertTrue(again.restricted)
        self.assertEqual(audience_ids(again, row), {self.planner.pk, self.anna.pk})


class StaffResponseTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        StaffWorld.build(cls)

    def setUp(self):
        self.session = make_session(self.dept, day=future_day(10))
        self.config = configure(self.session, staff_request=True)

    def answer(self, state, user=None, actor=None, **kw):
        user = user or self.anna
        return set_staff_response(self.session.pk, user.pk, state, actor=actor or user, **kw)

    def assertRefused(self, code, *args, **kw):
        with self.assertRaises(ParticipationError) as caught:
            self.answer(*args, **kw)
        self.assertEqual(caught.exception.code, code)
        return caught.exception

    def test_answer_change_and_repeat(self):
        response, changed = self.answer("no", reason_category="urlaub", reason_note=" Ostsee ")
        self.assertEqual((changed, response.version, response.reason_note), (True, 1, "Ostsee"))
        self.assertEqual((response.source, response.late), ("self", False))
        self.assertFalse(self.answer("no", reason_category="urlaub", reason_note="Ostsee")[1])
        response, changed = self.answer("yes", reason_category="urlaub")
        self.assertEqual((changed, response.version, response.reason_category), (True, 2, ""))
        self.assertEqual(StaffResponse.objects.count(), 1)
        counts = count_states(responses_for(self.session))
        self.assertEqual(counts, {"yes": 1, "no": 0, "open": 1, "total": 2})

    def test_only_people_who_were_asked(self):
        for user in (self.buyer, self.reader, self.stranger):
            self.assertRefused("not_asked", "yes", user=user)

    def test_leaving_the_circle_keeps_the_answer_editable(self):
        self.answer("yes")
        self.config.staff_users.add(self.bert)
        self.assertTrue(self.answer("no")[1])
        self.assertEqual(set(responses_for(self.session)), {self.anna.pk, self.bert.pk})

    def test_deadline_is_soft_and_the_start_is_hard(self):
        due = staff_deadline(self.session, self.config)
        self.assertEqual(session_start(self.session) - due, timedelta(hours=48))
        self.assertFalse(self.answer("yes", now=due)[0].late)
        self.assertTrue(self.answer("no", now=due + timedelta(minutes=1))[0].late)
        self.assertRefused("deadline_passed", "yes", now=session_start(self.session))
        self.assertRefused("deadline_passed", "yes", actor=self.planner, now=session_start(self.session))

    def test_reason_is_demanded_from_the_person_only(self):
        ParticipationDefaults.objects.create(department=self.dept, decline_reason_required=True)
        self.assertRefused("reason_required", "no")
        self.answer("no", reason_category="familie")
        response, _ = self.answer("no", user=self.bert, actor=self.planner)
        self.assertEqual((response.source, response.created_by), ("staff", self.planner))

    def test_invalid_input(self):
        self.assertRefused("invalid", "vielleicht")
        self.assertRefused("invalid", "no", reason_category="quatsch")
        self.assertRefused("invalid", "no", reason_note="x" * 201)

    def test_stale_version(self):
        self.answer("yes", version=0)
        error = self.assertRefused("stale", "no", version=0)
        self.assertEqual((error.status, error.current), (409, {"state": "yes", "version": 1}))

    def test_draft_and_cancelled_services_take_no_answers(self):
        for status in ("draft", "cancelled", "completed"):
            TrainingSession.objects.filter(pk=self.session.pk).update(status=status)
            self.assertRefused("not_open", "yes")
