import io
import sys
import tempfile
from datetime import timedelta
from types import ModuleType
from unittest.mock import Mock, patch

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.utils import timezone
from docx import Document
from dynamic_preferences.registries import global_preferences_registry
from rest_framework.test import APIClient

from documents.models import DocumentTemplate
from documents.services import pdf
from documents.services.checking import TemplateProblem, check_operation_template
from documents.services.samples import build_sample
from documents.tests.helpers import docx_bytes
from members.models import ExportAudit
from operations import confirmations
from operations.models import OperationConfirmation, OperationPerson
from portal.models import AccountLink
from privacy.services.erasure import anonymize_member

from .base import OperationTestCase

Status = OperationConfirmation.Status


def text_of(content):
    document = Document(io.BytesIO(content))
    cells = [cell.text for table in document.tables for row in table.rows for cell in row.cells]
    return "\n".join([paragraph.text for paragraph in document.paragraphs] + cells)


def fake_pdf(documents):
    return [b"%PDF " + text_of(content).encode() for content in documents]


class ConfirmationTestCase(OperationTestCase):
    def setUp(self):
        super().setUp()
        media = tempfile.TemporaryDirectory()
        self.addCleanup(media.cleanup)
        settings = override_settings(MEDIA_ROOT=media.name)
        settings.enable()
        self.addCleanup(settings.disable)
        for patcher in (
            patch.object(pdf, "is_available", return_value=True),
            patch.object(pdf, "to_pdf", side_effect=fake_pdf),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)
        now = timezone.now().replace(second=30, microsecond=0)
        self.operation.alarm_at, self.operation.ended_at = now - timedelta(hours=5), now - timedelta(hours=2)
        self.operation.save()
        self.anna.email = "anna@example.org"
        self.anna.save()
        for member in (self.anna, self.ben):
            OperationPerson.objects.create(operation=self.operation, member=member, vehicle=self.hlf)
        self.list_url = f"{self.url}confirmations/"
        self.file_url = f"{self.list_url}download/"

    def send(self, client, *members, **data):
        with self.captureOnCommitCallbacks(execute=True):
            return client.post(self.list_url, self.body(*members, **data), format="json")

    def body(self, *members, **data):
        return {"people": [{"member": member.pk} for member in members], **data}

    def template(self, *paragraphs, department=None, **fields):
        return DocumentTemplate.objects.create(
            name="Eigene",
            kind=DocumentTemplate.Kind.OPERATION,
            department=department,
            file=SimpleUploadedFile("vorlage.docx", docx_bytes(*paragraphs)),
            original_filename="vorlage.docx",
            **fields,
        )


class AccessTests(ConfirmationTestCase):
    def test_rights(self):
        portal = get_user_model().objects.create_user("eltern", account_kind="portal")
        parent = APIClient(SERVER_NAME="localhost")
        parent.force_authenticate(portal)
        clients = {
            "anonymous": (APIClient(SERVER_NAME="localhost"), (401, 403)),
            "portal": (parent, (403,)),
            "no right": (self.client_for("ohne"), (403,)),
            "reads only": (self.client_for("leser", "view_operation"), (403,)),
            "vehicle report only": (self.client_for("fahrer", "view_operation", "write_vehicle_report"), (403,)),
            "other department": (
                self.client_for("fremd", "view_operation", "change_operation", department=self.nord),
                (404,),
            ),
        }
        for name, (client, expected) in clients.items():
            with self.subTest(name):
                self.assertIn(client.get(self.list_url).status_code, expected)
                self.assertIn(self.send(client, self.anna).status_code, expected)
                self.assertIn(client.post(self.file_url, self.body(self.anna), format="json").status_code, expected)
        self.assertFalse(OperationConfirmation.objects.exists())
        self.assertEqual(mail.outbox, [])

    def test_leadership_may_still_send_after_closing(self):
        self.operation.status = "finalized"
        self.operation.save()
        self.assertEqual(self.send(self.leadership(), self.anna).status_code, 202)

    def test_only_people_of_this_operation(self):
        client = self.leadership()
        for member in (self.nele, self.kid):
            response = self.send(client, member)
            self.assertEqual(response.status_code, 400)
            self.assertNotIn(member.name, response.content.decode())

    def test_no_address_and_nothing_about_breathing_apparatus_in_the_answer(self):
        answer = self.leadership().get(self.list_url)
        self.assertNotIn("anna@example.org", answer.content.decode())
        self.assertEqual(
            set(answer.json()["people"][0]), {"member", "name", "started_at", "ended_at", "has_email", "last"}
        )
        self.assertEqual(
            {p["name"]: p["has_email"] for p in answer.json()["people"]}, {"Anna Test": True, "Ben Test": False}
        )


