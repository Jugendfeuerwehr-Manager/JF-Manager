"""Deleting applications and text blocks. Fictional data."""

import copy

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.storage import default_storage
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from admissions.models import AdmissionTextBlock, Application, ApplicationFile, CommitteeMeeting, Seal
from admissions.services import decisions, takeover, vouchers
from admissions.services import forms as form_service
from admissions.services.submission import SUBJECT, submit
from admissions.services.verification import verify_public
from admissions.tests.test_applications import MEDIA, child_answers
from admissions.tests.test_forms import element, publish_privacy_text
from departments.models import Department
from members.models import Member, Status
from membership.tests.test_lifecycle import role
from notifications import inbox
from notifications.models import InboxItem

User = get_user_model()
APPLICATIONS = "/api/v1/admissions/applications/"
TEXT_BLOCKS = "/api/v1/admissions/text-blocks/"


class RemovalTestBase(APITestCase):
    def setUp(self):
        cache.clear()
        self.mitte = Department.objects.create(name="Mitte", code="adm-rm-mitte")
        self.nord = Department.objects.create(name="Nord", code="adm-rm-nord")
        trial = Status.objects.create(name="Anwärter", category=Status.Category.TRIAL)
        self.form = form_service.create_form(department=self.mitte, title="Aufnahmeantrag")
        self.form.initial_status = trial
        self.form.save()
        publish_privacy_text()

    def login(self, department=None, *codenames, superuser=False):
        if superuser:
            user = User.objects.create_superuser("chef", password="x")
        else:
            user = User.objects.create_user(f"u-{User.objects.count()}", password="x")
            role(user, department, *codenames)
        self.client.force_authenticate(user)
        return user


@override_settings(MEDIA_ROOT=MEDIA)
class ApplicationRemovalTests(RemovalTestBase):
    def setUp(self):
        super().setUp()
        form_service.publish(self.form)
        _, code = vouchers.create_voucher(self.form, label="Mia")
        self.application, self.submission_seal = submit(code, child_answers())

    def url(self, suffix=""):
        return f"{APPLICATIONS}{self.application.pk}/{suffix}"

    def decide_in_meeting(self):
        meeting = CommitteeMeeting.objects.create(
            department=self.mitte, body="Jugendausschuss", date=timezone.localdate()
        )
        decisions.record_decision(self.application, outcome="approved", decided_on=meeting.date, meeting=meeting)
        self.application.refresh_from_db()
        return meeting

    def test_anonymous_cannot_delete(self):
        self.assertIn(self.client.delete(self.url()).status_code, (401, 403))
        self.assertIn(self.client.get(self.url("deletion-impact/")).status_code, (401, 403))
        self.assertTrue(Application.objects.filter(pk=self.application.pk).exists())

    def test_committee_without_management_right_cannot_delete(self):
        self.login(self.mitte, "view_application", "record_decision", "view_committeemeeting")
        self.assertFalse(self.client.get(self.url()).json()["can_delete"])
        self.assertEqual(self.client.get(self.url("deletion-impact/")).status_code, 403)
        self.assertEqual(self.client.delete(self.url()).status_code, 403)
        self.assertTrue(Application.objects.filter(pk=self.application.pk).exists())

    def test_foreign_department_does_not_find_the_application(self):
        self.login(self.nord, "view_application", "take_over_application")
        self.assertEqual(self.client.get(self.url("deletion-impact/")).status_code, 404)
        self.assertEqual(self.client.delete(self.url()).status_code, 404)
        self.assertTrue(Application.objects.filter(pk=self.application.pk).exists())

    def test_department_youth_director_deletes_application_files_and_decisions(self):
        meeting = self.decide_in_meeting()
        paths = list(self.application.files.values_list("file", flat=True))
        self.assertTrue(paths)
        user = self.login(self.mitte, "view_application", "take_over_application")
        inbox.notify(
            kind="admission_submitted",
            category=InboxItem.Category.REQUESTS,
            item_type=InboxItem.ItemType.TASK,
            title="Aufnahmeantrag",
            obj=self.application,
            recipients=[user],
        )

        self.assertTrue(self.client.get(self.url()).json()["can_delete"])
        impact = self.client.get(self.url("deletion-impact/")).json()
        self.assertEqual(impact["status"], "approved")
        self.assertEqual(impact["decision_count"], 1)
        self.assertEqual(impact["meetings"], [str(meeting)])
        self.assertEqual(impact["file_count"], len(paths))
        self.assertIsNone(impact["member"])
        self.assertEqual(impact["voucher"], "Mia")

        with self.captureOnCommitCallbacks(execute=True):  # django_cleanup removes files on commit
            self.assertEqual(self.client.delete(self.url()).status_code, 204)

        self.assertFalse(Application.objects.filter(pk=self.application.pk).exists())
        self.assertFalse(ApplicationFile.objects.exists())
        self.assertFalse(any(default_storage.exists(path) for path in paths))
        self.assertFalse(InboxItem.objects.filter(object_type=SUBJECT, object_id=self.application.pk).exists())
        self.assertEqual(meeting.decisions.count(), 0)
        # Seals are append-only and stay; the public check still answers, without a record.
        self.assertEqual(Seal.objects.filter(subject_id=self.application.pk).count(), 2)
        check = verify_public(self.submission_seal.public_id)
        self.assertTrue(check["valid"])
        self.assertFalse(check["content_checked"])

    def test_taken_over_application_can_go_while_the_member_stays(self):
        decisions.record_decision(self.application, outcome="approved", decided_on=timezone.localdate())
        member = takeover.take_over(self.application)
        self.login(self.mitte, "view_application", "take_over_application")
        impact = self.client.get(self.url("deletion-impact/")).json()
        self.assertEqual(impact["member"]["id"], member.pk)
        self.assertEqual(self.client.delete(self.url()).status_code, 204)
        self.assertTrue(Member.objects.filter(pk=member.pk).exists())

    def test_superuser_deletes_too(self):
        self.login(superuser=True)
        self.assertEqual(self.client.delete(self.url()).status_code, 204)
        self.assertFalse(Application.objects.filter(pk=self.application.pk).exists())


