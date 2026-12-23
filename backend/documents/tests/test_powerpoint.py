import io

from django.test import SimpleTestCase
from lxml import etree
from PIL import Image
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE
from pptx.util import Cm

from documents.services.checking import TemplateProblem, check_template
from documents.services.generation import generate

from .helpers import pptx_bytes, slide_texts

LENA, FINN = {"vorname": "Lena"}, {"vorname": "Finn"}


def problems(content):
    try:
        check_template(content, ())
    except TemplateProblem as problem:
        return problem.messages
    return []


def opened(content):
    return Presentation(io.BytesIO(content))


def table_rows(slide):
    table = next(shape.table for shape in slide.shapes if shape.has_table)
    return [[cell.text for cell in row.cells] for row in table.rows]


class CheckPowerPointTests(SimpleTestCase):
    def test_same_rules_as_word(self):
        usage = check_template(pptx_bytes("{{ vorname }}", "{% for m in material %}{{ m.artikel }}{% endfor %}"), ())
        self.assertEqual((usage.fields, usage.lists), ({"vorname"}, {"material"}))
        self.assertIn("Meintest du „vorname“?", problems(pptx_bytes("ok", "{{ vornahme }}"))[0])
        self.assertIn("Hallo {{ vorname", problems(pptx_bytes("Hallo {{ vorname nachname }}"))[0])
        for source in ("{{ cycler() }}", "{% set x = 1 %}", "{{ vorname|safe }}", "{{ vorname.__class__ }}"):
            self.assertTrue(problems(pptx_bytes(source)), source)

    def test_refuses_what_cannot_be_repeated(self):
        def chart(presentation):
            data = CategoryChartData()
            data.categories = ["a"]
            data.add_series("s", (1,))
            presentation.slides[1].shapes.add_chart(XL_CHART_TYPE.PIE, 0, 0, Cm(5), Cm(5), data)

        def jump(presentation):
            shape = presentation.slides[0].shapes[0]
            shape.click_action.target_slide = presentation.slides[1]

        self.assertIn("Folie 2", problems(pptx_bytes("eins", "zwei", build=chart))[0])
        self.assertIn("Folie 1", problems(pptx_bytes("eins", "zwei", build=jump))[0])
        self.assertIn("keine Folie", problems(pptx_bytes())[0])

    def test_refuses_placeholders_in_the_master(self):
        def master(presentation):
            presentation.slide_master.placeholders[0].text_frame.text = "{{ vorname }}"

        self.assertIn("Folienmaster", problems(pptx_bytes("ok", build=master))[0])


class GeneratePowerPointTests(SimpleTestCase):
    def test_every_member_gets_all_slides_in_order(self):
        content = generate(pptx_bytes("Urkunde {{ vorname }}", "Rückseite {{ vorname }}"), [LENA, FINN])
        self.assertEqual(slide_texts(content), ["Urkunde Lena", "Rückseite Lena", "Urkunde Finn", "Rückseite Finn"])
        names = [str(slide.part.partname) for slide in opened(content).slides]
        self.assertEqual(len(set(names)), 4)

    def test_values_are_text_and_keep_line_breaks(self):
        value = "<a:br/> & {{ nachname }}\nzweite Zeile"
        content = generate(pptx_bytes("{{ vorname }}"), [{"vorname": value, "nachname": "Geheim"}])
        self.assertEqual(slide_texts(content), [value.replace("\n", "\v")])

    def test_placeholder_split_into_runs_keeps_the_format_of_its_start(self):
        def split(presentation):
            paragraph = presentation.slides[0].shapes[0].text_frame.paragraphs[0]
            for text in ("Für {{ vor", "na", "me }} ", "Ende"):
                run = paragraph.add_run()
                run.text = text
                run.font.bold = text == "Für {{ vor"

        slide = opened(generate(pptx_bytes("", build=split), [LENA])).slides[0]
        runs = [(run.text, run.font.bold) for run in slide.shapes[0].text_frame.paragraphs[0].runs if run.text]
        self.assertEqual(runs, [("Für Lena", True), (" ", False), ("Ende", False)])

    def test_conditions_with_german_quotes_and_comparisons(self):
        source = "{% if geschlecht == „Weiblich“ and material|length < 1 %}Liebe{% else %}Lieber{% endif %}"
        self.assertEqual(problems(pptx_bytes(source)), [])
        contexts = [{"geschlecht": "Weiblich", "material": []}, {"geschlecht": "Männlich", "material": []}]
        self.assertEqual(slide_texts(generate(pptx_bytes(source), contexts)), ["Liebe", "Lieber"])

    def test_paragraphs_and_table_rows_repeat_or_disappear(self):
        def build(presentation):
            shapes = presentation.slides[0].shapes
            table = shapes.add_table(4, 1, 0, 0, Cm(5), Cm(4)).table
            rows = ("Artikel", "{%tr for m in material %}", "{{ m.artikel }}", "{%tr endfor %}")
            for index, text in enumerate(rows):
                table.cell(index, 0).text = text

        text = "{%p for m in material %}\n{{ m.artikel }}\n{%p endfor %}"
        template = pptx_bytes(text, build=build)
        self.assertEqual(problems(template), [])
        rows = [{"artikel": "Helm"}, {"artikel": "Jacke"}]
        content = generate(template, [{"material": rows}, {"material": []}])
        self.assertEqual(slide_texts(content), ["Helm\nJacke", ""])
        first, second = opened(content).slides
        self.assertEqual(table_rows(first), [["Artikel"], ["Helm"], ["Jacke"]])
        self.assertEqual(table_rows(second), [["Artikel"]])

    def test_pictures_and_links_stay_while_notes_and_sections_go(self):
        def build(presentation):
            slide = presentation.slides[0]
            picture = io.BytesIO()
            Image.new("RGB", (4, 4), "red").save(picture, "PNG")
            slide.notes_slide.notes_text_frame.text = "Nur für mich"
            slide.shapes.add_picture(picture, 0, 0)
            slide.shapes[0].text_frame.paragraphs[0].runs[0].hyperlink.address = "https://example.org/"
            sections = """<p:extLst xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"><p:ext uri="x">
                <p14:sectionLst xmlns:p14="http://schemas.microsoft.com/office/powerpoint/2010/main"/></p:ext></p:extLst>"""
            presentation.element.append(etree.fromstring(sections))

        result = opened(generate(pptx_bytes("{{ vorname }}", build=build), [LENA, FINN]))
        for slide in result.slides:
            self.assertEqual(slide.shapes[1].image.content_type, "image/png")
            link = slide.shapes[0].text_frame.paragraphs[0].runs[0].hyperlink
            self.assertEqual(link.address, "https://example.org/")
            self.assertFalse(slide.has_notes_slide)
        self.assertNotIn(b"sectionLst", etree.tostring(result.element))
