"""Membership movements: joins, stage changes, transfers and exits. Fictional data."""

from datetime import date

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.test import TestCase
from rest_framework.exceptions import ValidationError
from rest_framework.test import APITestCase

from departments.models import Department, UserDepartmentRole
from members.models import Member, Status
from membership.models import MembershipEvent
from membership.services import lifecycle

User = get_user_model()
Kind = MembershipEvent.Kind


def role(user, department, *codenames):
    group = Group.objects.create(name=f"{user.username}-{department.code}")
    group.permissions.add(*Permission.objects.filter(codename__in=codenames))
    UserDepartmentRole.objects.create(user=user, department=department).groups.add(group)


class LifecycleServiceTests(TestCase):
    def setUp(self):
        self.mitte = Department.objects.create(name="Mitte", code="lc-mitte")
        self.nord = Department.objects.create(name="Nord", code="lc-nord")
        self.active = Status.objects.create(name="Aktiv")
        self.trial = Status.objects.create(name="Anwärter", category=Status.Category.TRIAL)
        self.member = Member.objects.create(name="Mia", lastname="Muster", joined=date(2024, 3, 1), status=self.trial)
        self.member.departments.add(self.mitte)

    def test_admit_writes_one_join_per_department(self):
        self.member.departments.add(self.nord)
        lifecycle.admit(self.member)
        events = MembershipEvent.objects.filter(member=self.member)
        self.assertEqual({e.department_id for e in events}, {self.mitte.pk, self.nord.pk})
        self.assertTrue(all(e.kind == Kind.JOINED_NEW and e.date == date(2024, 3, 1) for e in events))

    def test_admit_rejects_an_exit_kind(self):
        with self.assertRaises(ValidationError):
            lifecycle.admit(self.member, kind=Kind.EXIT_EA)

    def test_unchanged_status_logs_nothing(self):
        self.assertEqual(lifecycle.record_stage_change(self.member, from_status=self.trial), [])

    def test_stage_change_keeps_both_statuses(self):
        self.member.status = self.active
        self.member.save()
        (event,) = lifecycle.record_stage_change(self.member, from_status=self.trial)
        self.assertEqual(
            (event.kind, event.from_status, event.to_status), (Kind.STAGE_CHANGED, self.trial, self.active)
        )

    def test_exit_with_reason_sets_left_at_and_logs_the_movement(self):
        lifecycle.record_exit(self.member, left_at=date(2026, 6, 30), kind=Kind.EXIT_OTHER, exit_reason="relocation")
        self.member.refresh_from_db()
        self.assertEqual(self.member.left_at, date(2026, 6, 30))
        event = MembershipEvent.objects.get(member=self.member)
        self.assertEqual(
            (event.kind, event.exit_reason, event.date), (Kind.EXIT_OTHER, "relocation", date(2026, 6, 30))
        )

    def test_reason_only_belongs_to_other_exits(self):
        with self.assertRaises(ValidationError):
            lifecycle.record_exit(self.member, left_at=date(2026, 6, 30), kind=Kind.EXIT_EA, exit_reason="school")
        self.member.refresh_from_db()
        self.assertIsNone(self.member.left_at)

    def test_redating_replaces_and_withdrawing_removes_the_exit(self):
        lifecycle.record_exit(self.member, left_at=date(2026, 6, 30), kind=Kind.EXIT_EA)
        lifecycle.record_exit(self.member, left_at=date(2026, 7, 31), kind=Kind.EXIT_EA)
        self.assertEqual(
            list(MembershipEvent.objects.filter(member=self.member).values_list("date", flat=True)), [date(2026, 7, 31)]
        )
        lifecycle.record_exit(self.member, left_at=None)
        self.assertFalse(MembershipEvent.objects.filter(member=self.member).exists())

    def test_department_move_is_a_transfer(self):
        events = lifecycle.record_department_changes(self.member, added={self.nord.pk}, removed={self.mitte.pk})
        self.assertEqual(
            {(e.department_id, e.kind) for e in events},
            {(self.nord.pk, Kind.JOINED_OTHER_ORG), (self.mitte.pk, Kind.EXIT_OTHER)},
        )


