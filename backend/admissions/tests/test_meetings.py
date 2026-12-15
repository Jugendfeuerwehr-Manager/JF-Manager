"""Editing and deleting committee meetings, including lifting their decisions. Fictional data."""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from admissions.models import AdmissionDecision, Application, CommitteeMeeting, Seal
from admissions.services import decisions, takeover, vouchers
from admissions.services import forms as form_service
from admissions.services.submission import submit
from admissions.services.verification import verify_application, verify_public
from admissions.tests.test_applications import MEDIA, child_answers
from admissions.tests.test_forms import publish_privacy_text
from departments.models import Department
from members.models import Status
from membership.tests.test_lifecycle import role
from notifications.models import InboxItem

User = get_user_model()
MEETINGS = "/api/v1/admissions/meetings/"
MANAGER_RIGHTS = ("view_application", "view_committeemeeting", "add_committeemeeting", "change_committeemeeting")


@override_settings(MEDIA_ROOT=MEDIA)
class MeetingManagementTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.mitte = Department.objects.create(name="Mitte", code="adm-meet-mitte")
        self.nord = Department.objects.create(name="Nord", code="adm-meet-nord")
        trial = Status.objects.create(name="Anwärter", category=Status.Category.TRIAL)
        self.form = form_service.create_form(department=self.mitte, title="Aufnahmeantrag")
        self.form.initial_status = trial
        self.form.save()
        publish_privacy_text()
        form_service.publish(self.form)
        self.today = timezone.localdate()
        self.meeting = CommitteeMeeting.objects.create(
            department=self.mitte, body="Jugendausschuss", date=self.today, protocol_ref="P-1"
        )

    def application(self):
        _, code = vouchers.create_voucher(self.form)
        application, _ = submit(code, child_answers())
        return application

    def decide(self, application, outcome="approved", meeting=None):
        decisions.record_decision(application, outcome=outcome, decided_on=self.today, meeting=meeting or self.meeting)
        application.refresh_from_db()
        return application

    def login(self, department=None, *codenames, superuser=False):
        if superuser:
            user = User.objects.create_superuser("chef", password="x")
        else:
            user = User.objects.create_user(f"u-{User.objects.count()}", password="x")
            role(user, department, *codenames)
        self.client.force_authenticate(user)
        return user

    def url(self, meeting=None, suffix=""):
        return f"{MEETINGS}{(meeting or self.meeting).pk}/{suffix}"

    # ── rights ─────────────────────────────────────────────────────────────

    def test_anonymous_can_neither_change_nor_delete(self):
        self.assertIn(self.client.patch(self.url(), {"body": "X"}, format="json").status_code, (401, 403))
        self.assertIn(self.client.delete(self.url()).status_code, (401, 403))
        self.assertIn(self.client.get(self.url(suffix="deletion-impact/")).status_code, (401, 403))
        self.assertTrue(CommitteeMeeting.objects.filter(pk=self.meeting.pk).exists())

    def test_committee_without_change_right_can_neither_change_nor_delete(self):
        self.login(self.mitte, "view_committeemeeting", "add_committeemeeting", "record_decision")
        self.assertEqual(self.client.patch(self.url(), {"body": "X"}, format="json").status_code, 403)
        self.assertEqual(self.client.delete(self.url()).status_code, 403)
        self.assertEqual(self.client.get(self.url(suffix="deletion-impact/")).status_code, 403)
        self.assertFalse(self.client.get(MEETINGS).json()["results"][0]["can_edit"])
        self.assertTrue(CommitteeMeeting.objects.filter(pk=self.meeting.pk).exists())

    def test_foreign_department_does_not_find_the_meeting(self):
        self.login(self.nord, *MANAGER_RIGHTS)
        self.assertEqual(self.client.patch(self.url(), {"body": "X"}, format="json").status_code, 404)
        self.assertEqual(self.client.delete(self.url()).status_code, 404)
        self.assertEqual(self.client.get(self.url(suffix="deletion-impact/")).status_code, 404)
        self.assertTrue(CommitteeMeeting.objects.filter(pk=self.meeting.pk).exists())

    def test_department_youth_director_cannot_move_a_meeting_to_a_foreign_department(self):
        self.login(self.mitte, *MANAGER_RIGHTS)
        response = self.client.patch(self.url(), {"department": self.nord.pk}, format="json")
        self.assertEqual(response.status_code, 400)
        self.meeting.refresh_from_db()
        self.assertEqual(self.meeting.department, self.mitte)

    # ── editing ────────────────────────────────────────────────────────────

    def test_meeting_without_decisions_can_be_changed_completely(self):
        self.login(self.mitte, *MANAGER_RIGHTS)
        self.assertTrue(self.client.get(MEETINGS).json()["results"][0]["can_edit"])
        yesterday = self.today - timedelta(days=1)
        response = self.client.patch(
            self.url(),
            {"body": "Vorstand", "date": str(yesterday), "protocol_ref": "P-2", "note": "Nachtrag"},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.meeting.refresh_from_db()
        self.assertEqual(
            (self.meeting.body, self.meeting.date, self.meeting.protocol_ref), ("Vorstand", yesterday, "P-2")
        )

    def test_sealed_fields_stay_once_the_meeting_has_decisions(self):
        application = self.decide(self.application())
        self.login(self.mitte, *MANAGER_RIGHTS)
        response = self.client.patch(
            self.url(), {"date": str(self.today - timedelta(days=1)), "protocol_ref": "neu"}, format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(set(response.json()), {"date", "protocol_ref"})
        response = self.client.patch(
            self.url(), {"body": "Jugendausschuss Mitte", "note": "Ort: Gerätehaus"}, format="json"
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertTrue(verify_application(application)["valid"])

    # ── deleting ───────────────────────────────────────────────────────────

    def test_empty_meeting_is_deleted(self):
        self.login(self.mitte, *MANAGER_RIGHTS)
        self.assertEqual(
            self.client.get(self.url(suffix="deletion-impact/")).json(), {"decisions": [], "can_delete": True}
        )
        self.assertEqual(self.client.delete(self.url()).status_code, 204)
        self.assertFalse(CommitteeMeeting.objects.filter(pk=self.meeting.pk).exists())

    def test_deleting_lifts_the_decisions_and_reopens_the_applications(self):
        approved = self.decide(self.application(), "approved")
        rejected = self.decide(self.application(), "rejected")
        self.login(self.mitte, *MANAGER_RIGHTS)

        impact = self.client.get(self.url(suffix="deletion-impact/")).json()
        self.assertTrue(impact["can_delete"])
        self.assertEqual(
            [(e["application"], e["restores_to"]) for e in impact["decisions"]],
            [(approved.pk, "submitted"), (rejected.pk, "submitted")],
        )

        with self.captureOnCommitCallbacks(execute=True):
            self.assertEqual(self.client.delete(self.url()).status_code, 204)

        self.assertFalse(CommitteeMeeting.objects.filter(pk=self.meeting.pk).exists())
        self.assertFalse(AdmissionDecision.objects.exists())
        for application in (approved, rejected):
            application.refresh_from_db()
            self.assertEqual(application.status, Application.Status.SUBMITTED)
            result = verify_application(application)
            self.assertTrue(result["valid"], result)
            self.assertEqual([s["kind"] for s in result["seals"]], ["submission", "decision", "decision_revoked"])
            self.assertEqual([s["revoked"] for s in result["seals"]], [False, True, False])
            revocation = Seal.objects.get(subject_id=application.pk, kind=Seal.Kind.DECISION_REVOKED)
            self.assertEqual(revocation.revokes.kind, Seal.Kind.DECISION)
            self.assertTrue(verify_public(revocation.revokes.public_id)["revoked"])
            self.assertTrue(
                InboxItem.objects.filter(
                    kind="admission_submitted", object_id=application.pk, task_state=InboxItem.TaskState.OPEN
                ).exists()
            )
        # The application can be decided again, and the chain stays intact.
        self.decide(
            approved,
            "approved",
            meeting=CommitteeMeeting.objects.create(department=self.mitte, body="J", date=self.today),
        )
        self.assertTrue(verify_application(approved)["valid"])

    def test_superuser_deletes_too(self):
        application = self.decide(self.application())
        self.login(superuser=True)
        self.assertEqual(self.client.delete(self.url()).status_code, 204)
        application.refresh_from_db()
        self.assertEqual(application.status, Application.Status.SUBMITTED)

    def test_a_lifted_decision_restores_the_earlier_deferral(self):
        application = self.decide(self.application(), "deferred")
        later = CommitteeMeeting.objects.create(department=self.mitte, body="Jugendausschuss", date=self.today)
        self.decide(application, "approved", meeting=later)
        self.login(self.mitte, *MANAGER_RIGHTS)

        # The first meeting's decision was followed by another one: it can no longer be lifted.
        impact = self.client.get(self.url(suffix="deletion-impact/")).json()
        self.assertFalse(impact["can_delete"])
        self.assertEqual(self.client.delete(self.url()).status_code, 400)
        self.assertTrue(CommitteeMeeting.objects.filter(pk=self.meeting.pk).exists())

        self.assertEqual(self.client.delete(self.url(later)).status_code, 204)
        application.refresh_from_db()
        self.assertEqual(application.status, Application.Status.DEFERRED)
        self.assertTrue(verify_application(application)["valid"])

    def test_taken_over_application_blocks_the_deletion(self):
        application = self.decide(self.application())
        takeover.take_over(application)
        self.login(self.mitte, *MANAGER_RIGHTS)
        impact = self.client.get(self.url(suffix="deletion-impact/")).json()
        self.assertEqual(impact["decisions"][0]["blocker"], "Der Antrag ist bereits als Mitglied übernommen.")
        response = self.client.delete(self.url())
        self.assertEqual(response.status_code, 400)
        self.assertIn("bereits als Mitglied übernommen", response.json()["detail"])
        application.refresh_from_db()
        self.assertEqual(application.status, Application.Status.TAKEN_OVER)
        self.assertEqual(application.decisions.count(), 1)
        self.assertFalse(Seal.objects.filter(kind=Seal.Kind.DECISION_REVOKED).exists())
