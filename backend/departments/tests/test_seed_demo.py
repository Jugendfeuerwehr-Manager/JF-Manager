from datetime import date
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db.models import F
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from inventory.models import Stock
from members.models import Member
from orders.models import OrderItem
from qualifications.models import Qualification
from servicebook.models import Attendance, Service
from training.models import TrainingSession
from users.mfa import current_step, totp_at
from users.mfa_policy import mfa_required


@override_settings(DEBUG=True)
class SeedDemoTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_role_templates", stdout=StringIO())
        cls.output = StringIO()
        call_command("seed_demo", password="demo-pass-123", stdout=cls.output)

    def test_fills_every_module_consistently(self):
        self.assertEqual(Member.objects.count(), 55)
        self.assertEqual(Member.objects.filter(departments__isnull=True).count(), 0)
        self.assertTrue(Attendance.objects.exists())
        self.assertTrue(Service.objects.filter(training_session__isnull=False).exists())
        statuses = set(TrainingSession.objects.values_list("status", flat=True))
        self.assertEqual(statuses, {"draft", "published", "completed", "cancelled"})
        self.assertTrue(TrainingSession.objects.filter(series_parent__isnull=False).exists())
        self.assertEqual(
            set(OrderItem.objects.values_list("status__code", flat=True)),
            {"NEW", "ORDERED", "RECEIVED", "DELIVERED", "CANCELLED"},
        )
        self.assertTrue(OrderItem.objects.filter(loan_transaction__isnull=False).exists())
        self.assertFalse(Stock.objects.filter(quantity__lt=0).exists())
        self.assertTrue(Qualification.objects.filter(date_expires__lt=self.today()).exists())

    def test_document_templates_can_be_used(self):
        from documents.models import DocumentTemplate
        from documents.services.checking import check_template

        templates = DocumentTemplate.objects.all()
        self.assertEqual({template.department and template.department.code for template in templates}, {None, "mitte"})
        for template in templates:
            with template.file.open("rb") as stream:
                check_template(stream.read(), ())

    def test_every_kind_of_the_search_has_something_to_find(self):
        from django.test import RequestFactory

        from search.access import SearchAccess
        from search.providers import providers
        from search.services.search import by_code, search

        request = RequestFactory().post("/api/v1/search/")
        request.user = get_user_model().objects.get(username="admin")
        access = SearchAccess(request)
        for provider in providers():
            if provider.optional_module and provider.model.objects.count() == 0:
                continue  # comes with ``--feuerwehr``, see SeedBrigadeTests
            visible = provider.narrow(access.visible(provider, None), access)
            self.assertTrue(visible.exists(), provider.kind)
        found = search(access, "Meier")["groups"][0]["results"]
        self.assertEqual([hit["title"] for hit in found], ["Lukas Meier", "Emma Maier"])
        self.assertEqual([hit["title"] for hit in by_code(access, "MITTE-HELM-01")], ["Jugendfeuerwehrhelm"])

    def today(self):
        from django.utils import timezone

        return timezone.localdate()

    def test_positions_waiting_list_and_assignment(self):
        from participation.models import Registration, StaffingTemplate

        self.assertTrue(StaffingTemplate.objects.filter(name="Brandsicherheitswache").exists())
        wache = Registration.objects.filter(session__title="Brandsicherheitswache Stadtfest")
        self.assertGreater(wache.filter(state="registered", slot__isnull=False).count(), 0)
        lager = Registration.objects.filter(session__title="Aufbau Zeltlager")
        self.assertEqual(lager.filter(state="assigned").count(), 4)
        self.assertEqual(lager.filter(state="applied").count(), 4)

    def test_staff_answers_and_a_service_for_selected_people(self):
        from participation.models import ParticipationDefaults, StaffResponse

        self.assertTrue(ParticipationDefaults.objects.get(department__code="mitte").staff_request)
        self.assertFalse(ParticipationDefaults.objects.exclude(department__code="mitte").exists())
        self.assertEqual(StaffResponse.objects.filter(state="yes").count(), 2)
        meeting = TrainingSession.objects.get(restricted=True)
        self.assertTrue(meeting.servicebook_entry.restricted)
        self.assertEqual([c.name for c in meeting.participation.staff_circles.all()], ["Führung"])

    def test_accounts_use_the_given_password_and_privileged_ones_have_an_authenticator(self):
        users = get_user_model().objects.filter(email__endswith="@demo.example.invalid")
        self.assertEqual(users.count(), 12)
        for user in users:
            self.assertTrue(user.check_password("demo-pass-123"))
            self.assertEqual(mfa_required(user), hasattr(user, "mfa_device"), user.username)
        self.assertIn("demo-pass-123", self.output.getvalue())
        self.assertEqual(users.get(username="admin").favorite_department.code, "mitte")
        self.assertEqual(users.get(username="leitung.nord").favorite_department.code, "nord")

    def test_refuses_a_non_empty_database_and_production(self):
        with self.assertRaisesMessage(CommandError, "nicht leer"):
            call_command("seed_demo", stdout=StringIO())
        with override_settings(DEBUG=False), self.assertRaisesMessage(CommandError, "DEBUG"):
            call_command("seed_demo", stdout=StringIO())

    def test_demo_totp_only_for_seeded_accounts_in_debug(self):
        out = StringIO()
        call_command("demo_totp", "admin", stdout=out)
        device = get_user_model().objects.get(username="admin").mfa_device
        step = current_step()
        self.assertIn(out.getvalue().strip(), {totp_at(device.secret, step - 1), totp_at(device.secret, step)})
        get_user_model().objects.create_user(username="echt", email="echt@example.org", password="x")
        with self.assertRaises(CommandError):
            call_command("demo_totp", "echt", stdout=StringIO())
        with override_settings(DEBUG=False), self.assertRaises(CommandError):
            call_command("demo_totp", "admin", stdout=StringIO())

    def test_parent_and_member_portal_access(self):
        from members.models import Parent
        from portal.models import AccountLink

        model = get_user_model()
        self.assertEqual(
            model.objects.filter(account_kind="staff", email__endswith="@demo.example.invalid").count(), 10
        )
        parent_user = model.objects.get(username="eltern@demo.example.invalid")
        member_user = model.objects.get(username="mitglied@demo.example.invalid")
        for user in (parent_user, member_user):
            self.assertTrue(user.is_portal_account)
            self.assertTrue(user.check_password("demo-pass-123"))
            self.assertFalse(user.groups.exists() or user.department_roles.exists() or hasattr(user, "mfa_device"))
            self.assertEqual(user.account_link.status, AccountLink.Status.CONFIRMED)

        parent = parent_user.account_link.parent
        self.assertIsNone(parent_user.account_link.member)
        self.assertEqual(parent.email, parent_user.email)
        children = list(parent.children.all())
        self.assertEqual(len(children), 2)
        self.assertEqual({c.departments.get().code for c in children}, {"mitte", "kinder"})
        today = self.today()
        self.assertTrue(all(c.birthday.replace(year=c.birthday.year + 18) > today for c in children))

        member = member_user.account_link.member
        self.assertIsNone(member_user.account_link.parent)
        self.assertEqual(member.email, member_user.email)
        self.assertEqual(member.departments.get().code, "mitte")
        from portal.policy import member_portal_allowed

        self.assertTrue(member_portal_allowed(member))  # Mitte allows member accounts from 14
        self.assertFalse(Parent.objects.filter(children=member, account_link__isnull=False).exists())
        self.assertIn("eltern@demo.example.invalid", self.output.getvalue())

    def test_leader_linked_as_member_and_parent(self):
        """PORTAL-04: pending link, confirmation shown at first login, duplicate first-aid course."""
        from portal.models import AccountLink

        leader = get_user_model().objects.get(username="leitung.mitte")
        link = leader.account_link
        self.assertEqual(link.status, AccountLink.Status.PENDING)
        self.assertEqual(link.member.get_full_name(), leader.get_full_name())
        self.assertEqual(link.member.departments.get().code, "mitte")
        self.assertEqual([c.name for c in link.parent.children.all()], ["Ella"])
        self.assertTrue(Qualification.objects.filter(member=link.member, type__name="Erste-Hilfe-Ausbildung").exists())
        self.assertTrue(Qualification.objects.filter(user=leader, type__name="Erste-Hilfe-Ausbildung").exists())
        self.assertIn("leitung.mitte (Mitglied und Elternteil", self.output.getvalue())

    def test_one_open_change_request_from_the_parent(self):
        from portal.models import ChangeRequest

        request = ChangeRequest.objects.get(status="open")
        self.assertEqual(request.requested_by.username, "eltern@demo.example.invalid")
        self.assertEqual([f["field"] for f in request.fields], ["mobile"])

    def test_portal_accounts_only_reach_the_allowlist(self):
        self.client.force_login(get_user_model().objects.get(username="eltern@demo.example.invalid"))
        self.assertEqual(self.client.get("/api/v1/users/me/").status_code, 200)
        self.assertEqual(self.client.get("/api/v1/members/").status_code, 403)


