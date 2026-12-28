"""PART-05.2: hidden services are not revealed by any endpoint (issue #57, E21)."""

import re
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from django.core.cache import cache
from django.core.files.base import ContentFile
from django.test import TestCase
from django.urls import URLResolver, get_resolver
from django.utils import timezone
from rest_framework.test import APIClient

from members.models import Attachment, Event, EventType
from notifications.services import can_read
from participation import service as participation_service
from participation.models import StaffCircle, StaffResponse
from participation.signals import session_published
from participation.tests.helpers import configure, future_day, make_member, make_session
from participation.tests.staff_helpers import StaffWorld, make_role, make_staff
from portal.models import AccountLink
from servicebook.attendance_report import attendance_report
from servicebook.models import Attendance, Service, StaffAttendance
from training.models import LibraryBlock, TrainingBlock, TrainingSession
from training.visibility import can_see, visible_services, visible_sessions
from training.workflow import sync_linked_service

User = get_user_model()
SECRET = "Geheimtreffen"
HIDDEN_ID = 987654321  # one id for every hidden record, so an accidental match is impossible


def api_paths():
    """Every API route with ``HIDDEN_ID`` in place of all parameters."""

    def walk(patterns, prefix):
        for entry in patterns:
            part = str(entry.pattern)
            if "format" in part:
                continue
            part = re.sub(r"\(\?P<\w+>(?:[^()]|\([^()]*\))*\)", str(HIDDEN_ID), part)
            part = re.sub(r"<[^>]+>", str(HIDDEN_ID), part)
            part = part.replace("^", "").replace("$", "").replace("\\", "")
            if isinstance(entry, URLResolver):
                yield from walk(entry.url_patterns, prefix + part)
            else:
                yield prefix + part

    return sorted({"/" + path for path in walk(get_resolver().url_patterns, "") if path.startswith("api/v1/")})


class HiddenServiceCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        StaffWorld.build(cls)
        cls.day = future_day(6)
        cls.session = make_session(
            cls.dept,
            pk=HIDDEN_ID,
            day=cls.day,
            title=SECRET,
            location=f"{SECRET}-Ort",
            notes=f"{SECRET}-Notiz",
            restricted=True,
        )
        cls.config = configure(cls.session, staff_request=True)
        cls.config.staff_users.add(cls.anna)
        sync_linked_service(cls.session)
        cls.entry = Service.objects.get(training_session=cls.session)
        Service.objects.filter(pk=cls.entry.pk).delete()
        cls.entry.pk = HIDDEN_ID
        cls.entry.save(force_insert=True)
        cls.library = LibraryBlock.objects.create(pk=HIDDEN_ID, title="Knoten")
        cls.block = TrainingBlock.objects.create(
            pk=HIDDEN_ID,
            session=cls.session,
            title=f"{SECRET}-Baustein",
            duration_minutes=30,
            start_offset_minutes=0,
            library_block=cls.library,
        )
        cls.member = make_member(cls.dept, pk=HIDDEN_ID)
        cls.public = make_session(cls.dept, day=cls.day, title="Offener Abend")

    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)

    def client_for(self, user):
        client = APIClient()
        client.force_authenticate(user)
        return client


