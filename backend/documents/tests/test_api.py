import io
import tempfile
from datetime import date

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from PIL import Image
from rest_framework.test import APIClient, APITestCase

from departments.models import Department, UserDepartmentRole
from documents.models import DocumentTemplate
from inventory.models import Item, StorageLocation, Transaction
from members.models import ExportAudit, Member, MemberFieldDefinition, Parent
from qualifications.models import Qualification, QualificationType
from users import mfa

from .helpers import docx_bytes, pptx_bytes, read, slide_texts, texts
from .test_photos import slide_photos, slide_template

URL = "/api/v1/document-templates/"
EXPORTER = ("documents.view_documenttemplate", "members.view_member", "members.export_member")
EDITOR = ("documents.view_documenttemplate", "documents.add_documenttemplate", "documents.change_documenttemplate")


def upload(content, name="vorlage.docx"):
    return SimpleUploadedFile(name, content)


class DocumentTemplateTestCase(APITestCase):
    def setUp(self):
        media = tempfile.TemporaryDirectory()
        self.addCleanup(media.cleanup)
        settings = override_settings(MEDIA_ROOT=media.name)
        settings.enable()
        self.addCleanup(settings.disable)
        self.north = Department.objects.create(name="Nord", code="doc-north")
        self.south = Department.objects.create(name="Süd", code="doc-south")
        self.lena = self.member("Lena", self.north, street="Lindenweg 1", birthday=date(2012, 3, 4))
        self.finn = self.member("Finn", self.north)
        self.mila = self.member("Mila", self.south)

    def member(self, name, department, **fields):
        member = Member.objects.create(name=name, lastname="Muster", **fields)
        member.departments.add(department)
        return member

    def user(self, *permissions, department=None):
        """Rights through a role in ``department`` (default: north)."""
        number = get_user_model().objects.count()
        user = get_user_model().objects.create_user(username=f"doc-{number}", password="test-only-password")
        group = Group.objects.create(name=f"doc-{number}")
        for permission in permissions:
            app_label, codename = permission.split(".")
            group.permissions.add(Permission.objects.get(content_type__app_label=app_label, codename=codename))
        UserDepartmentRole.objects.create(user=user, department=department or self.north).groups.add(group)
        return user

    def create(self, content=None, name="vorlage.docx", **data):
        content = docx_bytes("{{ vorname }}") if content is None else content
        return self.client.post(URL, {"name": "Urkunde", "file": upload(content, name), **data}, format="multipart")

    def login(self, *permissions, department=None):
        user = self.user(*permissions, department=department)
        self.client.force_authenticate(user)
        return user

    def template(self, *paragraphs, department="north", **kwargs):
        return DocumentTemplate.objects.create(
            name="Urkunde",
            department=getattr(self, department) if department else None,
            file=upload(docx_bytes(*paragraphs, **kwargs)),
            original_filename="vorlage.docx",
        )

    def generate(self, template, *members, **entries):
        data = {"member_ids": [member.pk for member in members], **entries}
        return self.client.post(f"{URL}{template.pk}/generate/", data, format="json")


