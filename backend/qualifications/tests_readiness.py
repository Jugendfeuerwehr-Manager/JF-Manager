"""Demand, matrix, bulk recording, handed-in evidence, own area and expiry reminders."""

import io
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.utils import timezone
from dynamic_preferences.registries import global_preferences_registry
from PIL import Image
from rest_framework.test import APIClient

from departments.models import Department, UserDepartmentRole
from members.models import Member
from notifications.models import InboxItem
from notifications.qualification_producers import remind_expiring_evidence
from portal.models import AccountLink
from qualifications.models import EvidenceSubmission, FunctionRequirement, Qualification, QualificationType
from servicebook.models import Attendance, Service

User = get_user_model()
READINESS, MATRIX = "/api/v1/readiness/", "/api/v1/qualifications/matrix/"
PORTAL = "/api/v1/portal/evidence/"
BULK, SUBMISSIONS, OWN = "/api/v1/qualifications/bulk/", "/api/v1/qualifications/submissions/", "/api/v1/my/evidence/"
VIEW, ADD = "qualifications.view_qualification", "qualifications.add_qualification"
MANAGE, HEALTH = "qualifications.manage_functionrequirement", "members.view_member_health"


def photo():
    buffer = io.BytesIO()
    Image.new("RGB", (8, 8)).save(buffer, "PNG")
    return SimpleUploadedFile("urkunde.png", buffer.getvalue(), "image/png")


class ReadinessCase(TestCase):
    def setUp(self):
        global_preferences_registry.manager()["modules__readiness"] = True
        self.today = timezone.localdate()
        self.mitte = Department.objects.create(name="Mitte", code="m", kind="einsatz")
        self.nord = Department.objects.create(name="Nord", code="n", kind="einsatz")
        self.course = self.type("AGT-Lehrgang")
        self.drill = self.type("Belastungsübung", expires=True, validity_period=12)
        self.g26 = self.type("Eignung Atemschutz", expires=True, validity_period=36, is_medical=True)
        self.leader = self.type("Gruppenführer")
        self.squad = self.type("Truppführer")
        self.leader.includes.add(self.squad)
        self.anna, self.ben, self.cleo = (self.member(n, self.mitte) for n in ("Anna", "Ben", "Cleo"))
        self.nele = self.member("Nele", self.nord)
        self.function = FunctionRequirement.objects.create(department=self.mitte, name="Atemschutz", needed=2)
        self.function.types.set([self.course, self.drill, self.g26])
        for person, drill, g26 in ((self.anna, 200, 400), (self.ben, 40, -5)):
            self.give(person, self.course)
            self.give(person, self.drill, drill)
            self.give(person, self.g26, g26)

    def type(self, name, **extra):
        return QualificationType.objects.create(name=name, **extra)

    def member(self, name, department):
        row = Member.objects.create(name=name, lastname="Test")
        row.departments.add(department)
        return row

    def give(self, member, kind, left=None):
        expires = None if left is None else self.today + timedelta(days=left)
        return Qualification.objects.create(
            member=member, type=kind, date_acquired=self.today - timedelta(days=300), date_expires=expires
        )

    def client_for(self, name, *permissions, department=None, member=None, portal=False):
        kind = User.AccountKind.PORTAL if portal else User.AccountKind.STAFF
        user = User.objects.create_user(name, f"{name}@example.org", "x", account_kind=kind)
        if permissions:
            group = Group.objects.create(name=name)
            for permission in permissions:
                app, code = permission.split(".")
                group.permissions.add(Permission.objects.get(content_type__app_label=app, codename=code))
            UserDepartmentRole.objects.create(user=user, department=department or self.mitte).groups.add(group)
        if member:
            AccountLink.objects.create(user=user, member=member, status=AccountLink.Status.CONFIRMED)
        client = APIClient(SERVER_NAME="localhost")
        client.force_authenticate(user)
        client.account = user
        return client