class SweepTests(HiddenServiceCase):
    """Calls every readable API route as accounts that must not know the service."""

    QUERIES = (
        f"/api/v1/participation/sessions/news/?ids={HIDDEN_ID}",
        f"/api/v1/servicebook/attendances/by_member/?member_id={HIDDEN_ID}",
        f"/api/v1/servicebook/attendances/?service={HIDDEN_ID}",
        "/api/v1/servicebook/services/?limit=100",
        "/api/v1/training/sessions/?limit=100",
        f"/api/v1/training/blocks/?session={HIDDEN_ID}",
        "/api/v1/servicebook/services/?search=Geheim",
    )

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        # Every reading right in the department and attendance, but no planning.
        everything = make_role("Alles lesen")
        everything.permissions.set(Permission.objects.filter(codename__startswith="view_"))
        cls.all_reader = make_staff("alleslesend", cls.dept, everything, cls.care)
        cls.portal = User.objects.create_user("p@example.invalid", password="x", account_kind="portal")
        AccountLink.objects.create(user=cls.portal, member=cls.member, status="confirmed")
        Attendance.objects.create(service=cls.entry, person=cls.member, state="A")
        StaffAttendance.objects.create(service=cls.entry, person=cls.anna, state="A")
        block_type = ContentType.objects.get_for_model(TrainingBlock)
        Attachment.objects.create(
            pk=HIDDEN_ID,
            content_type=block_type,
            object_id=cls.block.pk,
            name=f"{SECRET}-Anhang",
            file=ContentFile(SECRET.encode(), name="x.txt"),
        )
        kind = EventType.objects.create(name="Notiz")
        Event.objects.create(member=cls.member, type=kind, service=cls.entry, datetime=timezone.now())

    def read(self, client, path):
        response = client.get(path)
        content = b"".join(response.streaming_content) if response.streaming else response.content
        return response.status_code, content.decode("utf-8", "replace")

    def sweep(self, user):
        client = self.client_for(user)
        client.raise_request_exception = False
        found, answered = [], 0
        for path in [*api_paths(), *self.QUERIES]:
            status, text = self.read(client, path)
            answered += status == 200
            if SECRET in text:
                found.append(path)
        return found, answered

    def test_planner_finds_the_service_so_the_sweep_can_find_leaks(self):
        self.planner.department_roles.get().groups.add(self.care)
        found, _ = self.sweep(self.planner)
        for path in (
            f"/api/v1/training/sessions/{HIDDEN_ID}/",
            "/api/v1/training/sessions/",
            f"/api/v1/training/blocks/{HIDDEN_ID}/",
            f"/api/v1/training/blocks/{HIDDEN_ID}/attachments/",
            f"/api/v1/training/library/{HIDDEN_ID}/usages/",
            f"/api/v1/servicebook/services/{HIDDEN_ID}/",
            "/api/v1/servicebook/services/overview/",
            "/api/v1/servicebook/attendances/",
            f"/api/v1/participation/sessions/{HIDDEN_ID}/registrations/",
        ):
            self.assertIn(path, found)

    def test_no_route_reveals_it_to_a_reader(self):
        found, answered = self.sweep(self.all_reader)
        self.assertEqual(found, [])
        self.assertGreater(answered, 40)

    def test_no_route_reveals_it_to_a_portal_account(self):
        found, answered = self.sweep(self.portal)
        self.assertEqual(found, [])
        self.assertGreater(answered, 3)

    def test_still_hidden_after_the_exercise_was_deleted(self):
        response = self.client_for(self.planner).delete(f"/api/v1/training/sessions/{HIDDEN_ID}/")
        self.assertEqual(response.status_code, 204)
        self.entry.refresh_from_db()
        self.assertIsNone(self.entry.training_session_id)
        self.assertEqual(self.sweep(self.all_reader)[0], [])

    def test_unknown_and_hidden_ids_get_the_same_answer(self):
        client = self.client_for(self.all_reader)
        for path in (
            "/api/v1/training/sessions/{}/",
            "/api/v1/servicebook/services/{}/",
            "/api/v1/servicebook/services/{}/attendance_board/",
            "/api/v1/participation/sessions/{}/config/",
            "/api/v1/participation/sessions/{}/registrations/",
        ):
            hidden, unknown = (client.get(path.format(pk)) for pk in (HIDDEN_ID, 424242))
            self.assertEqual((hidden.status_code, hidden.json()), (404, unknown.json()), path)
        member_url = "/api/v1/members/events/"
        body = {"member": self.member.pk, "type_id": EventType.objects.get().pk, "datetime": timezone.now()}
        self.all_reader.user_permissions.add(Permission.objects.get(codename="add_event"))
        client = self.client_for(User.objects.get(pk=self.all_reader.pk))
        answers = [client.post(member_url, {**body, "service": pk}, format="json") for pk in (HIDDEN_ID, 424242)]
        texts = [str(a.json()).replace(str(HIDDEN_ID), "N").replace("424242", "N") for a in answers]
        self.assertEqual(texts[0], texts[1])