class TextBlockRemovalTests(RemovalTestBase):
    EDITOR = ("view_admissiontextblock", "change_admissiontextblock")

    def setUp(self):
        super().setUp()
        self.block = AdmissionTextBlock.objects.create(
            department=self.mitte, title="Hinweis", body="<p>Bitte Passbild</p>"
        )
        self.central = AdmissionTextBlock.objects.create(department=None, title="Zentral", body="<p>Für alle</p>")

    def url(self, block=None, suffix=""):
        return f"{TEXT_BLOCKS}{(block or self.block).pk}/{suffix}"

    def use_in_draft(self, block):
        schema = copy.deepcopy(self.form.draft_schema)
        element(schema, "e_photo_hint").update({"text_block": block.pk, "html": ""})
        form_service.save_draft(self.form, schema)

    def test_anonymous_cannot_delete(self):
        self.assertIn(self.client.delete(self.url()).status_code, (401, 403))
        self.assertIn(self.client.get(self.url(suffix="deletion-impact/")).status_code, (401, 403))
        self.assertTrue(AdmissionTextBlock.objects.filter(pk=self.block.pk).exists())

    def test_reader_cannot_delete(self):
        self.login(self.mitte, "view_admissiontextblock")
        listed = {item["id"]: item["can_edit"] for item in self.client.get(TEXT_BLOCKS).json()["results"]}
        self.assertEqual(listed, {self.block.pk: False, self.central.pk: False})
        self.assertEqual(self.client.delete(self.url()).status_code, 403)
        self.assertEqual(self.client.get(self.url(suffix="deletion-impact/")).status_code, 403)

    def test_foreign_department_does_not_find_the_block(self):
        self.login(self.nord, *self.EDITOR)
        self.assertEqual(self.client.delete(self.url()).status_code, 404)
        self.assertTrue(AdmissionTextBlock.objects.filter(pk=self.block.pk).exists())

    def test_department_editor_sees_but_cannot_delete_central_blocks(self):
        self.login(self.mitte, *self.EDITOR)
        listed = {item["id"]: item["can_edit"] for item in self.client.get(TEXT_BLOCKS).json()["results"]}
        self.assertEqual(listed, {self.block.pk: True, self.central.pk: False})
        self.assertEqual(self.client.delete(self.url(self.central)).status_code, 403)
        self.assertTrue(AdmissionTextBlock.objects.filter(pk=self.central.pk).exists())

    def test_deleting_keeps_the_text_in_drafts_and_published_versions(self):
        self.use_in_draft(self.block)
        version = form_service.publish(self.form)
        self.login(self.mitte, *self.EDITOR)

        impact = self.client.get(self.url(suffix="deletion-impact/")).json()
        self.assertEqual(impact, {"forms": [{"id": self.form.pk, "title": "Aufnahmeantrag"}]})
        self.assertEqual(self.client.delete(self.url()).status_code, 204)

        self.assertFalse(AdmissionTextBlock.objects.filter(pk=self.block.pk).exists())
        self.form.refresh_from_db()
        hint = element(self.form.draft_schema, "e_photo_hint")
        self.assertNotIn("text_block", hint)
        self.assertEqual(hint["html"], "<p>Bitte Passbild</p>")
        version.refresh_from_db()
        self.assertEqual(element(version.schema, "e_photo_hint")["html"], "<p>Bitte Passbild</p>")
        # The draft still publishes without the block.
        self.assertEqual(form_service.publish(self.form).version, 2)

    def test_organisation_wide_user_deletes_central_blocks(self):
        self.use_in_draft(self.central)
        self.login(superuser=True)
        self.assertEqual(self.client.delete(self.url(self.central)).status_code, 204)
        self.form.refresh_from_db()
        self.assertEqual(element(self.form.draft_schema, "e_photo_hint")["html"], "<p>Für alle</p>")