class OverviewTests(ReadinessCase):
    def function_of(self, client):
        return client.get(READINESS).json()["functions"][0]

    def test_health_right_decides_what_counts(self):
        row = self.function_of(self.client_for("arzt", VIEW, HEALTH))
        self.assertEqual((row["available"], row["provisional"], len(row["types"])), (1, False, 3))
        self.assertEqual({p["name"]: p["state"] for p in row["people"]}, {"Ben Test": "missing", "Anna Test": "ready"})

        client = self.client_for("ohne", VIEW)
        row = self.function_of(client)
        self.assertEqual((row["available"], row["expiring"], row["provisional"]), (2, 1, True))
        self.assertNotContains(client.get(READINESS), "Eignung")
        self.assertNotContains(client.get(MATRIX), "Eignung")
        # Ohne das Recht hängt die Antwort nicht davon ab, ob die Eignung vorliegt
        before = client.get(READINESS).json()
        Qualification.objects.filter(type=self.g26).delete()
        self.assertEqual(client.get(READINESS).json(), before)

    def test_access(self):
        self.assertIn(APIClient().get(READINESS).status_code, (401, 403))
        nobody, foreign = self.client_for("niemand"), self.client_for("nord", VIEW, MANAGE, department=self.nord)
        for url in (READINESS, MATRIX, BULK, SUBMISSIONS):
            self.assertEqual(nobody.get(url).status_code, 403, url)
        self.assertEqual(foreign.get(READINESS, {"department": self.mitte.pk}).status_code, 404)
        self.assertEqual(foreign.get(MATRIX, {"department": self.mitte.pk}).status_code, 404)
        self.assertEqual(
            foreign.patch(f"{READINESS}{self.function.pk}/", {"needed": 9}, format="json").status_code, 404
        )

    def test_demand_needs_its_own_right(self):
        reader, chief = self.client_for("leser", VIEW), self.client_for("chef", VIEW, MANAGE)
        data = {"department": self.mitte.pk, "name": "Truppführung", "needed": 4, "types": [self.squad.pk]}
        self.assertEqual(reader.post(READINESS, data, format="json").status_code, 403)
        created = chief.post(READINESS, data, format="json")
        self.assertEqual(created.status_code, 201, created.content)
        self.assertEqual(chief.post(READINESS, data, format="json").status_code, 400)
        self.assertEqual(chief.post(READINESS, {**data, "department": self.nord.pk}, format="json").status_code, 403)
        url = f"{READINESS}{created.json()['id']}/"
        self.assertEqual(reader.delete(url).status_code, 403)
        self.assertEqual(chief.patch(url, {"needed": 5}, format="json").json()["needed"], 5)
        self.assertEqual(chief.delete(url).status_code, 204)
        chief.patch(f"{READINESS}{self.function.pk}/", {"types": [self.course.pk]}, format="json")
        self.assertEqual(set(self.function.types.all()), {self.course, self.g26})  # die verborgene bleibt

    def test_module_off(self):
        global_preferences_registry.manager()["modules__readiness"] = False
        client = self.client_for("leser", VIEW)
        self.assertEqual(client.get(READINESS).status_code, 404)
        self.assertEqual(client.get(MATRIX).status_code, 200)

    def test_matrix_marks_higher_types_and_expiry(self):
        self.give(self.cleo, self.leader)
        data = self.client_for("leser", VIEW, HEALTH).get(MATRIX).json()
        cells = {p["name"]: p["cells"] for p in data["people"]}
        self.assertEqual([p["name"] for p in data["people"]], ["Anna Test", "Ben Test", "Cleo Test"])
        self.assertEqual(cells["Ben Test"][str(self.g26.pk)]["state"], "expired")
        self.assertEqual(cells["Ben Test"][str(self.drill.pk)]["state"], "soon")
        self.assertNotIn(str(self.squad.pk), cells["Cleo Test"])  # niemand hält ihn, keine Funktion braucht ihn
        self.function.types.add(self.squad)
        data = self.client_for("leser2", VIEW).get(MATRIX).json()
        self.assertEqual(
            data["people"][2]["cells"][str(self.squad.pk)], {"state": "valid", "until": None, "via": "Gruppenführer"}
        )


