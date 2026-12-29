import io
import zipfile
from types import SimpleNamespace

from django.test import SimpleTestCase
from docx.enum.section import WD_SECTION
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.opc.packuri import PackURI
from docx.opc.part import Part
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

from documents.services.checking import TemplateProblem, check_template
from documents.services.generation import generate
from documents.services.placeholders import FIELDS_BY_KEY, LISTS_BY_KEY
from documents.services.samples import SAMPLES, build_sample

from .helpers import docx_bytes, pptx_bytes, read, texts


def problems(content, extra=()):
    try:
        check_template(content, extra)
    except TemplateProblem as problem:
        return problem.messages
    return []


class CheckTemplateTests(SimpleTestCase):
    def test_reports_what_a_template_uses(self):
        content = docx_bytes(
            "{{ vorname }} {% if zusatz.schule %}{{ zusatz.schule }}{% endif %}",
            header="{{ nachname }}",
            table=[["{%tr for m in material %}", ""], ["{{ loop.index }}", "{{ m.artikel }}"], ["{%tr endfor %}", ""]],
        )
        usage = check_template(content, ["schule"])
        self.assertEqual(usage.fields, {"vorname", "nachname"})
        self.assertEqual(usage.extra, {"schule"})
        self.assertEqual(usage.lists, {"material"})

    def test_names_unknown_placeholders_and_suggests_the_known_one(self):
        for name, known in (("Vorname", "vorname"), ("Straße", "strasse"), ("ELTERN", "eltern")):
            self.assertEqual(
                problems(docx_bytes("{{ " + name + " }}")),
                [f"Unbekannter Platzhalter „{name}“. Meintest du „{known}“?"],
            )
        self.assertIn("zusatz.schule", problems(docx_bytes("{{ zusatz.schule }}"))[0])
        self.assertIn("m.artikel", problems(docx_bytes("{% for m in material %}{{ m.artikl }}{% endfor %}"))[0])

    def test_other_names_are_own_fields_in_the_order_of_the_document(self):
        content = docx_bytes(
            "{{ vorname }} {{ jahr }} {% if platz %}{{ platz }}{% endif %} {{ jahr }}",
            footer="{{ größe }} {{ vornahme }}",
        )
        self.assertEqual(
            check_template(content, []).custom_fields,
            [
                {"key": "jahr", "similar": ""},
                {"key": "platz", "similar": ""},
                {"key": "größe", "similar": ""},
                {"key": "vornahme", "similar": "vorname"},
            ],
        )
        slides = pptx_bytes("{{ vorname }} {{ jahr }}")
        self.assertEqual(check_template(slides, []).custom, ["jahr"])

    def test_own_fields_have_simple_names_and_a_limit(self):
        for source in ("{{ jahr der ehrung }}", "{{ jahr-ehrung }}"):
            self.assertIn("jahr_der_ehrung", problems(docx_bytes(source))[0])
        for name in ("self", "loop", "zusatz", "_x", "jahr.zahl"):
            self.assertIn("Unbekannter Platzhalter", problems(docx_bytes("{{ " + name + " }}"))[0], name)
        many = " ".join(f"{{{{ feld_{number} }}}}" for number in range(31))
        self.assertIn("Höchstens 30", problems(docx_bytes(many))[0])

    def test_health_notes_are_not_available(self):
        # Like any unknown name they are a field to fill in, never read from the member.
        for name in ("health_notes", "gesundheit"):
            usage = check_template(docx_bytes("{{ " + name + " }}"), [])
            self.assertEqual((usage.fields, usage.custom), (set(), [name]))

    def test_syntax_error_names_the_paragraph(self):
        self.assertIn("Hallo {{ vorname", problems(docx_bytes("Anfang", "Hallo {{ vorname nachname }}"))[0])
        self.assertIn("nicht vollständig", problems(docx_bytes("{% if vorname %} ohne Ende"))[0])

    def test_refuses_everything_beyond_placeholders_loops_and_conditions(self):
        for source in (
            "{{ vorname.__class__ }}",
            "{{ ''.__class__.__mro__ }}",
            "{{ cycler() }}",
            "{% for x in range(100000000) %}x{% endfor %}",
            "{{ 'a' * 1000000000 }}",
            "{% set x = 1 %}",
            "{% include 'x' %}",
            "{{ vorname|safe }}",
            "{{ vorname|format(1) }}",
            "{% macro x() %}{% endmacro %}",
            "{{ zusatz['schule'] }}",
        ):
            with self.subTest(source):
                self.assertTrue(problems(docx_bytes(source), ["schule"]))
                self.assertTrue(problems(docx_bytes("ok", footer=source), ["schule"]))

    def test_limits_nested_loops(self):
        source = "{% for a in eltern %}" * 3 + "x" + "{% endfor %}" * 3
        self.assertIn("2-fach", problems(docx_bytes(source))[0])

    def test_refuses_damaged_files_and_dtds(self):
        self.assertTrue(problems(b"PK kaputt"))
        source = io.BytesIO(docx_bytes("{{ vorname }}"))
        target = io.BytesIO()
        with zipfile.ZipFile(source) as old, zipfile.ZipFile(target, "w") as new:
            for name in old.namelist():
                data = old.read(name)
                if name == "word/document.xml":
                    data = data.replace(b"<w:document", b'<!DOCTYPE x [<!ENTITY a "b">]><w:document', 1)
                new.writestr(name, data)
        self.assertIn("nicht erlaubte", problems(target.getvalue())[0])

    def test_samples_are_valid_templates(self):
        extra = SimpleNamespace(key="schule", label="Schule")
        for kind in SAMPLES:
            self.assertEqual(problems(build_sample(kind)), [], kind)
            self.assertEqual(problems(build_sample(kind, [extra]), ["schule"]), [], kind)

    def test_demo_shows_every_placeholder(self):
        usage = check_template(build_sample("demo", [SimpleNamespace(key="schule", label="Schule")]), ["schule"])
        self.assertEqual(usage.fields, set(FIELDS_BY_KEY))
        self.assertEqual(usage.lists, set(LISTS_BY_KEY))
        self.assertEqual(usage.extra, {"schule"})

    def test_refuses_footnotes(self):
        def footnote(document):
            part = Part(PackURI("/word/footnotes.xml"), "application/xml", b"<x/>", document.part.package)
            document.part.relate_to(part, RT.FOOTNOTES)
            document.add_paragraph().add_run()._r.append(OxmlElement("w:footnoteReference"))

        self.assertIn("Fußnoten", problems(docx_bytes(build=footnote))[0])