class TimesTests(ConfirmationTestCase):
    def times(self, member):
        entry = next(e for e in confirmations.participations(self.operation) if e.member == member)
        return entry.started_at, entry.ended_at

    def test_alarm_until_the_end_of_the_operation(self):
        self.assertEqual(self.times(self.anna), (self.operation.alarm_at, self.operation.ended_at))

    def test_return_of_the_vehicle_and_own_times_come_first(self):
        self.line.returned_at = self.operation.ended_at - timedelta(minutes=30)
        self.line.save()
        self.assertEqual(self.times(self.anna)[1], self.line.returned_at)
        early = self.operation.alarm_at + timedelta(minutes=20)
        OperationPerson.objects.filter(member=self.anna).update(ended_at=early)
        self.assertEqual(self.times(self.anna)[1], early)

    def test_several_sections_become_one_span(self):
        middle = self.operation.alarm_at + timedelta(hours=1)
        OperationPerson.objects.filter(member=self.anna).update(ended_at=middle)
        OperationPerson.objects.create(operation=self.operation, member=self.anna, place="station", started_at=middle)
        self.assertEqual(self.times(self.anna), (self.operation.alarm_at, self.operation.ended_at))
        self.operation.ended_at = None
        self.assertIsNone(self.times(self.anna)[1])

    def test_former_members_get_none(self):
        anonymize_member(self.anna)
        self.assertEqual([e.member for e in confirmations.participations(self.operation)], [self.ben])

    def test_times_are_checked(self):
        client, alarm = self.leadership(), self.operation.alarm_at
        cases = (
            {"started_at": alarm - timedelta(hours=1)},
            {"ended_at": alarm - timedelta(minutes=1)},
            {"ended_at": timezone.now() + timedelta(hours=1)},
        )
        for case in cases:
            with self.subTest(case):
                people = [{"member": self.anna.pk, **case}]
                self.assertEqual(client.post(self.file_url, {"people": people}, format="json").status_code, 400)
        self.operation.ended_at = None
        self.operation.save()
        response = client.post(self.file_url, self.body(self.anna), format="json")
        self.assertIn("Das Ende fehlt noch", response.content.decode())
        # The browser sends whole minutes; the alarm at :30 seconds must not get in the way
        people = [
            {"member": self.anna.pk, "started_at": alarm.replace(second=0), "ended_at": alarm + timedelta(hours=1)}
        ]
        self.assertEqual(client.post(self.file_url, {"people": people}, format="json").status_code, 200)


