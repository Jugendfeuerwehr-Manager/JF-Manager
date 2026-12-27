"""Numbers per service in the exercise list equal the ones on the page of the service."""

from rest_framework.test import APIClient

from participation import service

from .helpers import configure, future_day, make_member, make_session
from .test_responses import ResponseTestBase, url

COUNTS = "/api/v1/participation/sessions/counts/"


class AttendanceCountsTests(ResponseTestBase):
    def counts(self, user, *sessions):
        response = self.client_for(user).get(COUNTS, {"ids": ",".join(str(s.pk) for s in sessions)})
        self.assertEqual(response.status_code, 200, response.content)
        return response.json()["sessions"]

    def answer(self, member, target, session=None):
        service.set_registration((session or self.session).pk, member.pk, target, actor=self.planner, source="staff")

    def test_expects_everybody_who_has_not_cancelled_when_people_sign_off(self):
        configure(self.session, mode="opt_out")
        self.answer(self.mia, "cancelled")
        self.answer(self.ole, "registered")
        self.assertEqual(
            self.counts(self.planner, self.session)[str(self.session.pk)],
            {"mode": "opt_out", "coming": 2, "open": 1, "waiting": 0, "places": None},
        )

    def test_counts_only_people_with_a_place_when_people_sign_up(self):
        configure(self.session, mode="opt_in", max_participants=1)
        self.answer(self.mia, "registered")
        self.answer(self.ole, "registered")
        self.assertEqual(
            self.counts(self.planner, self.session)[str(self.session.pk)],
            {"mode": "opt_in", "coming": 1, "open": 1, "waiting": 1, "places": 1},
        )

    def test_equals_the_page_of_the_service(self):
        second = make_session(self.dept, day=future_day(21), groups=[self.group])
        configure(self.session, mode="opt_out")
        configure(second, mode="opt_in")
        self.answer(self.mia, "cancelled")
        self.answer(self.mia, "registered", second)
        # Left the group after answering: still counts with the answer, no longer as silent.
        self.mia.groups.clear()
        counts = self.counts(self.planner, self.session, second)
        for session in (self.session, second):
            page = self.client_for(self.planner).get(url(session, "registrations/")).json()["counts"]
            row = counts[str(session.pk)]
            self.assertEqual(row["coming"], page["seated"] + page["expected"])
            self.assertEqual(row["open"], page["expected"] + page["no_response"])

    def test_further_services_of_the_same_group_cost_few_queries(self):
        sessions = [make_session(self.dept, day=future_day(30 + n), groups=[self.group]) for n in range(6)]
        for session in sessions:
            configure(session, mode="opt_out")
        client = self.client_for(self.planner)
        client.get(COUNTS, {"ids": str(sessions[0].pk)})

        def queries(chosen):
            from django.db import connection
            from django.test.utils import CaptureQueriesContext

            with CaptureQueriesContext(connection) as captured:
                client.get(COUNTS, {"ids": ",".join(str(s.pk) for s in chosen)})
            return len(captured)

        self.assertLessEqual(queries(sessions) - queries(sessions[:1]), 5)

    def test_leaves_out_foreign_drafts_and_hidden_services(self):
        self.assertEqual(self.counts(self.foreign, self.session), {})
        hidden = make_session(self.dept, day=future_day(22), restricted=True)
        self.assertEqual(self.counts(self.planner, hidden), {})
        draft = make_session(self.dept, day=future_day(23), groups=[self.group], status="draft")
        self.assertEqual(list(self.counts(self.planner, draft)), [str(draft.pk)])
        self.assertEqual(self.counts(self.foreign, draft), {})

    def test_needs_a_staff_account_and_valid_ids(self):
        self.assertIn(APIClient().get(COUNTS, {"ids": "1"}).status_code, (401, 403))
        self.assertEqual(self.client_for(self.parent_user).get(COUNTS, {"ids": "1"}).status_code, 403)
        client = self.client_for(self.planner)
        self.assertEqual(client.get(COUNTS, {"ids": "1,x"}).status_code, 400)
        self.assertEqual(client.get(COUNTS, {"ids": ",".join(map(str, range(1, 62)))}).status_code, 400)

    def test_an_account_without_the_right_gets_no_numbers(self):
        from .staff_helpers import make_staff

        self.assertEqual(self.counts(make_staff("ohne-recht", self.dept), self.session), {})

    def test_people_who_do_not_meet_the_requirements_are_not_open(self):
        rule = {"v": 1, "match": "all", "rules": [{"kind": "age", "op": "min", "min": 99}]}
        configure(self.session, mode="opt_in", eligibility=rule)
        self.assertEqual(self.counts(self.planner, self.session)[str(self.session.pk)]["open"], 0)

    def test_new_member_is_open(self):
        configure(self.session, mode="opt_in")
        make_member(self.dept, "Neu", self.group)
        self.assertEqual(self.counts(self.planner, self.session)[str(self.session.pk)]["open"], 4)