class JoinAndExitFromTheFormTests(TestCase):
    """The member form edits the dates; the logged movements follow them."""

    def setUp(self):
        self.mitte = Department.objects.create(name="Mitte", code="lf-mitte")
        self.nord = Department.objects.create(name="Nord", code="lf-nord")
        self.member = Member.objects.create(name="Mia", lastname="Muster", joined=date(2024, 3, 1))
        self.member.departments.add(self.mitte)

    def joins(self):
        return list(
            MembershipEvent.objects.filter(member=self.member, kind__in=MembershipEvent.JOIN_KINDS)
            .order_by("date")
            .values_list("kind", "date")
        )

    def test_new_join_date_moves_the_logged_join(self):
        lifecycle.admit(self.member)
        self.member.joined = date(2024, 2, 1)
        lifecycle.record_join_date(self.member, previous_joined=date(2024, 3, 1))
        self.assertEqual(self.joins(), [(Kind.JOINED_NEW, date(2024, 2, 1))])

    def test_kind_can_be_changed_without_a_new_date(self):
        lifecycle.admit(self.member)
        lifecycle.record_join_date(self.member, previous_joined=date(2024, 3, 1), kind=Kind.JOINED_FROM_KF)
        self.assertEqual(self.joins(), [(Kind.JOINED_FROM_KF, date(2024, 3, 1))])

    def test_older_member_without_join_gets_one_when_the_kind_is_chosen(self):
        lifecycle.record_join_date(self.member, previous_joined=date(2024, 3, 1), kind=Kind.JOINED_OTHER_ORG)
        self.assertEqual(self.joins(), [(Kind.JOINED_OTHER_ORG, date(2024, 3, 1))])

    def test_unchanged_date_without_kind_logs_nothing(self):
        lifecycle.record_join_date(self.member, previous_joined=date(2024, 3, 1))
        self.assertEqual(self.joins(), [])

    def test_removed_join_date_removes_the_join_but_keeps_transfers(self):
        lifecycle.admit(self.member)
        lifecycle.record_department_changes(self.member, added={self.nord.pk}, removed=set(), on=date(2025, 5, 1))
        self.member.joined = None
        lifecycle.record_join_date(self.member, previous_joined=date(2024, 3, 1))
        self.assertEqual(self.joins(), [(Kind.JOINED_OTHER_ORG, date(2025, 5, 1))])

    def test_rejects_an_exit_as_join_kind(self):
        with self.assertRaises(ValidationError):
            lifecycle.record_join_date(self.member, previous_joined=None, kind=Kind.EXIT_EA)

    def test_sync_exit_logs_kind_and_reason_once(self):
        lifecycle.sync_exit(self.member, left_at=date(2026, 6, 30), kind=Kind.EXIT_OTHER, exit_reason="school")
        first = MembershipEvent.objects.get(member=self.member)
        lifecycle.sync_exit(self.member, left_at=date(2026, 6, 30), kind=Kind.EXIT_OTHER, exit_reason="school")
        self.assertEqual(MembershipEvent.objects.get(member=self.member).pk, first.pk)

    def test_sync_exit_changes_the_kind(self):
        lifecycle.sync_exit(self.member, left_at=date(2026, 6, 30))
        lifecycle.sync_exit(self.member, left_at=date(2026, 6, 30), kind=Kind.EXIT_EA)
        self.assertEqual(
            list(MembershipEvent.objects.filter(member=self.member).values_list("kind", flat=True)), [Kind.EXIT_EA]
        )

    def test_sync_exit_leaves_an_older_unlogged_leave_alone(self):
        self.member.left_at = date(2025, 6, 30)
        self.member.save()
        lifecycle.sync_exit(self.member, left_at=date(2025, 6, 30))
        self.assertFalse(MembershipEvent.objects.filter(member=self.member).exists())
        lifecycle.sync_exit(self.member, left_at=date(2025, 6, 30), kind=Kind.EXIT_EA)
        self.assertEqual(MembershipEvent.objects.get(member=self.member).kind, Kind.EXIT_EA)

    def test_sync_exit_without_any_leave_does_nothing(self):
        lifecycle.sync_exit(self.member, left_at=None)
        self.assertFalse(MembershipEvent.objects.filter(member=self.member).exists())


