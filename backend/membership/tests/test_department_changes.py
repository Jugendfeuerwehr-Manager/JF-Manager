"""Leaves and department changes against the annual report (issue #80). Fictional data."""

from datetime import date
from io import StringIO
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from rest_framework.exceptions import ValidationError
from rest_framework.test import APITestCase

from departments.models import Department
from members.models import Member, Status
from membership.models import MembershipEvent, StatisticsProfile
from membership.services import annual_report, lifecycle
from membership.tests.test_lifecycle import role

User = get_user_model()
Kind = MembershipEvent.Kind
TODAY = date(2026, 12, 1)
LEFT = date(2026, 6, 30)


class Fixture:
    def setUp(self):
        self.mitte = Department.objects.create(name="Jugend Mitte", code="dc-mitte")
        self.nord = Department.objects.create(name="Jugend Nord", code="dc-nord")
        self.einsatz = Department.objects.create(name="Einsatz", code="dc-einsatz")
        StatisticsProfile.objects.create(department=self.einsatz, org_kind="EA")
        self.band = Department.objects.create(name="Spielmannszug", code="dc-band")
        StatisticsProfile.objects.create(department=self.band, org_kind="SO")
        self.active = Status.objects.create(name="Aktiv")
        self.member = Member.objects.create(
            name="Mia",
            lastname="Muster",
            gender="female",
            birthday=date(2012, 1, 1),
            joined=date(2020, 1, 1),
            status=self.active,
        )
        self.member.departments.add(self.mitte)
        lifecycle.admit(self.member)

    def move(self, *departments, on=TODAY):
        before = set(self.member.departments.values_list("id", flat=True))
        self.member.departments.set(departments)
        after = {department.pk for department in departments}
        lifecycle.record_department_changes(self.member, added=after - before, removed=before - after, on=on)

    def leave(self, on=LEFT, reason="school"):
        lifecycle.record_exit(self.member, left_at=on, exit_reason=reason)

    def log(self, department, kind, on, reason=""):
        return MembershipEvent.objects.create(
            member=self.member, department=department, kind=kind, date=on, exit_reason=reason
        )

    def logged(self):
        return list(
            self.member.membership_events.order_by("date", "pk").values_list("department__code", "kind", "date")
        )

    def exits(self, department, year=2026):
        details = annual_report.compute(department, year)["movement_details"]
        return [(key, line["date"], line["exit_reason"]) for key in ("exit_ea", "exit_other") for line in details[key]]

    def messages(self, department, year=2026):
        return [warning["message"] for warning in annual_report.compute(department, year)["warnings"]]

    def stock(self, department, year=2026):
        return annual_report.compute(department, year)["members"]["total"]


