"""Umlauts and German street names through forms, applications, takeover and search (issue #49).

The failure in #49 only appears on a SQL_ASCII database: Django writes JSON with
escaped non-ASCII characters ("Stra\\u00dfe"), which jsonb there refuses. The test
database must therefore be UTF8 (asserted below), and the system check reports a
wrong character set in production. The switch itself is tested against a real
SQL_ASCII cluster in ops/tests/integration. Fictional data; the streets exist.
"""

import copy
import unittest
from datetime import date
from unittest.mock import MagicMock, patch

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import SimpleTestCase, TestCase
from django.utils import timezone
from rest_framework.test import APITestCase

from admissions.services import decisions, takeover, vouchers
from admissions.services import forms as form_service
from admissions.services.submission import submit
from admissions.services.verification import verify_application
from admissions.tests.test_applications import AdmissionTestBase, child_answers
from admissions.tests.test_forms import element, publish_privacy_text, single_section
from departments.models import Department
from members.models import Member, Parent
from membership.tests.test_lifecycle import role
from users.checks import database_encoding_check

User = get_user_model()

# (street, zip code, city): ß, all umlauts, capital ẞ, dashes, leading zero, multi-word cities.
GERMAN_ADDRESSES = [
    ("Hauptstraße 12a", "63762", "Großostheim"),
    ("Äußere Sulzbacher Straße 118", "90491", "Nürnberg"),
    ("Straße des 17. Juni 135", "10623", "Berlin"),
    ("Am Römerhügel 3", "37520", "Osterode am Harz"),
    ("Königsallee 5–7", "40212", "Düsseldorf"),
    ("Ölmühlenweg 4", "84524", "Neuötting"),
    ("GROẞER MARKT 1", "02999", "Groß Särchen"),
]
# (first name, last name)
GERMAN_NAMES = [
    ("Jörg", "Müller-Lüdenscheidt"),
    ("Ömer", "Öztürk"),
    ("Zoë", "Weiß"),
    ("Björn", "Kühn"),
    ("Änne", "Groß"),
    ("Jürgen", "Fuß"),
    ("Søren", "Bräuer"),
]


def text_field(element_id, key, label, target=None):
    element = {"id": element_id, "type": "text", "key": key, "label": label, "required": False}
    if target:
        element["target"] = target
    return element


def select_field(element_id, key, label, *options):
    return {
        "id": element_id,
        "type": "select",
        "key": key,
        "label": label,
        "required": False,
        "options": [{"value": f"o{index}", "label": option} for index, option in enumerate(options)],
    }


def umlaut_schema():
    """The form from #49: catalog address fields plus more than five choice fields, all with umlauts."""
    return single_section(
        text_field("e_street", "strasse_hausnr", "Straße, Hausnr.", "member.street"),
        text_field("e_zip", "plz", "PLZ", "member.zip_code"),
        text_field("e_city", "ort", "Ort", "member.city"),
        select_field("s1", "groesse", "T-Shirt-Größe", "XS–S", "M", "L", "XL–XXL"),
        select_field("s2", "schule", "Schulform", "Grundschule", "Realschule", "Gymnasium", "Förderschule"),
        select_field("s3", "ernaehrung", "Ernährung", "ohne Einschränkung", "vegetarisch", "glutenfrei"),
        select_field("s4", "gewaesser", "Schwimmabzeichen", "Seepferdchen", "Bronze", "Silber", "Gold"),
        select_field("s5", "anreise", "Anreise zum Übungsdienst", "zu Fuß", "Fahrrad", "Eltern fahren"),
        select_field("s6", "groesse_hose", "Hosengröße", "128–140", "146–152", "158–164"),
        select_field("s7", "mitglied", "Mitglied in anderen Vereinen?", "nein", "ja, Sportverein", "ja, Musikverein"),
        {"id": "e_hint", "type": "richtext", "html": "<p>„Bitte vollständig ausfüllen“ – Danke für’s Mitmachen!</p>"},
    )


