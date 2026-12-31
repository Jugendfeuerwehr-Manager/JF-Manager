"""Activities of the DJF annual report: counting services, entered values, rights and the module switch."""

from datetime import date, datetime, timedelta
from io import BytesIO

import openpyxl
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from dynamic_preferences.registries import global_preferences_registry
from rest_framework.test import APITestCase

from departments.models import Department
from members.models import Member, Status
from membership.models import StatisticsProfile
from membership.services import annual_report
from membership.tests.test_lifecycle import role
from servicebook.models import Service, StaffAttendance
from training.models import TrainingSession

User = get_user_model()
YEAR = 2025


def at(month, day, hour=18):
    return timezone.make_aware(datetime(YEAR, month, day, hour))


def value(data, part, key):
    return next(row["value"] for row in data[part] if row["key"] == key)


class CountingTests(TestCase):
    def setUp(self):
        self.jf = Department.objects.create(name="JF Mitte", code="act-mitte")

    def service(self, month, day, category="", *, hours=2, **extra):
        start = at(month, day)
        values = {"department": self.jf, "end": start + timedelta(hours=hours), **extra}
        return Service.objects.create(start=start, report_category=category, **values)

    def report(self):
        return annual_report.report_for(self.jf, YEAR)[1]

    def test_group_evenings_are_counted_by_category_with_averages(self):
        first = self.service(1, 10, "technical")
        self.service(1, 17, "technical", hours=1)
        self.service(1, 24, "sport")
        self.service(1, 31, "not_counted", hours=8)
        self.service(2, 7)
        for index in range(3):
            person = User.objects.create_user(f"team{index}", password="x")
            StaffAttendance.objects.create(person=person, service=first, state="A" if index else "E")
        data = self.report()
        counts = {row["key"]: row["value"] for row in data["activity_counts"]}
        self.assertEqual((counts["technical"], counts["sport"], counts["games"]), (2, 1, 0))
        self.assertEqual((counts["duration"], counts["supervisors_per_evening"]), (100, 2))
        self.assertIsNone(counts["preparation"])
        self.assertEqual(data["open"]["services"], 1)

    def test_day_events_count_days_not_services(self):
        self.service(7, 1, "day_event", hours=72)  # 18:00 to 18:00, four calendar days
        self.service(7, 4, "day_event")  # the last of these days again
        self.service(8, 1, "day_event", hours=6)  # ends at midnight
        self.assertEqual(value(self.report(), "activity_counts", "day_events"), 5)

    def test_only_held_open_services_of_this_department_and_year_count(self):
        other = Department.objects.create(name="JF Nord", code="act-nord")
        cancelled = TrainingSession.objects.create(
            title="Abgesagt", date=date(YEAR, 3, 1), start_time="18:00", end_time="20:00", status="cancelled"
        )
        self.service(3, 1, "sport", training_session=cancelled)
        self.service(3, 2, "sport", restricted=True)
        self.service(3, 3, "sport", department=other)
        self.service(3, 4, "sport", department=None)  # the whole organisation
        future = timezone.now() + timedelta(days=400)
        Service.objects.create(
            start=future, end=future + timedelta(hours=1), department=self.jf, report_category="sport"
        )
        self.assertEqual(value(self.report(), "activity_counts", "sport"), 1)
        self.assertEqual(value(annual_report.report_for(self.jf, future.year)[1], "activity_counts", "sport"), 0)

    def test_a_service_answers_a_question_and_the_entered_value_wins(self):
        self.service(4, 1, "not_counted", report_topics=["environment"])
        data = self.report()
        self.assertIs(value(data, "activities", "environment"), True)
        self.assertIsNone(value(data, "activities", "ctif"))
        annual_report.save_manual(self.jf, YEAR, {"answers": {"environment": False}, "counts": {"sport": 9}})
        annual_report.save_manual(self.jf, YEAR, {"supervisors": {"m": 1, "w": 0, "d": 0, "total": 1}})
        data = self.report()
        self.assertIs(value(data, "activities", "environment"), False)
        self.assertEqual(value(data, "activity_counts", "sport"), 9)
        self.assertEqual(data["manual"]["supervisors"]["total"], 1)

    def test_finalized_numbers_keep_their_activities(self):
        service = self.service(4, 1, "sport")
        annual_report.finalize(self.jf, YEAR)
        service.delete()
        self.assertEqual(value(self.report(), "activity_counts", "sport"), 1)


