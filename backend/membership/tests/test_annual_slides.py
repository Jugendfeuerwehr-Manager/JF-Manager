"""PowerPoint slides of the annual report: rights, content and what must stay out. Fictional data."""

from datetime import date, datetime, timedelta
from io import BytesIO
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase
from django.utils import timezone
from lxml import etree
from PIL import Image
from pptx import Presentation
from rest_framework.test import APITestCase

from departments.models import Department
from jf_manager_backend.branding import contrast
from members.models import ExportAudit, Member, Status
from membership.models import AnnualReport, MembershipEvent
from membership.services import annual_report, lifecycle
from membership.services.annual_slides_design import palette
from membership.services.annual_slides_graphics import FOLDER, illustration
from membership.tests.test_lifecycle import role
from qualifications.models import Qualification, QualificationType
from servicebook.models import Attendance, Service

User = get_user_model()
Kind = MembershipEvent.Kind
YEAR = 2025


def slides_of(response):
    return list(Presentation(BytesIO(response.content)).slides)


def titles(slides):
    return [slide.shapes.title.text_frame.text for slide in slides]


def everything(slides):
    """All text of the file: shapes, notes, chart categories and descriptions."""
    parts = []
    for slide in slides:
        parts.append(slide.notes_slide.notes_text_frame.text)
        for shape in slide.shapes:
            if shape.has_text_frame:
                parts.append(shape.text_frame.text)
            if shape.has_chart:
                parts.append(shape._element.nvGraphicFramePr.cNvPr.get("descr"))
                parts += [str(category) for category in shape.chart.plots[0].categories]
    return "\n".join(parts)


class PaletteTests(SimpleTestCase):
    def test_white_text_is_readable_on_any_brand_colour(self):
        for brand in ("#b91c1c", "#facc15", "#ffffff", "#000000", "#1d4ed8"):
            colors = palette(brand)
            for slot in ("accent1", "dk2"):
                self.assertGreaterEqual(contrast(colors[slot], "#ffffff"), 4.5, (brand, slot))