class ReportPerDepartmentTests(Fixture, TestCase):
    def test_leave_after_an_earlier_move_counts_only_in_the_last_department(self):
        self.move(self.nord, on=date(2025, 5, 1))
        self.leave()
        self.assertEqual(self.exits(self.nord), [("exit_other", "2026-06-30", "school")])
        self.assertEqual((self.exits(self.mitte), self.messages(self.mitte)), ([], []))
        self.assertEqual((self.stock(self.mitte, 2024), self.stock(self.mitte, 2025)), (1, 0))
        self.assertEqual((self.stock(self.nord, 2025), self.stock(self.nord, 2026)), (1, 0))
        self.assertTrue(annual_report.compute(self.mitte, 2026)["ok"])

    def test_older_double_exit_after_leaving_counts_once_with_its_reason(self):
        self.leave()
        self.member.departments.set([self.nord])
        self.log(self.nord, Kind.JOINED_OTHER_ORG, TODAY)
        self.log(self.mitte, Kind.EXIT_OTHER, TODAY)
        self.assertEqual(self.exits(self.mitte), [("exit_other", "2026-06-30", "school")])
        self.assertEqual((self.exits(self.nord), self.stock(self.nord, 2025)), ([], 0))
        self.assertEqual(self.messages(self.mitte) + self.messages(self.nord), [])

    def test_older_leave_logged_in_the_new_department_counts_in_the_old_one(self):
        self.member.departments.set([self.nord])
        self.leave()
        self.log(self.nord, Kind.JOINED_OTHER_ORG, TODAY)
        self.log(self.mitte, Kind.EXIT_OTHER, TODAY)
        self.assertEqual(self.exits(self.mitte), [("exit_other", "2026-06-30", "school")])
        self.assertEqual(self.exits(self.nord), [])

    def test_older_leave_without_department_is_found(self):
        self.member.departments.clear()
        self.leave()
        self.member.departments.add(self.mitte)
        self.assertEqual(self.exits(self.mitte), [("exit_other", "2026-06-30", "school")])
        self.assertEqual(self.messages(self.mitte), [])

    def test_older_removed_and_restored_department_counts_no_exit(self):
        self.log(self.mitte, Kind.EXIT_OTHER, TODAY)
        self.log(self.mitte, Kind.JOINED_OTHER_ORG, TODAY)
        data = annual_report.compute(self.mitte, 2026)
        self.assertEqual((self.exits(self.mitte), data["members"]["total"], data["ok"]), ([], 1, True))

    def test_exit_of_a_member_still_in_the_department_is_reported_not_counted(self):
        self.log(self.mitte, Kind.EXIT_OTHER, TODAY, "school")
        data = annual_report.compute(self.mitte, 2026)
        self.assertEqual((self.exits(self.mitte), data["members"]["total"], data["ok"]), ([], 1, True))
        self.assertIn("Abgang vom 01.12.2026 nicht gezählt", self.messages(self.mitte)[0])

    def test_leaving_and_coming_back_counts_both(self):
        self.move(self.nord, on=date(2025, 3, 1))
        self.move(self.mitte, on=date(2026, 3, 1))
        self.assertEqual([self.stock(self.mitte, year) for year in (2024, 2025, 2026)], [1, 0, 1])
        joins = annual_report.compute(self.mitte, 2026)["movement_details"]["joined_other_org"]
        self.assertEqual([line["date"] for line in joins], ["2026-03-01"])
        self.assertTrue(annual_report.compute(self.mitte, 2026)["ok"])

    def test_gone_stage_without_leave_date_is_reported(self):
        self.member.status = Status.objects.create(name="Ausgetreten", category=Status.Category.LEFT)
        self.member.save()
        self.assertEqual(self.stock(self.mitte), 1)
        self.assertIn("Status „Ausgetreten“ ohne Austrittsdatum (zählt noch als Mitglied)", self.messages(self.mitte))

    def test_move_to_another_youth_department_is_named_as_such(self):
        self.move(self.nord)
        self.assertEqual(self.messages(self.mitte), ["Wechsel in eine andere Abteilung ohne Grund"])
        (line,) = annual_report.compute(self.mitte, 2026)["movement_details"]["exit_other"]
        self.assertTrue(line["transfer"])


class OperationalTransferTests(Fixture, TestCase):
    def test_move_into_the_einsatzabteilung_is_an_ea_exit(self):
        self.move(self.einsatz)
        self.assertEqual(self.exits(self.mitte), [("exit_ea", "2026-12-01", "")])
        data = annual_report.compute(self.mitte, 2026)
        self.assertEqual((data["warnings"], data["ok"], data["members"]["total"]), ([], True, 0))

    def test_belonging_to_both_first_is_no_exit_until_the_youth_ends(self):
        self.move(self.mitte, self.einsatz, on=date(2026, 3, 1))
        self.assertEqual((self.exits(self.mitte), self.stock(self.mitte)), ([], 1))
        self.move(self.einsatz)
        self.assertEqual(self.exits(self.mitte), [("exit_ea", "2026-12-01", "")])

    def test_staying_in_the_marching_band_is_an_ea_exit(self):
        self.member.departments.add(self.band)
        self.move(self.band, self.einsatz)
        self.assertEqual(self.exits(self.mitte), [("exit_ea", "2026-12-01", "")])
        self.assertEqual((self.messages(self.mitte), self.stock(self.mitte)), ([], 0))

    def test_only_the_marching_band_is_left_is_no_ea_exit(self):
        self.member.departments.add(self.band)
        self.move(self.band)
        self.assertEqual(self.exits(self.mitte), [("exit_other", "2026-12-01", "")])

    def test_leaving_the_marching_band_is_no_ea_exit(self):
        self.member.departments.add(self.band)
        self.move(self.mitte, self.einsatz, on=date(2026, 3, 1))
        self.assertEqual(self.logged()[-1], ("dc-band", Kind.EXIT_OTHER, date(2026, 3, 1)))
        self.member.departments.add(self.band)
        self.move(self.einsatz)
        exits = self.logged()[-2:]
        self.assertCountEqual(exits, [("dc-mitte", Kind.EXIT_EA, TODAY), ("dc-band", Kind.EXIT_OTHER, TODAY)])

    def test_staying_in_another_youth_department_is_no_ea_exit(self):
        self.move(self.nord, self.einsatz)
        self.assertEqual(self.exits(self.mitte), [("exit_other", "2026-12-01", "")])

    def test_leaving_the_einsatzabteilung_later_does_not_touch_the_youth_report(self):
        self.move(self.einsatz, on=date(2025, 5, 1))
        self.leave()
        self.assertEqual((self.exits(self.mitte), self.messages(self.mitte)), ([], []))
        self.assertEqual(self.exits(self.mitte, 2025), [("exit_ea", "2025-05-01", "")])