class GenerateTests(SimpleTestCase):
    def test_one_copy_per_member_each_on_its_own_page(self):
        content = docx_bytes("Urkunde für {{ vorname }}")
        document = read(generate(content, [{"vorname": "Lena"}, {"vorname": "Finn"}, {"vorname": "Mila"}]))
        self.assertEqual(texts(document), ["Urkunde für Lena", "Urkunde für Finn", "Urkunde für Mila"])
        self.assertEqual(len(document.sections), 3)
        for section in document.sections:
            self.assertEqual(section.start_type, WD_SECTION.NEW_PAGE)
            self.assertEqual(section._sectPr.find(qn("w:pgNumType")).get(qn("w:start")), "1")

    def test_headers_and_footers_belong_to_their_member(self):
        content = docx_bytes("Text", header="Für {{ vorname }}", footer="Fester Text")
        document = read(generate(content, [{"vorname": "Lena"}, {"vorname": "Finn"}]))
        self.assertEqual([section.header.paragraphs[0].text for section in document.sections], ["Für Lena", "Für Finn"])
        self.assertEqual(
            [section.footer.paragraphs[0].text for section in document.sections], ["Fester Text", "Fester Text"]
        )

    def test_table_rows_repeat_and_empty_lists_leave_no_row(self):
        content = docx_bytes(
            table=[
                ["Artikel", "Menge"],
                ["{%tr for m in material %}", ""],
                ["{{ m.artikel }}", "{{ m.menge }}"],
                ["{%tr endfor %}", ""],
            ]
        )
        rows = [{"artikel": "Helm", "menge": "1"}, {"artikel": "Handschuhe", "menge": "2"}]
        document = read(generate(content, [{"material": rows}, {"material": []}]))
        first, second = [[[cell.text for cell in row.cells] for row in table.rows] for table in document.tables]
        self.assertEqual(first, [["Artikel", "Menge"], ["Helm", "1"], ["Handschuhe", "2"]])
        self.assertEqual(second, [["Artikel", "Menge"]])
        self.assertEqual(len(document.sections), 2)

    def test_values_are_text_not_markup_or_template(self):
        value = "<w:br/> & {{ nachname }} {% if x %}"
        document = read(generate(docx_bytes("{{ vorname }}"), [{"vorname": value, "nachname": "Geheim"}]))
        self.assertEqual(texts(document), [value])

    def test_german_quotes_from_word_work_in_conditions(self):
        content = docx_bytes("{% if geschlecht == „Weiblich“ %}Liebe{% else %}Lieber{% endif %}")
        self.assertEqual(problems(content), [])
        document = read(generate(content, [{"geschlecht": "Weiblich"}, {"geschlecht": "Männlich"}]))
        self.assertEqual(texts(document), ["Liebe", "Lieber"])

    def test_placeholder_split_by_word_into_several_runs(self):
        def split(document):
            paragraph = document.add_paragraph()
            for text in ("{{ vor", "na", "me }}"):
                paragraph.add_run(text).bold = text == "na"

        document = read(generate(docx_bytes(build=split), [{"vorname": "Lena"}]))
        self.assertEqual(texts(document), ["Lena"])

    def test_numbered_lists_restart_for_every_member(self):
        content = docx_bytes(build=lambda document: _numbered(document, "Punkt eins", "Punkt zwei"))
        document = read(generate(content, [{}, {}, {}]))
        numbers = [element.get(qn("w:val")) for element in document.element.body.iter(qn("w:numId"))]
        self.assertEqual(numbers[0], numbers[1])
        self.assertEqual(len(set(numbers)), 3)
        known = [n.get(qn("w:numId")) for n in document.part.numbering_part.element.findall(qn("w:num"))]
        self.assertTrue(set(numbers) <= set(known))
        self.assertEqual(len(known), len(set(known)))

    def test_lists_from_a_paragraph_style_restart_too(self):
        document = read(generate(docx_bytes(numbered=["Eins", "Zwei"]), [{}, {}, {}]))
        numbers = [element.get(qn("w:val")) for element in document.element.body.iter(qn("w:numId"))]
        self.assertEqual(len(numbers), 4)
        self.assertEqual(len(set(numbers)), 2)

    def test_later_sections_do_not_lend_their_header_to_the_next_member(self):
        def second_section(document):
            document.add_paragraph("Seite 1")
            section = document.add_section(WD_SECTION.NEW_PAGE)
            section.header.is_linked_to_previous = False
            section.header.paragraphs[0].text = "Anlage {{ vorname }}"
            document.add_paragraph("Seite 2")

        document = read(generate(docx_bytes(build=second_section), [{"vorname": "Lena"}, {"vorname": "Finn"}]))
        headers = [section.header.paragraphs[0].text for section in document.sections]
        self.assertEqual(headers, ["", "Anlage Lena", "", "Anlage Finn"])


def _numbered(document, *lines):
    style = document.styles["List Number"].element
    number = style.find(f"{qn('w:pPr')}/{qn('w:numPr')}/{qn('w:numId')}").get(qn("w:val"))
    for line in lines:
        properties = document.add_paragraph(line).paragraph_format.element.get_or_add_pPr()
        numbering = OxmlElement("w:numPr")
        for tag, value in (("w:ilvl", "0"), ("w:numId", number)):
            element = OxmlElement(tag)
            element.set(qn("w:val"), value)
            numbering.append(element)
        properties.append(numbering)