class ActivitiesApiTests(APITestCase):
    URL = "/api/v1/membership/annual-reports/"
    SERVICES = "/api/v1/servicebook/services/"

    def setUp(self):
        self.mitte = Department.objects.create(name="Mitte", code="acta-mitte")
        self.nord = Department.objects.create(name="Nord", code="acta-nord")
        self.service = Service.objects.create(start=at(5, 1), end=at(5, 1, 20), topic="Knoten", department=self.mitte)
        self.query = {"department": self.mitte.pk, "year": YEAR}

    def login(self, name, department, *codenames):
        user = User.objects.create_user(name, password="x")
        role(user, department, *codenames)
        self.client.force_authenticate(user)
        return user

    def manual(self, **values):
        return self.client.post(f"{self.URL}manual/", {**self.query, **values}, format="json")

    def test_values_are_stored_and_taken_back(self):
        self.login("leiter", self.mitte, "view_annualreport", "change_annualreport")
        response = self.manual(answers={"ctif": False}, counts={"preparation": 45}, under_27={"m": 3, "w": 1})
        self.assertEqual(response.status_code, 200, response.content)
        data = response.json()["data"]
        self.assertIs(value(data, "activities", "ctif"), False)
        self.assertEqual(value(data, "activity_counts", "preparation"), 45)
        self.assertEqual(data["manual"]["under_27"], {"m": 3, "w": 1, "d": 0, "total": 4})
        data = self.manual(counts={"preparation": None}).json()["data"]
        self.assertIsNone(value(data, "activity_counts", "preparation"))
        self.assertIs(value(data, "activities", "ctif"), False)

    def test_unknown_fields_and_negative_numbers_are_refused(self):
        self.login("leiter", self.mitte, "view_annualreport", "change_annualreport")
        self.assertEqual(self.manual(answers={"fremd": True}).status_code, 400)
        self.assertEqual(self.manual(counts={"sport": -1}).status_code, 400)

    def test_excel_has_the_portal_pages(self):
        self.login("leiter", self.mitte, "view_annualreport", "change_annualreport")
        self.manual(answers={"ctif": False}, under_27={"m": 3})
        response = self.client.get(f"{self.URL}export/", self.query)
        sheet = openpyxl.load_workbook(BytesIO(response.content)).active
        rows = {row[0]: row[1:5] for row in sheet.iter_rows(values_only=True) if row[0]}
        self.assertEqual(rows["Wettbewerbe: CTIF"][:2], (0, 1))
        self.assertEqual(rows["Anzahl der unter 27 jährigen in der Einsatzabteilung"][0], 3)
        self.assertEqual(rows["Anzahl Gruppenabende pro Jahr / Sport"][0], 0)

    def test_under_27_comes_from_the_einsatzabteilung_only_with_rights_there(self):
        StatisticsProfile.objects.create(department=self.nord, org_kind="EA")
        active = Status.objects.create(name="Aktiv")
        for name, born in (("Jung", 2000), ("Grenze", YEAR - 27), ("Alt", 1980)):
            member = Member.objects.create(
                name=name, gender="male", birthday=date(born, 12, 31), joined=date(2020, 1, 1), status=active
            )
            member.departments.add(self.nord)
        user = self.login("leser", self.mitte, "view_annualreport")
        preview = self.client.get(f"{self.URL}preview/", self.query).json()
        self.assertEqual(preview["under_27_suggestions"], [])
        role(user, self.nord, "view_member")
        user = User.objects.get(pk=user.pk)
        self.client.force_authenticate(user)
        (suggestion,) = self.client.get(f"{self.URL}preview/", self.query).json()["under_27_suggestions"]
        self.assertEqual((suggestion["name"], suggestion["m"], suggestion["total"]), ("Nord", 1, 1))

    def test_report_year_lists_the_services_that_matter(self):
        Service.objects.create(start=at(5, 2), end=at(5, 2, 20), topic="Geheim", department=self.mitte, restricted=True)
        self.login("dienst", self.mitte, "view_service")
        response = self.client.get(self.SERVICES, {"department": self.mitte.pk, "report_year": YEAR})
        self.assertEqual([row["topic"] for row in response.json()["results"]], ["Knoten"])
        self.assertEqual(self.client.get(self.SERVICES, {"report_year": "x"}).status_code, 400)
        response = self.client.get(self.SERVICES, {"report_year": YEAR - 1})
        self.assertEqual(response.json()["count"], 0)

    def test_assigning_a_service_needs_the_right_to_change_it(self):
        url, body = f"{self.SERVICES}{self.service.pk}/", {"report_category": "sport", "report_topics": ["schools"]}
        self.assertIn(self.client.patch(url, body, format="json").status_code, (401, 403))
        self.login("leser", self.mitte, "view_service")
        self.assertEqual(self.client.patch(url, body, format="json").status_code, 403)
        self.login("nord", self.nord, "view_service", "change_service")
        self.assertIn(self.client.patch(url, body, format="json").status_code, (403, 404))
        self.login("betreuer", self.mitte, "view_service", "change_service")
        self.assertEqual(self.client.patch(url, {"report_topics": ["fremd"]}, format="json").status_code, 400)
        response = self.client.patch(url, body, format="json")
        self.assertEqual(response.status_code, 200, response.content)
        self.service.refresh_from_db()
        self.assertEqual((self.service.report_category, self.service.report_topics), ("sport", ["schools"]))


class ModuleSwitchTests(APITestCase):
    SETTINGS = "/api/v1/settings/modules/"

    def setUp(self):
        self.mitte = Department.objects.create(name="Mitte", code="mod-mitte")
        self.reader = User.objects.create_user("leser", password="x")
        role(self.reader, self.mitte, "view_annualreport", "view_statisticsprofile")

    def test_only_general_administration_may_switch_it(self):
        self.assertIn(self.client.patch(self.SETTINGS, {}, format="json").status_code, (401, 403))
        self.client.force_authenticate(self.reader)
        body = {"annual_report_enabled": False}
        self.assertEqual(self.client.patch(self.SETTINGS, body, format="json").status_code, 403)

    def test_switched_off_module_closes_its_endpoints_and_tells_the_client(self):
        with self.captureOnCommitCallbacks(execute=True):
            self.client.force_authenticate(User.objects.create_superuser("admin", password="x"))
            response = self.client.patch(self.SETTINGS, {"annual_report_enabled": False}, format="json")
        self.assertEqual(response.status_code, 200, response.content)
        self.addCleanup(global_preferences_registry.manager().__setitem__, "modules__annual_report_enabled", True)
        self.client.force_authenticate(self.reader)
        self.assertIs(self.client.get("/api/v1/settings/client-defaults/").json()["annual_report_enabled"], False)
        query = {"department": self.mitte.pk, "year": YEAR}
        base = "/api/v1/membership/"
        self.assertEqual(self.client.get(f"{base}annual-reports/preview/", query).status_code, 403)
        self.assertEqual(self.client.get(f"{base}annual-reports/export/", query).status_code, 403)
        self.assertEqual(self.client.get(f"{base}statistics-profiles/").status_code, 403)
