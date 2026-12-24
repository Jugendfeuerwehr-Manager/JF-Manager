"""Accident reports: reporting and reading are separate rights, health data is encrypted and reading is logged."""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.db import connection
from django.test import TestCase
from django.utils import timezone
from dynamic_preferences.registries import global_preferences_registry
from rest_framework.test import APIClient

from accidents.models import AccidentReport
from departments.models import Department, UserDepartmentRole
from members.models import ExportAudit, Member
from notifications.models import InboxItem
from operations.models import Operation, OperationPerson
from privacy.services.erasure import anonymize_member
from privacy.services.retention import purge_personal_data
from privacy.services.subject_access import member_data
from training.models import TrainingSession

User = get_user_model()
URL = "/api/v1/accidents/"
VIEW, ADD, CHANGE = (f"accidents.{action}_accidentreport" for action in ("view", "add", "change"))
OPERATIONS = "operations.view_operation"


class AccidentCase(TestCase):
    def setUp(self):
        global_preferences_registry.manager()["modules__accidents"] = True
        self.mitte = Department.objects.create(name="Mitte", code="m", kind="einsatz")
        self.nord = Department.objects.create(name="Nord", code="n", kind="einsatz")
        self.anna, self.nele = self.member("Anna", self.mitte), self.member("Nele", self.nord)
        self.operation = Operation.objects.create(department=self.mitte, keyword="B 2", alarm_at=timezone.now())

    def member(self, name, department):
        member = Member.objects.create(name=name, lastname="Test")
        member.departments.add(department)
        return member

    def client_for(self, username, *permissions, department=None):
        user = User.objects.create_user(username, f"{username}@example.org", "x")
        group = Group.objects.create(name=f"g-{username}")
        for name in permissions:
            app, code = name.split(".")
            group.permissions.add(Permission.objects.get(content_type__app_label=app, codename=code))
        UserDepartmentRole.objects.create(user=user, department=department or self.mitte).groups.add(group)
        client = APIClient()
        client.force_authenticate(user)
        client.account = user
        return client

    def payload(self, **extra):
        return {
            "department": self.mitte.pk,
            "member": self.anna.pk,
            "happened_at": (timezone.now() - timedelta(hours=1)).isoformat(),
            "place": "Lindenweg 14",
            "description": "Auf der Treppe ausgerutscht",
            "injury": "Prellung am Knie",
            **extra,
        }

    def report(self, department=None, member=None, **extra):
        values = {
            "person_name": "Anna Test",
            "happened_at": timezone.now(),
            "place": "Hof",
            "description": "Gestolpert",
            "injury": "Schnittwunde",
            "witnesses": "Ben Zeuge",
        }
        return AccidentReport.objects.create(
            department=department or self.mitte, member=member or self.anna, **{**values, **extra}
        )