class BulkTests(ReadinessCase):
    def data(self, *members, **extra):
        people = [{"member": m.pk, "passed": True} for m in members]
        return {"type": self.drill.pk, "date_acquired": str(self.today), "people": people, **extra}

    def test_everyone_or_nobody(self):
        client = self.client_for("ausbildung", VIEW, ADD)
        count = Qualification.objects.count()
        failed = client.post(BULK, self.data(self.anna, self.nele), format="json")
        self.assertEqual((failed.status_code, list(failed.json()["errors"])), (400, [str(self.nele.pk)]))
        self.assertEqual(Qualification.objects.count(), count)
        body = self.data(self.anna, self.cleo, issued_by="Kreis")
        body["people"][1]["passed"] = False
        self.assertEqual(client.post(BULK, body, format="json").json(), {"created": 2})
        anna = Qualification.objects.get(member=self.anna, date_acquired=self.today)
        self.assertEqual(
            (anna.issued_by, anna.created_by, anna.date_expires.year), ("Kreis", client.account, self.today.year + 1)
        )
        cleo = Qualification.objects.get(member=self.cleo)
        self.assertIs(cleo.passed, False)
        self.assertEqual(client.post(BULK, self.data(self.anna), format="json").status_code, 400)  # doppelt

    def test_rights_and_four_eyes(self):
        self.assertEqual(
            self.client_for("leser", VIEW).post(BULK, self.data(self.anna), format="json").status_code, 400
        )
        self.assertEqual(self.client_for("leser2", VIEW).get(BULK).status_code, 403)
        client = self.client_for("ausbildung", VIEW, ADD, member=self.anna)
        own = client.post(BULK, self.data(self.anna), format="json")
        self.assertIn("Vier-Augen", own.json()["errors"][str(self.anna.pk)])
        medical = {**self.data(self.ben), "type": self.g26.pk}
        self.assertEqual(client.post(BULK, medical, format="json").status_code, 400)
        self.assertEqual(client.get(BULK, {"type": self.g26.pk}).status_code, 403)
        self.assertIn(APIClient().post(BULK, {}, format="json").status_code, (401, 403))

    def test_candidates_and_attendance(self):
        service = Service.objects.create(
            department=self.mitte, topic="Strecke", start=timezone.now() - timedelta(days=2), end=timezone.now()
        )
        Attendance.objects.create(service=service, person=self.anna, state="A")
        Attendance.objects.create(service=service, person=self.ben, state="E")
        plain = self.client_for("ausbildung", VIEW, ADD).get(BULK, {"type": self.drill.pk}).json()
        self.assertEqual(plain["services"], [])
        client = self.client_for("dienstbuch", VIEW, ADD, "servicebook.view_attendance", member=self.ben)
        data = client.get(BULK, {"type": self.drill.pk}).json()
        self.assertEqual(data["services"][0]["present"], [self.anna.pk])
        self.assertEqual([p["own"] for p in data["people"]], [False, True, False])
        self.assertEqual(data["people"][1]["current"]["state"], "soon")