class LifecycleTests(Fixture, TestCase):
    def test_former_member_does_not_move(self):
        self.leave()
        before = self.logged()
        self.move(self.nord)
        self.assertEqual(self.logged(), before)

    def test_undoing_a_change_on_the_same_day_leaves_no_trace(self):
        before = self.logged()
        self.move(self.nord)
        self.move(self.mitte)
        self.assertEqual(self.logged(), before)

    def test_first_department_adopts_movements_without_one(self):
        self.member.membership_events.update(department=None)
        self.member.departments.clear()
        self.move(self.nord)
        self.assertEqual(self.logged(), [("dc-nord", Kind.JOINED_NEW, date(2020, 1, 1))])

    def test_correcting_the_leave_stays_in_the_department_it_was_logged_for(self):
        self.leave()
        self.move(self.nord)
        self.leave(on=date(2026, 7, 31))
        self.assertEqual(self.logged()[-1], ("dc-mitte", Kind.EXIT_OTHER, date(2026, 7, 31)))
        self.assertEqual(len(self.logged()), 2)

    def test_withdrawing_the_leave_logs_the_move_made_meanwhile(self):
        self.leave()
        self.move(self.nord)
        lifecycle.record_exit(self.member, left_at=None)
        self.assertEqual(
            [entry[:2] for entry in self.logged()[1:]],
            [("dc-nord", Kind.JOINED_OTHER_ORG), ("dc-mitte", Kind.EXIT_OTHER)],
        )

    def test_choosing_the_join_kind_after_a_move_goes_to_the_first_department(self):
        self.member.membership_events.all().delete()
        self.move(self.nord, on=date(2025, 5, 1))
        lifecycle.record_join_date(self.member, previous_joined=self.member.joined, kind=Kind.JOINED_FROM_KF)
        self.assertEqual(self.logged()[0], ("dc-mitte", Kind.JOINED_FROM_KF, date(2020, 1, 1)))
        self.assertEqual(self.stock(self.nord, 2024), 0)

    def test_correcting_the_date_of_the_leave_moves_the_leave_date(self):
        self.leave()
        event = self.member.membership_events.get(kind=Kind.EXIT_OTHER)
        lifecycle.correct_event(event, date=date(2026, 7, 31))
        self.member.refresh_from_db()
        self.assertEqual(self.member.left_at, date(2026, 7, 31))
        lifecycle.record_exit(self.member, left_at=None)
        self.assertEqual(len(self.logged()), 1)

    def test_correcting_the_date_of_the_join_moves_the_join_date(self):
        self.leave()
        event = self.member.membership_events.get(kind=Kind.JOINED_NEW)
        with self.assertRaises(ValidationError):
            lifecycle.correct_event(event, date=date(2026, 7, 31))
        lifecycle.correct_event(event, date=date(2021, 1, 1))
        self.member.refresh_from_db()
        self.assertEqual(self.member.joined, date(2021, 1, 1))


class CheckCommandTests(Fixture, TestCase):
    def run_command(self, *args):
        out = StringIO()
        call_command("check_membership_events", *args, stdout=out)
        return out.getvalue()

    def test_shows_first_and_repairs_only_on_request(self):
        self.leave()
        clean = self.logged()
        self.member.departments.set([self.nord])
        self.log(self.nord, Kind.JOINED_OTHER_ORG, TODAY)
        self.log(self.mitte, Kind.EXIT_OTHER, TODAY)
        output = self.run_command()
        self.assertIn("Nichts geändert", output)
        self.assertNotIn("Muster", output)
        self.assertEqual(len(self.logged()), 4)
        self.run_command("--fix")
        self.assertEqual(self.logged(), clean)
        self.assertIn("Keine falschen Einträge", self.run_command())

    def test_leave_in_the_wrong_department_moves_to_the_right_one(self):
        self.member.departments.set([self.nord])
        self.leave()
        self.log(self.nord, Kind.JOINED_OTHER_ORG, TODAY)
        self.log(self.mitte, Kind.EXIT_OTHER, TODAY)
        self.run_command("--fix")
        self.assertEqual(self.logged()[1:], [("dc-mitte", Kind.EXIT_OTHER, LEFT)])

    def test_older_move_into_the_einsatzabteilung_becomes_an_ea_exit(self):
        self.member.departments.set([self.einsatz])
        self.log(self.einsatz, Kind.JOINED_OTHER_ORG, TODAY)
        self.log(self.mitte, Kind.EXIT_OTHER, TODAY)
        self.run_command("--fix")
        self.assertEqual(self.exits(self.mitte), [("exit_ea", "2026-12-01", "")])

    def test_older_move_with_the_marching_band_becomes_an_ea_exit(self):
        self.member.departments.set([self.einsatz, self.band])
        self.log(self.band, Kind.JOINED_OTHER_ORG, date(2024, 1, 1))
        self.log(self.einsatz, Kind.JOINED_OTHER_ORG, TODAY)
        self.log(self.mitte, Kind.EXIT_OTHER, TODAY)
        self.run_command("--fix")
        self.assertEqual(self.exits(self.mitte), [("exit_ea", "2026-12-01", "")])

    def test_exit_before_the_einsatzabteilung_stays_an_other_exit(self):
        self.member.departments.set([self.einsatz, self.band])
        self.log(self.band, Kind.JOINED_OTHER_ORG, date(2024, 1, 1))
        self.log(self.mitte, Kind.EXIT_OTHER, date(2025, 1, 1))
        self.log(self.einsatz, Kind.JOINED_OTHER_ORG, TODAY)
        self.assertIn("Keine falschen Einträge", self.run_command("--fix"))

    def test_undone_change_and_missing_department(self):
        self.member.membership_events.update(department=None)
        self.log(self.mitte, Kind.EXIT_OTHER, TODAY)
        self.log(self.mitte, Kind.JOINED_OTHER_ORG, TODAY)
        self.run_command("--fix")
        self.assertEqual(self.logged(), [("dc-mitte", Kind.JOINED_NEW, date(2020, 1, 1))])

    def test_real_movements_are_left_alone(self):
        self.move(self.nord, on=date(2025, 5, 1))
        self.leave()
        before = self.logged()
        self.assertIn("Keine falschen Einträge", self.run_command("--fix"))
        self.assertEqual(self.logged(), before)