class WhoSeesItTests(HiddenServiceCase):
    def assertSeen(self, user, expected):
        user = User.objects.get(pk=user.pk)
        self.assertEqual(can_see(user, self.session), expected, user.username)
        sessions = visible_sessions(user, TrainingSession.objects.all())
        services = visible_services(user, Service.objects.all())
        self.assertEqual(sessions.filter(pk=self.session.pk).exists(), expected, user.username)
        self.assertEqual(services.filter(pk=self.entry.pk).exists(), expected, user.username)
        self.assertTrue(sessions.filter(pk=self.public.pk).exists())
        self.assertEqual(
            can_read(user, self.entry, "servicebook.view_service"),
            expected and can_read(user, Service(department=self.dept), "servicebook.view_service"),
        )

    def test_selected_people_and_planners(self):
        self.assertSeen(self.anna, True)
        self.assertSeen(self.planner, True)
        for user in (self.bert, self.reader, self.buyer, self.stranger):
            self.assertSeen(user, False)
        self.assertEqual(
            self.client_for(self.anna).get(f"/api/v1/training/sessions/{HIDDEN_ID}/").json()["restricted"], True
        )

    def test_circle_members(self):
        circle = StaffCircle.objects.create(name="Führung", department=self.dept)
        circle.users.add(self.bert)
        self.config.staff_circles.add(circle)
        self.assertSeen(self.bert, True)
        circle.users.clear()
        self.assertSeen(self.bert, False)
        circle.roles.add(self.reading)
        self.assertSeen(self.reader, True)

    def test_creator_lead_and_people_who_answered_or_attended(self):
        TrainingSession.objects.filter(pk=self.session.pk).update(created_by=self.bert)
        self.assertSeen(self.bert, True)
        self.entry.operations_manager.add(self.reader)
        self.assertSeen(self.reader, True)
        StaffResponse.objects.create(
            session=self.session, user=self.buyer, state="yes", source="self", responded_at=timezone.now()
        )
        self.assertSeen(self.buyer, True)
        StaffAttendance.objects.create(service=self.entry, person=self.stranger, state="A")
        self.assertTrue(visible_services(self.stranger, Service.objects.all()).filter(pk=HIDDEN_ID).exists())

    def test_planner_of_another_department_and_organisation(self):
        self.stranger.department_roles.get().groups.add(self.planning)
        self.assertSeen(self.stranger, False)
        chief = make_staff("orga")
        chief.user_permissions.add(
            Permission.objects.get(codename="can_access_all_departments"),
            Permission.objects.get(codename="can_manage_training"),
        )
        self.assertSeen(chief, True)
        reader = make_staff("orgaleser", is_staff=True)
        reader.user_permissions.add(
            Permission.objects.get(codename="can_access_all_departments"),
            Permission.objects.get(codename="view_trainingsession"),
        )
        self.assertSeen(reader, False)


class MembersAreNotConcernedTests(HiddenServiceCase):
    def test_no_target_group_on_either_way(self):
        self.assertFalse(participation_service.target_sessions_for(self.member).filter(pk=HIDDEN_ID).exists())
        self.assertTrue(participation_service.target_sessions_for(self.member).filter(pk=self.public.pk).exists())
        self.assertFalse(participation_service.is_target_member(self.session, self.member.pk))

    def test_attendance_there_does_not_change_member_rates(self):
        services = Service.objects.all()
        day = timedelta(days=1)
        Attendance.objects.create(service=self.entry, person=self.member, state="F")
        StaffAttendance.objects.create(service=self.entry, person=self.anna, state="A")
        report = attendance_report(services, self.day - day, self.day + day)
        self.assertEqual(report["members"]["people"], [])
        self.assertEqual(len(report["staff"]["people"]), 1)

    def test_board_lists_no_members(self):
        self.anna.department_roles.get().groups.add(self.care)
        board = self.client_for(self.anna).get(f"/api/v1/servicebook/services/{HIDDEN_ID}/attendance_board/").json()
        self.assertEqual(board["members"], [])
        self.assertIn(self.anna.pk, [row["id"] for row in board["staff"]])


class CreateHiddenTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        StaffWorld.build(cls)
        cls.planner.department_roles.get().groups.add(make_role("Dienste", "servicebook.add_service"))

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(User.objects.get(pk=self.planner.pk))
        self.body = {
            "title": SECRET,
            "date": future_day(5).isoformat(),
            "start_time": "19:00",
            "end_time": "20:00",
            "department": self.dept.pk,
            "status": "published",
            "restricted": True,
            "staff_users": [self.anna.pk],
        }

    def test_published_at_once_but_never_offered_to_everybody(self):
        seen = []

        def listener(sender, session, **kwargs):
            seen.append((session.restricted, participation_service.participation_for(session)[1]))

        session_published.connect(listener)
        self.addCleanup(session_published.disconnect, listener)
        with (
            patch("notifications.services.effective_push", return_value={"enabled": True}),
            self.captureOnCommitCallbacks(execute=True),
        ):
            response = self.client.post("/api/v1/training/sessions/", self.body, format="json")
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(seen, [(True, True)])
        self.assertTrue(Service.objects.get(training_session=response.json()["id"]).restricted)
        self.assertNotIn("staff_users", response.json())

    def test_service_book_creates_it_hidden(self):
        start = timezone.localtime() + timedelta(days=3)
        start = start.replace(hour=18, minute=0, second=0, microsecond=0)
        body = {
            "topic": SECRET,
            "start": start.isoformat(),
            "end": (start + timedelta(hours=1)).isoformat(),
            "department": self.dept.pk,
            "create_training_session": True,
            "restricted": True,
            "staff_users": [self.anna.pk],
        }
        response = self.client.post("/api/v1/servicebook/services/", body, format="json")
        self.assertEqual(response.status_code, 201, response.content)
        session = TrainingSession.objects.get()
        self.assertEqual((session.restricted, session.servicebook_entry.restricted), (True, True))
        self.assertEqual(list(session.participation.staff_users.all()), [self.anna])
        body["create_training_session"] = False
        response = self.client.post("/api/v1/servicebook/services/", body, format="json")
        self.assertEqual(response.status_code, 400)

    def test_foreign_people_and_circles_are_refused(self):
        circle = StaffCircle.objects.create(name="Nord", department=self.other_dept)
        for change in ({"staff_users": [self.stranger.pk]}, {"staff_circles": [circle.pk]}):
            response = self.client.post("/api/v1/training/sessions/", {**self.body, **change}, format="json")
            self.assertEqual(response.status_code, 400)
        self.assertFalse(TrainingSession.objects.exists())

    def test_later_changes_go_through_the_configuration(self):
        pk = self.client.post("/api/v1/training/sessions/", self.body, format="json").json()["id"]
        url = f"/api/v1/training/sessions/{pk}/"
        same = {"title": "Neu", "restricted": True, "confirm_service_change": True}
        self.assertEqual(self.client.patch(url, same, format="json").status_code, 200)
        self.assertEqual(self.client.patch(url, {"restricted": False}, format="json").status_code, 400)

    def test_copies_stay_hidden_with_the_same_people(self):
        pk = self.client.post("/api/v1/training/sessions/", self.body, format="json").json()["id"]
        response = self.client.post(
            f"/api/v1/training/sessions/{pk}/copy/", {"date": future_day(9).isoformat()}, format="json"
        )
        self.assertEqual(response.status_code, 201, response.content)
        copy = TrainingSession.objects.get(pk=response.json()["id"])
        self.assertTrue(copy.restricted)
        self.assertEqual(list(copy.participation.staff_users.all()), [self.anna])