class WordTests(ConfirmationTestCase):
    def test_one_page_per_person_with_surcharge(self):
        response = self.leadership().post(
            self.file_url, self.body(self.anna, self.ben, extra_minutes=45), format="json"
        )
        self.assertEqual(response.status_code, 200, response.content[:300])
        self.assertIn("Einsatzbestaetigung_", response["Content-Disposition"])
        text = text_of(response.content)
        until = timezone.localtime(self.operation.ended_at + timedelta(minutes=45))
        for expected in ("Anna Test", "Ben Test", f"{until:%d.%m.%Y, %H:%M} Uhr", "45 Minuten", "Mitte"):
            self.assertIn(expected, text)
        # The employer needs neither place nor reason of the operation
        self.assertNotIn("Zimmerbrand", text)
        self.assertNotIn("Lindenstraße", text)
        audit = ExportAudit.objects.get()
        self.assertEqual((audit.action, audit.object_id), ("confirmation_file", self.operation.pk))

    def test_surcharge_from_the_settings(self):
        global_preferences_registry.manager()["service__confirmation_extra_minutes"] = 90
        client = self.leadership()
        self.assertEqual(client.get(self.list_url).json()["extra_minutes"], 90)
        self.assertIn("90 Minuten", text_of(client.post(self.file_url, self.body(self.anna), format="json").content))
        without = client.post(self.file_url, self.body(self.anna, extra_minutes=0), format="json")
        self.assertNotIn("Minuten", text_of(without.content))

    def test_own_template(self):
        client = self.leadership()
        own = self.template("{{ name }}: {{ stichwort }}, {{ einsatzort }}, {{ dauer }}", department=self.mitte)
        foreign = self.template("{{ name }}", department=self.nord)
        self.template("{{ name }}", is_active=False)
        self.assertEqual(client.get(self.list_url).json()["templates"], [{"id": own.pk, "name": "Eigene"}])
        text = text_of(client.post(self.file_url, self.body(self.anna, template=own.pk), format="json").content)
        self.assertEqual(text, "Anna Test: B 3 Zimmerbrand, Lindenstraße 14, 3 Std. 0 Min.")
        refused = client.post(self.file_url, self.body(self.anna, template=foreign.pk), format="json")
        self.assertEqual(refused.status_code, 400)


class SendingTests(ConfirmationTestCase):
    def test_everybody_gets_only_the_own_sheet(self):
        self.ben.email = "ben@example.org"
        self.ben.save()
        client = self.leadership()
        answer = self.send(client, self.anna, self.ben)
        self.assertEqual(answer.status_code, 202, answer.content)
        self.assertEqual([message.to for message in mail.outbox], [["anna@example.org"], ["ben@example.org"]])
        filename, content, mimetype = mail.outbox[0].attachments[0]
        self.assertEqual((filename[-4:], mimetype), (".pdf", "application/pdf"))
        self.assertIn(b"Anna Test", content)
        self.assertNotIn(b"Ben Test", content)
        states = [person["last"]["status"] for person in client.get(self.list_url).json()["people"]]
        self.assertEqual(states, ["sent", "sent"])

    def test_address_of_the_confirmed_account(self):
        user = get_user_model().objects.create_user("ben", "ben.konto@example.org")
        link = AccountLink.objects.create(user=user, member=self.ben, status=AccountLink.Status.PENDING)
        self.assertEqual(self.send(self.leadership(), self.ben).status_code, 400)
        link.status = AccountLink.Status.CONFIRMED
        link.save()
        self.ben.refresh_from_db()
        self.assertEqual(confirmations.address_of(self.ben), "ben.konto@example.org")

    def test_without_address_nobody_gets_anything(self):
        response = self.send(self.leadership(), self.anna, self.ben)
        self.assertEqual(response.status_code, 400)
        self.assertIn("Ben Test", response.content.decode())
        self.assertEqual(mail.outbox, [])

    def test_without_converter(self):
        with patch.object(pdf, "is_available", return_value=False):
            client = self.leadership()
            self.assertFalse(client.get(self.list_url).json()["pdf_available"])
            self.assertEqual(self.send(client, self.anna).status_code, 400)

    def test_failures_are_visible_and_can_be_repeated(self):
        client = self.leadership()
        with patch.object(pdf, "to_pdf", side_effect=pdf.PdfUnavailable("Das PDF konnte nicht erstellt werden.")):
            self.send(client, self.anna)
        last = client.get(self.list_url).json()["people"][0]["last"]
        self.assertEqual((last["status"], last["error"]), ("failed", "Das PDF konnte nicht erstellt werden."))
        with patch("operations.confirmations.EmailMessage.send", side_effect=OSError("smtp secret")):
            self.send(client, self.anna)
        last = client.get(self.list_url).json()["people"][0]["last"]
        self.assertEqual(last["status"], "failed")
        self.assertNotIn("secret", last["error"])
        self.send(client, self.anna)
        self.assertEqual(client.get(self.list_url).json()["people"][0]["last"]["status"], "sent")

    def test_no_second_sending_while_one_is_running(self):
        client = self.leadership()
        with patch.object(confirmations, "_start"):
            self.send(client, self.anna)
            self.assertEqual(self.send(client, self.anna).status_code, 400)
        OperationConfirmation.objects.update(created_at=timezone.now() - timedelta(hours=1))
        self.assertEqual(client.get(self.list_url).json()["people"][0]["last"]["status"], "failed")
        self.assertEqual(self.send(client, self.anna).status_code, 202)

    def test_a_repeated_job_sends_once(self):
        self.send(self.leadership(), self.anna)
        confirmations.send_confirmations(list(OperationConfirmation.objects.values_list("pk", flat=True)))
        self.assertEqual(len(mail.outbox), 1)

    @override_settings(RQ_QUEUES={"default": {"URL": "redis://example.invalid:6379/0"}})
    def test_with_a_worker_the_request_only_queues(self):
        # The real module needs a configured queue already when it is imported
        tasks = ModuleType("operations.tasks")
        tasks.send_confirmations_job = Mock()
        delay = tasks.send_confirmations_job.delay
        stub = patch.dict(sys.modules, {"operations.tasks": tasks})
        stub.start()
        self.addCleanup(stub.stop)
        self.send(self.leadership(), self.anna)
        delay.assert_called_once_with([OperationConfirmation.objects.get().pk])
        self.assertEqual(mail.outbox, [])
        delay.side_effect = ConnectionError
        OperationConfirmation.objects.all().delete()
        self.send(self.client_for("zweite", "view_operation", "change_operation"), self.anna)
        self.assertEqual(OperationConfirmation.objects.get().status, Status.FAILED)

    def test_deleted_template_fails_instead_of_using_another(self):
        own = self.template("{{ name }}")
        with patch.object(confirmations, "_start"):
            self.send(self.leadership(), self.anna, template=own.pk)
        own.delete()
        confirmations.send_confirmations([OperationConfirmation.objects.get().pk])
        self.assertIn("gelöscht", OperationConfirmation.objects.get().error)

    def test_anonymizing_removes_the_entries(self):
        self.send(self.leadership(), self.anna)
        anonymize_member(self.anna)
        self.assertFalse(OperationConfirmation.objects.exists())