class ApiTests(Fixture, APITestCase):
    def setUp(self):
        super().setUp()
        self.wrong = self.log(self.mitte, Kind.EXIT_OTHER, TODAY)
        self.url = f"/api/v1/membership/events/{self.wrong.pk}/"

    def login(self, name, department, *codenames):
        user = User.objects.create_user(name, password="x")
        role(user, department, *codenames)
        self.client.force_authenticate(user)

    def test_removing_needs_the_member_right_in_the_department(self):
        self.assertIn(self.client.delete(self.url).status_code, (401, 403))
        self.login("leser", self.mitte, "view_member")
        self.assertEqual(self.client.delete(self.url).status_code, 403)
        self.login("nord", self.nord, "view_member", "change_member")
        self.assertEqual(self.client.delete(self.url).status_code, 404)
        self.assertTrue(MembershipEvent.objects.filter(pk=self.wrong.pk).exists())
        self.login("leiter", self.mitte, "view_member", "change_member")
        self.assertEqual(self.client.delete(self.url).status_code, 204)
        self.assertFalse(MembershipEvent.objects.filter(pk=self.wrong.pk).exists())

    def test_own_join_leave_and_stage_entries_cannot_be_removed(self):
        self.leave()
        self.log(self.mitte, Kind.STAGE_CHANGED, TODAY)
        self.login("leiter", self.mitte, "view_member", "change_member")
        for event in self.member.membership_events.exclude(pk=self.wrong.pk):
            response = self.client.delete(f"/api/v1/membership/events/{event.pk}/")
            self.assertEqual(response.status_code, 400, event)
            self.assertIn("detail", response.json())

    def test_leave_and_department_change_in_one_save(self):
        self.wrong.delete()
        self.client.force_authenticate(User.objects.create_superuser("admin", "admin@example.org", "x"))
        body = {"departments": [self.nord.pk], "left_at": "2026-06-30", "exit_reason": "school"}
        response = self.client.patch(f"/api/v1/members/{self.member.pk}/", body, format="json")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(self.logged()[1:], [("dc-mitte", Kind.EXIT_OTHER, LEFT)])
        self.assertEqual(self.exits(self.mitte), [("exit_other", "2026-06-30", "school")])

    def test_withdrawing_and_moving_in_one_save_logs_one_move(self):
        self.wrong.delete()
        self.leave()
        self.client.force_authenticate(User.objects.create_superuser("admin", "admin@example.org", "x"))
        body = {"departments": [self.einsatz.pk], "left_at": None}
        with mock.patch("membership.services.lifecycle.timezone.localdate", return_value=TODAY):
            response = self.client.patch(f"/api/v1/members/{self.member.pk}/", body, format="json")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(
            self.logged()[1:],
            [("dc-einsatz", Kind.JOINED_OTHER_ORG, TODAY), ("dc-mitte", Kind.EXIT_EA, TODAY)],
        )

    def test_departments_tell_their_kind(self):
        self.client.force_authenticate(User.objects.create_superuser("admin", "admin@example.org", "x"))
        kinds = {row["code"]: row["org_kind"] for row in self.client.get("/api/v1/departments/").json()["results"]}
        self.assertEqual((kinds["dc-einsatz"], kinds["dc-mitte"], kinds["dc-band"]), ("EA", "JF", "SO"))