@override_settings(DEBUG=True)
class SeedBrigadeTests(TestCase):
    """``--feuerwehr``: switched on on purpose, otherwise the demo stays a youth fire brigade."""

    @classmethod
    def setUpTestData(cls):
        call_command("seed_role_templates", stdout=StringIO())
        call_command("seed_demo", password="demo-pass-123", feuerwehr=True, stdout=StringIO())

    def test_adds_operations_with_reports_and_equipment(self):
        from equipment.models import Asset, WorkOrder
        from operations.models import Operation, OperationReport

        running = Operation.objects.get(status=Operation.Status.OPEN)
        self.assertEqual(running.vehicles.count(), 3)
        self.assertEqual(running.reports.filter(status=OperationReport.Status.SUBMITTED).count(), 1)
        self.assertEqual(Operation.objects.filter(status=Operation.Status.FINALIZED).count(), 5)
        self.assertFalse(Operation.objects.filter(status=Operation.Status.FINALIZED, report="").exists())
        self.assertTrue(Asset.objects.filter(vehicle__isnull=False).exists())
        for source in ("defect", "missing", "recall", "return", "due"):
            self.assertTrue(WorkOrder.objects.filter(source=source).exists(), source)

    def test_protective_clothing_has_wearers_sets_inspections_and_laundry(self):
        from equipment.models import Asset, AssetSet, InspectionSchedule, WorkOrder

        clothing = Asset.objects.filter(group__code="KLD")
        wearer = get_user_model().objects.get(username="fahrzeugfuehrung").account_link.member
        worn = set(clothing.filter(member=wearer).values_list("name", flat=True))
        self.assertLessEqual({"Einsatzjacke", "Einsatzhose", "Feuerwehrhelm", "Rettungsschlaufe"}, worn)
        self.assertTrue(clothing.filter(member__isnull=True, storage_location__isnull=False).exists())
        for bundle in AssetSet.objects.filter(name__startswith="Loop-System"):
            self.assertEqual(bundle.members.count(), 3)
            self.assertEqual(bundle.members.values("member").distinct().count(), 1)
        today = date.today()
        dues = InspectionSchedule.objects.filter(asset__in=clothing)
        self.assertTrue(dues.filter(due_date__lt=today).exists())
        self.assertTrue(dues.filter(due_date__gte=today).exists())
        for source in ("due", "return", "defect"):
            self.assertTrue(WorkOrder.objects.filter(asset__in=clothing, source=source).exists(), source)
        self.assertTrue(clothing.filter(wash_count__gte=F("max_washes")).exists())

    def test_search_finds_the_records_of_the_fire_brigade(self):
        from django.test import RequestFactory

        from search.access import SearchAccess
        from search.providers import providers

        request = RequestFactory().post("/api/v1/search/")
        request.user = get_user_model().objects.get(username="admin")
        access = SearchAccess(request)
        for provider in providers():
            self.assertTrue(provider.narrow(access.visible(provider, None), access).exists(), provider.kind)

    def test_vehicle_leader_sees_operations_but_cannot_close_them(self):
        from operations.models import Operation

        client = APIClient()
        client.force_authenticate(get_user_model().objects.get(username="fahrzeugfuehrung"))
        rows = client.get("/api/v1/operations/").json()
        self.assertEqual(len(rows), 6)
        running = Operation.objects.get(status=Operation.Status.OPEN)
        self.assertEqual(client.post(f"/api/v1/operations/{running.pk}/finalize/", {}, format="json").status_code, 403)

    def test_adds_readiness_with_a_gap_a_submission_and_an_accident(self):
        from accidents.models import AccidentReport
        from qualifications.models import EvidenceSubmission

        client = APIClient()
        client.force_authenticate(get_user_model().objects.get(username="zugfuehrung"))
        functions = {row["name"]: row for row in client.get("/api/v1/readiness/").json()["functions"]}
        self.assertLess(functions["Atemschutz"]["available"], functions["Atemschutz"]["needed"])
        self.assertGreaterEqual(functions["Gruppenführung"]["available"], functions["Gruppenführung"]["needed"])
        self.assertEqual(EvidenceSubmission.objects.count(), 1)
        self.assertEqual(AccidentReport.objects.count(), 1)