class TemplateManagementTests(DocumentTemplateTestCase):
    def test_anonymous_and_missing_right(self):
        template = self.template("{{ vorname }}")
        paths = [URL, f"{URL}{template.pk}/", f"{URL}{template.pk}/download/", f"{URL}placeholders/", f"{URL}sample/"]
        for path in paths:
            self.assertIn(self.client.get(path).status_code, (401, 403))
        self.assertIn(self.create().status_code, (401, 403))
        self.login("members.view_member")
        for path in paths:
            self.assertEqual(self.client.get(path).status_code, 403, path)
        self.assertEqual(self.create(department=self.north.pk).status_code, 403)

    def test_editor_uploads_downloads_and_replaces(self):
        self.login(*EDITOR)
        response = self.create(department=self.north.pk)
        self.assertEqual(response.status_code, 201, response.data)
        self.assertNotIn("file", response.data)
        self.assertTrue(response.data["can_change"])
        self.assertFalse(response.data["can_delete"])
        path = f"{URL}{response.data['id']}/"
        self.assertEqual(texts(read(self.client.get(f"{path}download/").content)), ["{{ vorname }}"])
        replaced = self.client.patch(
            path, {"file": upload(docx_bytes("{{ nachname }}"), "neu.docx")}, format="multipart"
        )
        self.assertEqual(replaced.status_code, 200, replaced.data)
        self.assertEqual(replaced.data["original_filename"], "neu.docx")
        self.assertEqual(self.client.delete(path).status_code, 403)

    def test_templates_of_other_departments_stay_invisible_and_untouched(self):
        foreign = self.template("{{ vorname }}", department="south")
        self.login(*EDITOR, "documents.delete_documenttemplate", *EXPORTER[1:])
        self.assertEqual(self.client.get(URL).data["results"], [])
        self.assertEqual(self.client.get(f"{URL}{foreign.pk}/download/").status_code, 404)
        self.assertEqual(self.client.patch(f"{URL}{foreign.pk}/", {"name": "x"}).status_code, 404)
        self.assertEqual(self.client.delete(f"{URL}{foreign.pk}/").status_code, 404)
        self.assertEqual(self.generate(foreign, self.lena).status_code, 404)
        self.assertEqual(self.create(department=self.south.pk).status_code, 400)

    def test_organisation_templates_are_readable_but_not_writable_for_departments(self):
        central = self.template("{{ vorname }}", department=None)
        self.login(*EDITOR)
        rows = self.client.get(URL).data["results"]
        self.assertEqual([(row["id"], row["can_change"]) for row in rows], [(central.pk, False)])
        self.assertEqual(self.client.patch(f"{URL}{central.pk}/", {"name": "x"}).status_code, 403)
        self.assertEqual(self.create(department="").status_code, 400)

    def test_refuses_unusable_files_with_a_reason(self):
        self.login(*EDITOR)
        wrong = self.create(docx_bytes("{{ Vorname }}"), department=self.north.pk)
        self.assertEqual(wrong.status_code, 400)
        self.assertIn("vorname", str(wrong.data["file"][0]))
        self.assertEqual(self.create(b"%PDF-1.4", "x.pdf", department=self.north.pk).status_code, 400)
        self.assertEqual(self.create(b"kein zip", department=self.north.pk).status_code, 400)

    def test_own_fields_are_read_from_the_file(self):
        self.login(*EDITOR)
        created = self.create(docx_bytes("{{ jahr }}"), department=self.north.pk, custom_fields="[]")
        self.assertEqual(created.data["custom_fields"], [{"key": "jahr", "similar": ""}])
        path = f"{URL}{created.data['id']}/"
        self.assertEqual(self.client.get(URL).data["results"][0]["custom_fields"], created.data["custom_fields"])
        self.assertEqual(len(self.client.patch(path, {"name": "x", "custom_fields": []}).data["custom_fields"]), 1)
        replaced = self.client.patch(path, {"file": upload(docx_bytes("{{ vorname }}"))}, format="multipart")
        self.assertEqual(replaced.data["custom_fields"], [])

    def test_additional_fields_of_other_departments_are_unknown(self):
        MemberFieldDefinition.objects.create(key="schule", label="Schule", department=self.south)
        self.login(*EDITOR)
        content = docx_bytes("{{ zusatz.schule }}")
        self.assertEqual(self.create(content, department=self.north.pk).status_code, 400)
        self.assertEqual(self.client.get(f"{URL}placeholders/").data["extra_fields"], [])
        MemberFieldDefinition.objects.update(department=self.north)
        self.assertEqual(self.create(content, department=self.north.pk).status_code, 201)
        self.assertEqual(len(self.client.get(f"{URL}placeholders/").data["extra_fields"]), 1)

    def test_samples_download(self):
        self.login(*EDITOR)
        MemberFieldDefinition.objects.create(key="schule", label="Schule", department=self.south)
        for kind, extension in (("letter", "docx"), ("certificate", "docx"), ("slides", "pptx"), ("demo", "docx")):
            response = self.client.get(f"{URL}sample/?kind={kind}")
            self.assertEqual(response.status_code, 200)
            self.assertIn(f".{extension}", response["Content-Disposition"])
            # What is offered here can be uploaded as it is.
            created = self.create(response.content, f"x.{extension}", department=self.north.pk)
            self.assertEqual(created.status_code, 201, created.data)
        self.assertEqual(self.client.get(f"{URL}sample/?kind=x").status_code, 404)