class TemplateTests(ConfirmationTestCase):
    def test_builtin_template_is_valid(self):
        self.assertIn("nicht_arbeitsfaehig_bis", check_operation_template(build_sample("confirmation")).fields)

    def test_no_private_data_lists_or_photos(self):
        for text in (
            "{{ geburtsdatum }}",
            "{{ foto }}",
            "{{ zusatz.x }}",
            "{% for e in eltern %}{{ e.name }}{% endfor %}",
        ):
            with self.subTest(text), self.assertRaises(TemplateProblem):
                check_operation_template(docx_bytes(text))

    def test_nothing_is_loaded_from_elsewhere(self):
        def linked(document):
            document.part.relate_to(
                "http://example.invalid/bild.png",
                "http://schemas.openxmlformats.org/officeDocument/2006/relationships/image",
                is_external=True,
            )

        with self.assertRaises(TemplateProblem):
            check_operation_template(docx_bytes("{{ name }}", build=linked))

    def test_upload_and_member_documents(self):
        rights = [f"documents.{name}_documenttemplate" for name in ("view", "add", "change")]
        client = self.client_for("vorlagen", *rights, "members.view_member", "members.export_member")
        url = "/api/v1/document-templates/"

        def upload(text, kind):
            data = {"name": "Neu", "kind": kind, "department": self.mitte.pk}
            return client.post(
                url, {**data, "file": SimpleUploadedFile("v.docx", docx_bytes(text))}, format="multipart"
            )

        self.assertEqual(upload("{{ teilnahme_von }}", "member").status_code, 400)
        self.assertEqual(upload("{{ geburtsdatum }}", "operation").status_code, 400)
        created = upload("{{ teilnahme_von }}", "operation")
        self.assertEqual(created.status_code, 201, created.content)
        own = f"{url}{created.json()['id']}/"
        self.assertEqual(client.patch(own, {"kind": "member"}, format="json").status_code, 400)
        refused = client.post(f"{own}generate/", {"member_ids": [self.anna.pk]}, format="json")
        self.assertEqual(refused.status_code, 400)