class SubmissionTests(ReadinessCase):
    def hand_in(self, client, kind=None):
        return client.post(
            OWN,
            {"type": (kind or self.drill).pk, "date_acquired": str(self.today), "file": photo()},
            format="multipart",
        )

    def test_photo_counts_only_after_the_check(self):
        cleo = self.client_for("cleo", member=self.cleo)
        checker = self.client_for("ausbildung", VIEW, ADD)
        self.assertEqual(self.hand_in(cleo).status_code, 201)
        self.assertFalse(Qualification.objects.filter(member=self.cleo).exists())
        row = checker.get(SUBMISSIONS).json()["results"][0]
        url = f"{SUBMISSIONS}{row['id']}/"
        self.assertEqual(checker.get(f"{url}file/").status_code, 200)
        self.assertEqual(checker.post(f"{url}decide/", {"accept": False}, format="json").status_code, 400)
        self.assertEqual(checker.post(f"{url}decide/", {"accept": True}, format="json").status_code, 200)
        record = Qualification.objects.get(member=self.cleo)
        self.assertEqual((record.attachments.count(), record.created_by), (1, checker.account))
        self.assertEqual(checker.post(f"{url}decide/", {"accept": True}, format="json").status_code, 400)
        self.assertEqual(cleo.get(OWN).json()["submissions"][0]["status"], "accepted")
        self.assertEqual(InboxItem.objects.get(kind="evidence_submitted").task_state, "done")

    def test_who_may_check(self):
        cleo = self.client_for("cleo", VIEW, ADD, HEALTH, member=self.cleo)
        self.hand_in(cleo, self.g26)
        url = f"{SUBMISSIONS}{EvidenceSubmission.objects.get().pk}/"
        self.assertEqual(cleo.post(f"{url}decide/", {"accept": True}, format="json").status_code, 400)  # eigener
        for client in (
            self.client_for("ohne-gesundheit", VIEW, ADD),
            self.client_for("nur-lesen", VIEW, HEALTH),
            self.client_for("nord", VIEW, ADD, HEALTH, department=self.nord),
        ):
            self.assertEqual(client.get(SUBMISSIONS).json()["count"], 0)
            self.assertEqual(client.get(f"{url}file/").status_code, 404)
            self.assertEqual(client.post(f"{url}decide/", {"accept": True}, format="json").status_code, 404)
        self.assertEqual(self.client_for("arzt", VIEW, ADD, HEALTH).get(SUBMISSIONS).json()["count"], 1)

    def test_only_photos_and_pdfs(self):
        cleo = self.client_for("cleo", member=self.cleo)
        text = SimpleUploadedFile("n.txt", b"hallo", "text/plain")
        body = {"type": self.drill.pk, "date_acquired": str(self.today), "file": text}
        self.assertEqual(cleo.post(OWN, body, format="multipart").status_code, 400)


class OwnEvidenceTests(ReadinessCase):
    def test_own_area(self):
        self.assertIn(APIClient().get(OWN).status_code, (401, 403))
        self.assertEqual(self.client_for("unverknuepft").get(OWN).status_code, 403)
        portal = self.client_for("anna", member=self.anna, portal=True)
        staff = self.client_for("ben", member=self.ben)
        self.assertEqual((portal.get(OWN).status_code, staff.get(PORTAL).status_code), (403, 403))
        for client, url in ((staff, OWN), (portal, PORTAL)):
            response = client.get(url)
            self.assertEqual(response.status_code, 200, response.content)
            data = response.json()
            self.assertEqual(data["functions"][0]["name"], "Atemschutz")
            self.assertEqual(len(data["evidence"]), 3)  # die eigene Eignung sieht die Person selbst
        self.assertNotContains(response, "Ben")


class ReminderTests(ReadinessCase):
    def setUp(self):
        super().setUp()
        self.noon = timezone.localtime().replace(hour=12)
        self.client_for("ben", member=self.ben)

    def test_off_by_default_then_once_per_stage(self):
        self.assertEqual(remind_expiring_evidence(self.noon), 0)
        global_preferences_registry.manager()["service__qualification_reminders"] = True
        self.assertEqual(remind_expiring_evidence(self.noon.replace(hour=3)), 0)
        self.assertEqual([remind_expiring_evidence(self.noon) for _ in range(2)], [1, 0])
        item = InboxItem.objects.get(kind="evidence_expiring")
        self.assertIn("Belastungsübung", item.title)
        self.assertNotIn("Belastungsübung", item.push_text)
        later = self.noon + timedelta(days=15)
        self.assertEqual([remind_expiring_evidence(later) for _ in range(2)], [1, 0])
        self.assertEqual(InboxItem.objects.filter(kind="evidence_expiring").count(), 2)

    def test_renewed_evidence_is_quiet(self):
        global_preferences_registry.manager()["service__qualification_reminders"] = True
        Qualification.objects.create(member=self.ben, type=self.drill, date_acquired=self.today)
        self.assertEqual(remind_expiring_evidence(self.noon), 0)