class RightsTests(AccidentCase):
    def test_anonymous_and_accounts_without_the_right_are_refused(self):
        report = self.report()
        for client in (APIClient(), self.client_for("ohne", OPERATIONS)):
            self.assertIn(client.get(URL).status_code, (401, 403))
            self.assertIn(client.get(f"{URL}{report.pk}/").status_code, (401, 403))
            self.assertIn(client.post(URL, self.payload(), format="json").status_code, (401, 403))
            self.assertIn(client.patch(f"{URL}{report.pk}/", {}, format="json").status_code, (401, 403))
            self.assertIn(client.get(f"{URL}options/").status_code, (401, 403))

    def test_whoever_reports_does_not_read(self):
        client = self.client_for("fahrzeug", ADD)
        response = client.post(URL, self.payload(), format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(set(response.data), {"id", "may_view"})
        self.assertFalse(response.data["may_view"])
        self.assertEqual(client.get(URL).status_code, 403)
        self.assertEqual(client.get(f"{URL}{response.data['id']}/").status_code, 403)
        self.assertEqual(client.patch(f"{URL}{response.data['id']}/", {"place": "x"}, format="json").status_code, 403)

    def test_other_department_stays_hidden(self):
        foreign = self.report(self.nord, self.nele)
        client = self.client_for("mitte", VIEW, ADD, CHANGE)
        self.assertEqual(client.get(f"{URL}{foreign.pk}/").status_code, 404)
        self.assertEqual(client.patch(f"{URL}{foreign.pk}/", {"place": "x"}, format="json").status_code, 404)
        self.assertEqual(client.get(URL, {"department": self.nord.pk}).data["count"], 0)
        self.assertEqual(client.get(f"{URL}options/", {"department": self.nord.pk}).status_code, 404)
        self.assertEqual(
            client.post(URL, self.payload(department=self.nord.pk, member=self.nele.pk), format="json").status_code, 403
        )
        self.assertEqual(client.post(URL, self.payload(member=self.nele.pk), format="json").status_code, 400)

    def test_reading_does_not_allow_changing(self):
        report = self.report()
        client = self.client_for("leser", VIEW)
        self.assertFalse(client.get(f"{URL}{report.pk}/").data["may_change"])
        self.assertEqual(client.patch(f"{URL}{report.pk}/", {"place": "x"}, format="json").status_code, 403)
        self.assertEqual(client.post(URL, self.payload(), format="json").status_code, 403)

    def test_switched_off_module_answers_404(self):
        global_preferences_registry.manager()["modules__accidents"] = False
        self.assertEqual(self.client_for("chef", VIEW).get(URL).status_code, 404)


class ReportTests(AccidentCase):
    def test_health_data_is_encrypted_and_missing_in_list_and_inbox(self):
        manager = self.client_for("chef", VIEW, CHANGE)
        self.client_for("fahrzeug", ADD).post(URL, self.payload(), format="json")
        report = AccidentReport.objects.get()
        with connection.cursor() as cursor:
            cursor.execute("SELECT person_name, description, injury, treatment FROM accidents_accidentreport")
            stored = " ".join(cursor.fetchone())
        for text in ("Anna", "Treppe", "Knie", "none"):
            self.assertNotIn(text, stored)
        row = manager.get(URL).data["results"][0]
        self.assertFalse({"injury", "description", "first_aid", "treatment", "witnesses"} & set(row))
        item = InboxItem.objects.get(kind="accident_report")
        self.assertNotIn("Anna", item.title + item.push_text)
        self.assertEqual(manager.get(f"{URL}{report.pk}/").data["injury"], "Prellung am Knie")
        actions = list(ExportAudit.objects.filter(object_id=report.pk).order_by("pk").values_list("action", flat=True))
        self.assertEqual(actions, ["accident_add", "accident_view"])

    def test_operation_sets_department_and_offers_its_crew(self):
        OperationPerson.objects.create(operation=self.operation, member=self.nele)
        client = self.client_for("fahrzeug", ADD, OPERATIONS)
        options = client.get(f"{URL}options/", {"operation": self.operation.pk}).data
        self.assertEqual({p["name"] for p in options["people"]}, {"Anna Test", "Nele Test"})
        self.assertEqual(set(options["people"][0]), {"id", "name"})
        payload = self.payload(member=self.nele.pk, operation=self.operation.pk, department=self.nord.pk)
        self.assertEqual(client.post(URL, payload, format="json").status_code, 201)
        self.assertEqual(AccidentReport.objects.get().department, self.mitte)

    def test_unknown_or_foreign_sources_look_alike(self):
        foreign = Operation.objects.create(department=self.nord, keyword="B 1", alarm_at=timezone.now())
        hidden = TrainingSession.objects.create(
            title="Intern", date=timezone.localdate(), start_time="19:00", end_time="21:00", department=self.mitte
        )
        client = self.client_for("fahrzeug", ADD, OPERATIONS)
        for field, pk in (("operation", foreign.pk), ("operation", 99999), ("session", hidden.pk)):
            self.assertEqual(client.post(URL, self.payload(**{field: pk}), format="json").status_code, 400)
            self.assertEqual(client.get(f"{URL}options/", {field: pk}).status_code, 404)

    def test_future_time_is_refused(self):
        later = (timezone.now() + timedelta(days=1)).isoformat()
        response = self.client_for("fahrzeug", ADD).post(URL, self.payload(happened_at=later), format="json")
        self.assertEqual(response.status_code, 400)

    def test_reported_gets_a_date_and_closing_ends_the_task(self):
        client = self.client_for("chef", VIEW, ADD, CHANGE)
        pk = client.post(URL, self.payload(), format="json").data["id"]
        data = client.patch(f"{URL}{pk}/", {"status": "reported"}, format="json").data
        self.assertEqual(data["reported_on"], timezone.localdate().isoformat())
        client.patch(f"{URL}{pk}/", {"status": "closed"}, format="json")
        self.assertEqual(InboxItem.objects.get(kind="accident_report").task_state, InboxItem.TaskState.DONE)
        self.assertEqual(client.patch(f"{URL}{pk}/", {"place": "x"}, format="json").status_code, 400)
        self.assertEqual(client.patch(f"{URL}{pk}/", {"status": "open"}, format="json").status_code, 200)
        self.assertEqual(client.get(URL, {"open": 1}).data["count"], 1)


class PrivacyTests(AccidentCase):
    def test_subject_access_contains_the_report_without_witnesses(self):
        self.report()
        rows = member_data(self.anna)["unfallmeldungen"]
        self.assertEqual(rows[0]["injury"], "Schnittwunde")
        self.assertNotIn("witnesses", rows[0])

    def test_anonymizing_cuts_the_link_but_keeps_the_record(self):
        report = self.report()
        anonymize_member(self.anna)
        report.refresh_from_db()
        self.assertIsNone(report.member)
        self.assertEqual(report.person_name, "Anna Test")

    def test_closed_reports_are_deleted_after_five_years(self):
        old = timezone.now() - timedelta(days=1900)
        self.report(happened_at=old, status="closed")
        kept = {self.report(happened_at=old).pk, self.report(status="closed").pk}
        purge_personal_data()
        self.assertEqual(set(AccidentReport.objects.values_list("pk", flat=True)), kept)