class AnnualSlidesTests(APITestCase):
    URL = "/api/v1/membership/annual-reports/slides/"

    def setUp(self):
        self.mitte = Department.objects.create(name="JF Mitte & Süd", code="as-mitte")
        self.nord = Department.objects.create(name="JF Nord", code="as-nord")
        self.active = Status.objects.create(name="Aktiv")
        genders = ("female", "female", "male", "male", "male", "diverse")
        self.members = [self.member(f"Kind{index}", gender) for index, gender in enumerate(genders)]
        self.reader = self.user("leser", self.mitte, "view_annualreport")

    def user(self, name, department, *codenames):
        user = User.objects.create_user(name, password="x")
        role(user, department, *codenames)
        return user

    def member(self, name, gender, department=None, joined=date(2020, 1, 1)):
        member = Member.objects.create(
            name=name, lastname="Geheim", gender=gender, birthday=date(2012, 3, 1), joined=joined, status=self.active
        )
        member.departments.add(department or self.mitte)
        lifecycle.admit(member, on=joined)
        return member

    def service(self, topic, department=None, present=4, **extra):
        start = timezone.make_aware(datetime(YEAR, 5, 5, 18))
        service = Service.objects.create(
            topic=topic, start=start, end=start + timedelta(hours=2), department=department or self.mitte, **extra
        )
        for index, member in enumerate(self.members):
            Attendance.objects.create(person=member, service=service, state="A" if index < present else "F")
        return service

    def create(self, user=None, department=None, **extra):
        if user:
            self.client.force_authenticate(user)
        body = {"department": (department or self.mitte).pk, "year": YEAR, **extra}
        return self.client.post(self.URL, body, format="multipart")

    def test_anonymous_is_rejected(self):
        self.assertIn(self.create().status_code, (401, 403))

    def test_missing_right_and_foreign_department_are_refused(self):
        self.assertEqual(self.create(self.user("ohne", self.mitte, "view_member")).status_code, 403)
        self.assertEqual(self.create(self.user("fremd", self.nord, "view_annualreport")).status_code, 403)

    def test_reader_gets_an_audited_file(self):
        response = self.create(self.reader)
        self.assertEqual(response.status_code, 200)
        self.assertIn("jahresbericht-2025-as-mitte.pptx", response["Content-Disposition"])
        self.assertEqual(response["Cache-Control"], "private, no-store")
        audit = ExportAudit.objects.get()
        self.assertEqual((audit.action, audit.department_ids), ("slides", [self.mitte.pk]))
        self.assertEqual(titles(slides_of(response))[0], "Jahresbericht 2025")

    def test_attendance_and_qualifications_need_their_own_rights(self):
        self.service("Löschangriff")
        Qualification.objects.create(
            type=QualificationType.objects.create(name="Leistungsspange"),
            member=self.members[0],
            date_acquired=date(YEAR, 6, 1),
        )
        text = everything(slides_of(self.create(self.reader)))
        self.assertNotIn("Löschangriff", text)
        self.assertNotIn("Teilnahme", text)
        self.assertNotIn("Leistungsspange", text)
        full = self.user("leitung", self.mitte, "view_annualreport", "view_attendance", "view_qualification")
        slides = slides_of(self.create(full))
        self.assertIn("Im Schnitt waren 67 % bei den Diensten dabei", titles(slides))
        self.assertIn("1 Abzeichen oder Qualifikation erworben", titles(slides))
        self.assertIn("Löschangriff", everything(slides))

    def test_attendance_right_elsewhere_does_not_count(self):
        self.service("Löschangriff")
        role(self.reader, self.nord, "view_attendance")
        self.assertNotIn("Löschangriff", everything(slides_of(self.create(self.reader))))

    def test_foreign_and_hidden_services_stay_out(self):
        self.service("Eigener Dienst")
        self.service("Fremder Dienst", department=self.nord)
        self.service("Verdeckter Dienst", restricted=True)
        admin = User.objects.create_superuser("chef", password="x")
        text = everything(slides_of(self.create(admin)))
        self.assertIn("Eigener Dienst", text)
        self.assertNotIn("Fremder Dienst", text)
        self.assertNotIn("Verdeckter Dienst", text)

    def test_no_names_reasons_or_single_gender_counts(self):
        lifecycle.record_exit(self.members[2], left_at=date(YEAR, 6, 30), kind=Kind.EXIT_OTHER, exit_reason="expelled")
        self.service("Löschangriff")
        text = everything(slides_of(self.create(User.objects.create_superuser("chef", password="x"))))
        for secret in ("Geheim", "Kind0", "Ausschluss", "divers"):
            self.assertNotIn(secret, text)
        self.assertIn("weiblich", text)

    def test_movement_chart_adds_up(self):
        self.member("Neu", "male", joined=date(YEAR, 4, 1))
        lifecycle.record_exit(self.members[3], left_at=date(YEAR, 6, 30), kind=Kind.EXIT_EA)
        lifecycle.record_exit(self.members[4], left_at=date(YEAR, 7, 30), kind=Kind.EXIT_OTHER)
        slides = slides_of(self.create(self.reader))
        slide = next(s for s in slides if s.shapes.title.text_frame.text.startswith("Wir sind kleiner"))
        chart = next(shape.chart for shape in slide.shapes if shape.has_chart)
        self.assertEqual(
            list(chart.plots[0].categories),
            ["Ende 2024", "+1 Neu dabei", "−1 In die Einsatzabteilung", "−1 Andere Abgänge", "Ende 2025"],
        )
        base, totals, gains, losses = (list(series.values) for series in chart.plots[0].series)
        self.assertEqual(totals, [6, None, None, None, 5])
        self.assertEqual((gains[1], losses[2], losses[3]), (1, 1, 1))
        self.assertEqual(base, [None, 6, 6, 5, None])

    def test_contradicting_numbers_get_no_running_chart(self):
        self.member("Neu", "male", joined=date(YEAR, 4, 1))
        _, data = annual_report.report_for(self.mitte, YEAR)
        data["previous"] = {**data["previous"], "total": 3}
        with mock.patch("membership.api.viewsets.reports.annual_report.report_for", return_value=(None, data)):
            slides = slides_of(self.create(self.reader))
        slide = next(s for s in slides if s.shapes.title.text_frame.text.startswith("Wir sind gewachsen"))
        chart = next(shape.chart for shape in slide.shapes if shape.has_chart)
        self.assertEqual(list(chart.plots[0].categories), ["Ende 2024", "Ende 2025"])

    def test_years_and_activities_appear_once_there_is_something_to_show(self):
        self.assertNotIn("So haben wir uns seit 2023 entwickelt", titles(slides_of(self.create(self.reader))))
        annual_report.finalize(self.mitte, 2023)
        annual_report.save_manual(self.mitte, YEAR, {"activities": [{"label": "Tage Zeltlager", "value": 7}]})
        slides = slides_of(self.create(self.reader))
        self.assertIn("So haben wir uns seit 2023 entwickelt", titles(slides))
        self.assertIn("Tage Zeltlager", everything(slides))
        self.assertTrue(AnnualReport.objects.filter(state="final").exists())

    def test_logo_of_the_organisation_replaces_the_mark(self):
        output = BytesIO()
        Image.new("RGBA", (3000, 1000), (0, 0, 0, 0)).save(output, "PNG")
        logo = SimpleUploadedFile("logo.png", output.getvalue(), content_type="image/png")
        response = self.create(self.reader, logo=logo)
        self.assertEqual(response.status_code, 200)
        for layout in Presentation(BytesIO(response.content)).slide_layouts:
            for picture in (shape for shape in layout.shapes if shape.name == "Logo"):
                self.assertEqual(picture.image.size, (1000, 333))
                self.assertAlmostEqual(picture.width / picture.height, 3, delta=0.02)

    def test_a_logo_that_is_no_image_is_refused(self):
        logo = SimpleUploadedFile("logo.png", b"<svg/>", content_type="image/png")
        self.assertEqual(self.create(self.reader, logo=logo).status_code, 400)

    def test_every_colour_of_the_drawings_follows_the_theme(self):
        for file in FOLDER.glob("*.svg"):
            xml = etree.tostring(illustration(file.stem, 0, 0, 4)).decode()
            self.assertIn("schemeClr", xml)
            self.assertNotIn("srgbClr", xml)

    def test_empty_department_and_future_year_still_give_a_file(self):
        admin = User.objects.create_superuser("chef", password="x")
        self.client.force_authenticate(admin)
        for year in (YEAR, 2100):
            response = self.client.post(self.URL, {"department": self.nord.pk, "year": year})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(titles(slides_of(response))[-1], "Danke!")