class UmlautFormTests(APITestCase):
    URL = "/api/v1/admissions/forms/"

    def setUp(self):
        self.department = Department.objects.create(name="Groß-Umstadt", code="umlaut-mitte")
        publish_privacy_text()
        self.form = form_service.create_form(department=self.department, title="Aufnahmeantrag", from_template=False)
        user = User.objects.create_user("jugendwart", password="x")
        role(user, self.department, "view_admissionform", "change_admissionform", "publish_admissionform")
        self.client.force_authenticate(user)

    def test_draft_with_umlauts_in_labels_and_options_is_saved_unchanged(self):
        schema = umlaut_schema()
        response = self.client.patch(
            f"{self.URL}{self.form.pk}/",
            {"title": "Aufnahmeantrag Jugendfeuerwehr Groß-Umstadt", "draft_schema": schema},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["draft_schema"], schema)
        self.form.refresh_from_db()
        self.assertEqual(self.form.title, "Aufnahmeantrag Jugendfeuerwehr Groß-Umstadt")
        elements = self.form.draft_schema["pages"][0]["sections"][0]["elements"]
        self.assertEqual(elements[0]["label"], "Straße, Hausnr.")
        self.assertEqual(elements[3]["options"][3]["label"], "XL–XXL")
        self.assertIn("„Bitte vollständig ausfüllen“", elements[-1]["html"])

    def test_draft_with_umlauts_can_be_published(self):
        # Publishing needs a complete form, so this starts from the template, which already asks for "Straße, Hausnr.".
        form = form_service.create_form(department=self.department, title="Aufnahmeantrag")
        schema = copy.deepcopy(form.draft_schema)
        element(schema, "e_street")["help"] = "Bitte mit Hausnummer, z. B. „Hauptstraße 12a“."
        element(schema, "e_city")["label"] = "Ort (Gemeinde oder Ortsteil, z. B. Großostheim-Pflaumheim)"
        schema["pages"][0]["sections"][0]["elements"].append(
            {"id": "e_note", "type": "richtext", "html": "<p>Grüße aus Groß-Umstadt – „Gemeinsam stärker“</p>"}
        )
        response = self.client.patch(f"{self.URL}{form.pk}/", {"draft_schema": schema}, format="json")
        self.assertEqual(response.status_code, 200, response.content)

        response = self.client.post(
            f"{self.URL}{form.pk}/publish/", {"change_note": "Straße und Größen ergänzt"}, format="json"
        )
        self.assertEqual(response.status_code, 201, response.content)
        version = form.versions.get()
        self.assertEqual(version.change_note, "Straße und Größen ergänzt")
        self.assertEqual(element(version.schema, "e_street")["label"], "Straße, Hausnr.")
        self.assertEqual(element(version.schema, "e_street")["help"], "Bitte mit Hausnummer, z. B. „Hauptstraße 12a“.")
        self.assertEqual(
            element(version.schema, "e_city")["label"], "Ort (Gemeinde oder Ortsteil, z. B. Großostheim-Pflaumheim)"
        )
        self.assertIn("„Gemeinsam stärker“", element(version.schema, "e_note")["html"])


class UmlautApplicationTests(AdmissionTestBase):
    def apply(self, index):
        street, zip_code, city = GERMAN_ADDRESSES[index]
        first, last = GERMAN_NAMES[index]
        _, code = vouchers.create_voucher(self.form, label=f"{first} {last}")
        answers = child_answers(
            vorname=first,
            nachname=last,
            strasse=street,
            plz=zip_code,
            ort=city,
            sorgeberechtigte=[
                {
                    "name": "Käthe",
                    "lastname": last,
                    "street": street,
                    "zip_code": zip_code,
                    "city": city,
                    "mobile": "0170 000000",
                    "email": f"eltern{index}@example.invalid",
                }
            ],
        )
        application, _ = submit(code, answers)
        return application

    def test_answers_with_german_addresses_are_stored_and_sealed(self):
        for index, (street, zip_code, city) in enumerate(GERMAN_ADDRESSES):
            with self.subTest(street=street):
                application = self.apply(index)
                application.refresh_from_db()
                self.assertEqual(application.answers["strasse"], street)
                self.assertEqual(application.answers["plz"], zip_code)
                self.assertEqual(application.answers["ort"], city)
                self.assertEqual(application.answers["sorgeberechtigte"][0]["street"], street)
                self.assertEqual(application.applicant_name, " ".join(GERMAN_NAMES[index]))
                # The seal hashes the answers: umlauts must not change it on the way through the database.
                self.assertTrue(verify_application(application)["valid"])

    def test_takeover_copies_german_addresses_to_member_and_guardian(self):
        for index, (street, zip_code, city) in enumerate(GERMAN_ADDRESSES):
            with self.subTest(street=street):
                application = self.apply(index)
                decisions.record_decision(application, outcome="approved", decided_on=timezone.localdate())
                application.refresh_from_db()
                member = takeover.take_over(application, joined=date(2026, 12, 1))
                member.refresh_from_db()
                self.assertEqual((member.name, member.lastname), GERMAN_NAMES[index])
                self.assertEqual((member.street, member.zip_code, member.city), (street, zip_code, city))
                parent = Parent.objects.get(children=member)
                self.assertEqual((parent.name, parent.street, parent.city), ("Käthe", street, city))