class GenerateDocumentTests(DocumentTemplateTestCase):
    def test_anonymous_and_missing_rights(self):
        template = self.template("{{ vorname }}")
        self.assertIn(self.generate(template, self.lena).status_code, (401, 403))
        for missing in EXPORTER:
            self.login(*[right for right in EXPORTER if right != missing])
            self.assertEqual(self.generate(template, self.lena).status_code, 403, missing)

    def test_writes_one_copy_per_member_in_the_given_order_and_audits(self):
        user = self.login(*EXPORTER, "members.view_member_birthday")
        template = self.template("{{ name }}, {{ geburtsdatum }}")
        response = self.generate(template, self.finn, self.lena)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(texts(read(response.content)), ["Finn Muster, ", "Lena Muster, 04.03.2012"])
        self.assertIn("Urkunde_", response["Content-Disposition"])
        self.assertEqual(response["Cache-Control"], "private, no-store")
        audit = ExportAudit.objects.get(actor_id=user.pk)
        self.assertEqual((audit.action, audit.object_id, audit.status_code), ("generate", template.pk, 200))
        self.assertEqual(audit.department_ids, [self.north.pk])

    def test_birthday_needs_its_right_but_the_age_does_not(self):
        self.login(*EXPORTER)
        response = self.generate(self.template("{{ geburtsdatum }}"), self.lena)
        self.assertEqual(response.status_code, 403)
        self.assertIn("Geburtsdatum", response.content.decode())
        self.assertEqual(self.generate(self.template("{{ alter }}"), self.lena).status_code, 200)

    def test_powerpoint_template_gives_powerpoint(self):
        self.login(*EDITOR, *EXPORTER[1:])
        content = pptx_bytes("Urkunde für {{ vorname }}")
        created = self.create(content, "urkunde.pptx", department=self.north.pk, is_active="true")
        self.assertEqual(created.status_code, 201, created.data)
        template = DocumentTemplate.objects.get(pk=created.data["id"])
        response = self.generate(template, self.lena)
        self.assertEqual(response.status_code, 200, response.content)
        self.assertIn("presentationml", response["Content-Type"])
        self.assertIn(".pptx", response["Content-Disposition"])
        self.assertEqual(slide_texts(response.content), [f"Urkunde für {self.lena.name}"])
        # The content decides, not the name.
        self.assertEqual(self.create(content, "x.docx", department=self.north.pk).status_code, 400)
        self.assertEqual(self.create(docx_bytes("x"), "x.pptx", department=self.north.pk).status_code, 400)

    def test_photo_of_the_member(self):
        output = io.BytesIO()
        Image.new("RGB", (40, 40), "red").save(output, "PNG")
        Member.objects.filter(pk=self.lena.pk).update(
            avatar=default_storage.save("a.png", ContentFile(output.getvalue()))
        )
        self.login(*EXPORTER)
        template = self.template("{% if foto %}mit Foto{% else %}ohne Foto{% endif %}")
        response = self.generate(template, self.lena, self.finn)
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(texts(read(response.content)), ["mit Foto", "ohne Foto"])
        template.file = upload(slide_template(), "vorlage.pptx")
        template.save()
        response = self.generate(template, self.lena, self.finn)
        self.assertEqual(slide_photos(response.content), [(0.75, "red"), "empty"])

    def test_one_foreign_member_refuses_the_whole_document(self):
        user = self.login(*EXPORTER)
        template = self.template("{{ vorname }}")
        self.assertEqual(self.generate(template, self.lena, self.mila).status_code, 403)
        response = self.client.post(
            f"{URL}{template.pk}/generate/?department={self.north.pk}", {"member_ids": [self.mila.pk]}, format="json"
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.client.post(f"{URL}{template.pk}/generate/", {"member_ids": [999999]}).status_code, 403)
        self.assertEqual(ExportAudit.objects.filter(actor_id=user.pk, status_code=403).count(), 3)

    def test_view_right_in_another_department_does_not_help(self):
        user = self.login(*EXPORTER)
        group = Group.objects.create(name="only-view-south")
        group.permissions.add(Permission.objects.get(content_type__app_label="members", codename="view_member"))
        UserDepartmentRole.objects.create(user=user, department=self.south).groups.add(group)
        self.assertEqual(self.generate(self.template("{{ vorname }}"), self.mila).status_code, 403)

    def test_organisation_template_works_for_own_members(self):
        self.login(*EXPORTER)
        self.assertEqual(self.generate(self.template("{{ vorname }}", department=None), self.lena).status_code, 200)

    def test_fields_without_right_are_named_instead_of_left_blank(self):
        self.login(*EXPORTER)
        template = self.template("{{ vorname }} {{ strasse }}{% if eltern %}x{% endif %}")
        response = self.generate(template, self.lena)
        self.assertEqual(response.status_code, 403)
        self.assertIn(b"Stra\xc3\x9fe, Eltern", response.content)
        self.login(*EXPORTER, "members.view_member_contact", "members.view_parent")
        self.assertEqual(texts(read(self.generate(template, self.lena).content)), ["Lena Lindenweg 1"])

    def test_material_follows_the_department_of_the_article(self):
        location = StorageLocation.objects.create(name="Lena", is_member=True, member=self.lena)
        for name, department in (("Helm", self.north), ("Pokal", self.south)):
            item = Item.objects.create(name=name, department=department)
            Transaction.objects.create(transaction_type="IN", item=item, target=location, quantity=1)
        template = self.template("{% for m in material %}{{ m.menge }} {{ m.artikel }};{% endfor %}")
        self.login(*EXPORTER)
        self.assertEqual(self.generate(template, self.lena).status_code, 403)
        self.login(*EXPORTER, "inventory.view_stock")
        self.assertEqual(texts(read(self.generate(template, self.lena).content)), ["1 Helm;"])

    def test_lists_and_additional_fields(self):
        Parent.objects.create(name="Eva", lastname="Muster").children.add(self.lena)
        kind = QualificationType.objects.create(name="Jugendflamme")
        Qualification.objects.create(member=self.lena, type=kind, date_acquired=date(2026, 5, 1))
        MemberFieldDefinition.objects.create(key="seit", label="Seit", field_type="date", department=self.north)
        Member.objects.filter(pk=self.lena.pk).update(extra_fields={"seit": "2024-02-01"})
        self.login(*EXPORTER, "members.view_parent", "qualifications.view_qualification")
        template = self.template(
            "{% for e in eltern %}{{ e.name }}{% endfor %} {{ zusatz.seit }}"
            "{% for q in qualifikationen %} {{ q.name }} {{ q.erworben }}{% endfor %}"
        )
        document = read(self.generate(template, self.lena).content)
        self.assertEqual(texts(document), ["Eva Muster 01.02.2024 Jugendflamme 01.05.2026"])

    def test_own_fields_for_everyone_and_per_member(self):
        self.login(*EXPORTER)
        template = self.template("{{ vorname }} {{ jahr }}{% if platz %}: {{ platz }}. Platz{% endif %}")
        response = self.generate(
            template,
            self.lena,
            self.finn,
            shared_values={"jahr": "2026", "platz": "", "vorname": "Falsch", "unbekannt": "x"},
            member_values={self.lena.pk: {"platz": " 1 & <b>{{ jahr }}\x07"}, self.mila.pk: {"platz": "9"}},
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(texts(read(response.content)), ["Lena 2026: 1 & <b>{{ jahr }}. Platz", "Finn 2026"])

    def test_own_fields_in_powerpoint(self):
        self.login(*EXPORTER)
        template = self.template("x")
        template.file = upload(pptx_bytes("{{ vorname }} {{ jahr }}"), "vorlage.pptx")
        template.save()
        response = self.generate(template, self.lena, shared_values={"jahr": "2026"})
        self.assertEqual(slide_texts(response.content), ["Lena 2026"])

    def test_own_field_that_was_not_asked_for_is_named(self):
        self.login(*EXPORTER)
        template = self.template("{{ jahr }} {{ platz }}")
        response = self.generate(
            template,
            self.lena,
            self.finn,
            shared_values={"jahr": ""},
            member_values={self.lena.pk: {"platz": "1"}},
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("fehlt eine Angabe: platz.", response.content.decode())

    def test_refuses_unusable_entries(self):
        self.login(*EXPORTER)
        template = self.template("{{ jahr }}")
        for entries in (
            {"shared_values": {"jahr": "x" * 1001}},
            {"shared_values": {"jahr": ["x"]}},
            {"shared_values": "x"},
            {"member_values": {"x": {"jahr": "1"}}},
            {"member_values": {self.lena.pk: "x"}},
            {"member_values": {self.lena.pk: {"jahr": None}}},
        ):
            with self.subTest(entries):
                self.assertEqual(self.generate(template, self.lena, **entries).status_code, 400)

    def test_removed_additional_field_is_reported(self):
        self.login(*EXPORTER)
        response = self.generate(self.template("{{ zusatz.weg }}"), self.lena)
        self.assertEqual(response.status_code, 400)
        self.assertIn("zusatz.weg", response.content.decode())

    def test_limits_and_inactive_templates(self):
        self.login(*EXPORTER)
        template = self.template("{{ vorname }}")
        self.assertEqual(self.generate(template).status_code, 400)
        path = f"{URL}{template.pk}/generate/"
        self.assertEqual(self.client.post(path, {"member_ids": list(range(1, 202))}, format="json").status_code, 400)
        DocumentTemplate.objects.update(is_active=False)
        self.assertEqual(self.generate(template, self.lena).status_code, 400)

    @override_settings(MFA_REQUIRED_FOR_MEMBER_DATA=False)
    def test_needs_a_fresh_confirmation(self):
        client = APIClient()
        client.force_login(self.user(*EXPORTER), backend="django.contrib.auth.backends.ModelBackend")
        session = client.session
        session[mfa.REAUTH_KEY] = 0
        session.save()
        response = client.post(
            f"{URL}{self.template('{{ vorname }}').pk}/generate/", {"member_ids": [self.lena.pk]}, format="json"
        )
        self.assertEqual(response.status_code, 403)
        self.assertIn(b"reauthentication_required", response.content)

    def test_control_characters_do_not_break_the_file(self):
        Member.objects.filter(pk=self.lena.pk).update(name="Le\x0bna\x07 & <b>")
        self.login(*EXPORTER)
        response = self.generate(self.template("{{ vorname }}"), self.lena)
        self.assertEqual(texts(read(io.BytesIO(response.content).read())), ["Lena & <b>"])