class MemberApiMovementTests(APITestCase):
    def setUp(self):
        self.mitte = Department.objects.create(name="Mitte", code="lca-mitte")
        self.nord = Department.objects.create(name="Nord", code="lca-nord")
        self.active = Status.objects.create(name="Aktiv")
        self.passive = Status.objects.create(name="Passiv", category=Status.Category.PASSIVE)
        self.member = Member.objects.create(name="Mia", lastname="Muster", joined=date(2022, 1, 1), status=self.active)
        self.member.departments.add(self.mitte)
        self.leader = User.objects.create_user("leiter", password="x")
        role(self.leader, self.mitte, "view_member", "change_member", "add_member")
        self.client.force_authenticate(self.leader)

    def test_leave_endpoint_records_kind_and_reason(self):
        response = self.client.post(
            f"/api/v1/members/{self.member.pk}/leave/",
            {"left_at": "2026-09-30", "kind": "exit_other", "exit_reason": "school"},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.content)
        event = MembershipEvent.objects.get(member=self.member)
        self.assertEqual((event.kind, event.exit_reason, event.created_by), (Kind.EXIT_OTHER, "school", self.leader))

    def test_leave_endpoint_without_kind_stays_compatible(self):
        response = self.client.post(
            f"/api/v1/members/{self.member.pk}/leave/", {"left_at": "2026-09-30"}, format="json"
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(MembershipEvent.objects.get(member=self.member).kind, Kind.EXIT_OTHER)

    def test_editing_the_status_logs_a_stage_change(self):
        response = self.client.patch(f"/api/v1/members/{self.member.pk}/", {"status": self.passive.pk}, format="json")
        self.assertEqual(response.status_code, 200, response.content)
        event = MembershipEvent.objects.get(member=self.member)
        self.assertEqual(
            (event.kind, event.from_status, event.to_status), (Kind.STAGE_CHANGED, self.active, self.passive)
        )

    def test_status_of_another_department_is_rejected(self):
        foreign = Status.objects.create(name="Nord-Stufe", department=self.nord)
        response = self.client.patch(f"/api/v1/members/{self.member.pk}/", {"status": foreign.pk}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("status", response.json())

    def test_creating_a_member_with_join_date_records_the_join(self):
        response = self.client.post(
            f"/api/v1/members/?department={self.mitte.pk}",
            {"name": "Ben", "lastname": "Beispiel", "joined": "2026-04-01"},
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        event = MembershipEvent.objects.get(member_id=response.json()["id"])
        self.assertEqual(
            (event.kind, event.department_id, event.date), (Kind.JOINED_NEW, self.mitte.pk, date(2026, 4, 1))
        )

    def test_creating_a_member_with_join_kind_records_that_kind(self):
        response = self.client.post(
            f"/api/v1/members/?department={self.mitte.pk}",
            {"name": "Ben", "lastname": "Beispiel", "joined": "2026-04-01", "join_kind": "joined_from_kf"},
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        event = MembershipEvent.objects.get(member_id=response.json()["id"])
        self.assertEqual((event.kind, event.created_by), (Kind.JOINED_FROM_KF, self.leader))

    def test_creating_a_former_member_records_join_and_exit(self):
        response = self.client.post(
            f"/api/v1/members/?department={self.mitte.pk}",
            {
                "name": "Ben",
                "lastname": "Beispiel",
                "joined": "2020-04-01",
                "left_at": "2026-02-01",
                "exit_kind": "exit_ea",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        member = Member.objects.get(pk=response.json()["id"])
        self.assertEqual(member.left_at, date(2026, 2, 1))
        self.assertEqual(
            set(member.membership_events.values_list("kind", "date")),
            {(Kind.JOINED_NEW, date(2020, 4, 1)), (Kind.EXIT_EA, date(2026, 2, 1))},
        )

    def test_invalid_join_kind_is_rejected(self):
        response = self.client.post(
            f"/api/v1/members/?department={self.mitte.pk}",
            {"name": "Ben", "lastname": "Beispiel", "joined": "2026-04-01", "join_kind": "exit_ea"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("join_kind", response.json())

    def test_editing_the_join_date_moves_the_join(self):
        lifecycle.admit(self.member)
        response = self.client.patch(
            f"/api/v1/members/{self.member.pk}/",
            {"joined": "2021-09-01", "join_kind": "joined_other_org"},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(
            list(self.member.membership_events.values_list("kind", "date")),
            [(Kind.JOINED_OTHER_ORG, date(2021, 9, 1))],
        )

    def test_leave_date_in_the_form_logs_the_exit_with_reason(self):
        response = self.client.patch(
            f"/api/v1/members/{self.member.pk}/",
            {"left_at": "2026-09-30", "exit_kind": "exit_other", "exit_reason": "relocation"},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.content)
        event = MembershipEvent.objects.get(member=self.member)
        self.assertEqual(
            (event.kind, event.exit_reason, event.date), (Kind.EXIT_OTHER, "relocation", date(2026, 9, 30))
        )
        detail = self.client.get(f"/api/v1/members/{self.member.pk}/").json()
        self.assertEqual(
            detail["movement"], {"join_kind": None, "exit_kind": "exit_other", "exit_reason": "relocation"}
        )

    def test_rejected_exit_keeps_the_whole_form_unsaved(self):
        response = self.client.patch(
            f"/api/v1/members/{self.member.pk}/",
            {"name": "Geändert", "left_at": "2026-09-30", "exit_kind": "exit_ea", "exit_reason": "school"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.member.refresh_from_db()
        self.assertEqual((self.member.name, self.member.left_at), ("Mia", None))
        self.assertFalse(MembershipEvent.objects.filter(member=self.member).exists())

    def test_saving_the_form_unchanged_keeps_the_logged_exit(self):
        lifecycle.record_exit(self.member, left_at=date(2026, 9, 30), kind=Kind.EXIT_EA)
        event = MembershipEvent.objects.get(member=self.member)
        response = self.client.patch(
            f"/api/v1/members/{self.member.pk}/", {"left_at": "2026-09-30", "exit_kind": "exit_ea"}, format="json"
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(MembershipEvent.objects.get(member=self.member).pk, event.pk)


class MemberFormMovementRightsTests(APITestCase):
    """Movement choices in the member form: anonymous, missing right, foreign department, allowed."""

    def setUp(self):
        self.mitte = Department.objects.create(name="Mitte", code="lfr-mitte")
        self.nord = Department.objects.create(name="Nord", code="lfr-nord")
        self.member = Member.objects.create(name="Mia", lastname="Muster", joined=date(2022, 1, 1))
        self.member.departments.add(self.mitte)
        self.url = f"/api/v1/members/{self.member.pk}/"
        self.body = {"left_at": "2026-09-30", "exit_kind": "exit_ea"}

    def user(self, name, department, *codenames):
        user = User.objects.create_user(name, password="x")
        role(user, department, *codenames)
        return user

    def assert_untouched(self):
        self.member.refresh_from_db()
        self.assertIsNone(self.member.left_at)
        self.assertFalse(MembershipEvent.objects.filter(member=self.member).exists())

    def test_anonymous_is_rejected(self):
        self.assertIn(self.client.patch(self.url, self.body, format="json").status_code, (401, 403))
        self.assert_untouched()

    def test_reader_cannot_log_an_exit(self):
        self.client.force_authenticate(self.user("leser", self.mitte, "view_member"))
        self.assertEqual(self.client.patch(self.url, self.body, format="json").status_code, 403)
        self.assert_untouched()

    def test_foreign_department_cannot_reach_the_member(self):
        self.client.force_authenticate(self.user("nord", self.nord, "view_member", "change_member"))
        self.assertEqual(self.client.patch(self.url, self.body, format="json").status_code, 404)
        self.assert_untouched()

    def test_editor_logs_the_exit(self):
        self.client.force_authenticate(self.user("leiter", self.mitte, "view_member", "change_member"))
        self.assertEqual(self.client.patch(self.url, self.body, format="json").status_code, 200)
        self.assertEqual(MembershipEvent.objects.get(member=self.member).kind, Kind.EXIT_EA)