class UmlautMemberTests(APITestCase):
    def setUp(self):
        self.client.force_authenticate(User.objects.create_superuser(username="org", password="Org!12345"))
        for (first, last), (street, zip_code, city) in zip(GERMAN_NAMES, GERMAN_ADDRESSES, strict=True):
            Member.objects.create(
                name=first, lastname=last, street=street, zip_code=zip_code, city=city, joined=date(2020, 1, 1)
            )

    def test_member_address_with_umlauts_is_saved_through_the_api(self):
        member = Member.objects.get(lastname="Weiß")
        response = self.client.patch(
            f"/api/v1/members/{member.pk}/",
            {"street": "Äußere Sulzbacher Straße 118", "city": "Nürnberg"},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.content)
        member.refresh_from_db()
        self.assertEqual((member.street, member.city), ("Äußere Sulzbacher Straße 118", "Nürnberg"))

    def test_search_finds_names_with_umlauts_in_any_case(self):
        if connection.vendor == "sqlite":
            self.skipTest("SQLite vergleicht nur ASCII ohne Groß-/Kleinschreibung; Produktion läuft auf PostgreSQL")
        for term, expected in (("öztürk", "Öztürk"), ("MÜLLER", "Müller-Lüdenscheidt"), ("weiß", "Weiß")):
            with self.subTest(term=term):
                response = self.client.get("/api/v1/members/", {"search": term})
                self.assertEqual(response.status_code, 200)
                self.assertEqual([row["lastname"] for row in response.data["results"]], [expected])


class DatabaseEncodingTests(TestCase):
    @unittest.skipUnless(connection.vendor == "postgresql", "nur PostgreSQL hat einen Server-Zeichensatz")
    def test_test_database_is_utf8(self):
        # Without UTF8 every umlaut test above would pass or fail for the wrong reason.
        with connection.cursor() as cursor:
            cursor.execute("SHOW server_encoding")
            self.assertEqual(cursor.fetchone()[0], "UTF8")
        self.assertEqual(database_encoding_check(None), [])


class DatabaseEncodingCheckTests(SimpleTestCase):
    def fake_connection(self, encoding, vendor="postgresql"):
        fake = MagicMock(vendor=vendor)
        fake.cursor.return_value.__enter__.return_value.fetchone.return_value = (encoding,)
        return patch("users.checks.connection", fake)

    def test_sql_ascii_is_reported(self):
        with self.fake_connection("SQL_ASCII"):
            errors = database_encoding_check(None)
        self.assertEqual([error.id for error in errors], ["users.E002"])
        self.assertIn("SQL_ASCII", errors[0].msg)
        self.assertIn("jfctl doctor", errors[0].hint)

    def test_utf8_passes(self):
        with self.fake_connection("UTF8"):
            self.assertEqual(database_encoding_check(None), [])

    def test_other_databases_are_not_queried(self):
        with self.fake_connection("SQL_ASCII", vendor="sqlite") as fake:
            self.assertEqual(database_encoding_check(None), [])
        fake.cursor.assert_not_called()
