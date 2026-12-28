"""Issue #76: a child in two groups is reached by sessions of either group, and only once."""

from django.test import TestCase

from departments.models import Department
from members.models import Group, GroupPolicy
from participation import service
from participation.changes import target_member_ids
from participation.eligibility import evaluate_members
from participation.views import target_members

from .helpers import future_day, make_member, make_session
from .test_rules import rule


class MultipleGroupsTargetTests(TestCase):
    def setUp(self):
        self.dept = Department.objects.create(name="Mitte", code="mg-mitte")
        GroupPolicy.objects.create(department=self.dept, allow_multiple_groups=True)
        self.dienst = Group.objects.create(name="Dienstbetrieb", department=self.dept)
        self.spange = Group.objects.create(name="Leistungsspange", department=self.dept)
        self.mia = make_member(self.dept, "Mia", groups=[self.dienst, self.spange])
        self.ben = make_member(self.dept, "Ben", group=self.dienst)

    def test_sessions_of_either_group_reach_the_child(self):
        x = make_session(self.dept, day=future_day(5), groups=[self.dienst])
        y = make_session(self.dept, day=future_day(6), groups=[self.spange])
        self.assertIn(self.mia, list(target_members(x)))
        self.assertEqual(list(target_members(y)), [self.mia])
        self.assertTrue(service.is_target_member(y, self.mia.pk))
        self.assertFalse(service.is_target_member(y, self.ben.pk))
        self.assertEqual(set(service.target_sessions_for(self.mia)), {x, y})

    def test_a_session_for_both_groups_lists_the_child_once(self):
        both = make_session(self.dept, day=future_day(5), groups=[self.dienst, self.spange])
        names = [m.name for m in target_members(both)]
        self.assertEqual(names.count("Mia"), 1)
        self.assertEqual(target_member_ids(both), {self.mia.pk, self.ben.pk})

    def test_group_rule_holds_through_any_of_the_groups(self):
        only_spange = rule({"kind": "group", "op": "in", "values": [self.spange.pk]})
        results = evaluate_members(only_spange, [self.mia.pk, self.ben.pk], future_day(5))
        self.assertTrue(results[self.mia.pk].ok)
        self.assertFalse(results[self.ben.pk].ok)
