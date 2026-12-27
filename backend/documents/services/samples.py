"""Ready-made example templates: they show the placeholders in a working file."""

import io
from collections.abc import Callable
from dataclasses import dataclass

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt
from PIL import Image, ImageDraw
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Cm as SlideCm
from pptx.util import Pt as SlidePt

from .placeholders import EXTRA, FIELDS, LISTS


def build_sample(kind, extra_fields=()):
    """``extra_fields``: the additional member fields the demo may show."""
    sample = SAMPLES[kind]
    document = sample.build(extra_fields)
    document.core_properties.author = "JF-Manager"
    document.core_properties.title = sample.filename.rsplit(".", 1)[0]
    output = io.BytesIO()
    document.save(output)
    return output.getvalue()


def _stand_in():
    """A grey portrait that shows where the photo will be."""
    image = Image.new("RGB", (300, 400), "#e5e7eb")
    draw = ImageDraw.Draw(image)
    draw.ellipse((90, 80, 210, 220), fill="#9ca3af")
    draw.ellipse((30, 250, 270, 560), fill="#9ca3af")
    output = io.BytesIO()
    image.save(output, "PNG")
    output.seek(0)
    return output


def _new_document(width, height, margin):
    document = Document()
    section = document.sections[0]
    section.page_width, section.page_height = Cm(width), Cm(height)
    section.left_margin = section.right_margin = Cm(margin)
    section.top_margin = section.bottom_margin = Cm(2)
    document.styles["Normal"].font.name = "Arial"
    document.styles["Normal"].font.size = Pt(11)
    return document


def _letter(_extra_fields):
    document = _new_document(21, 29.7, 2.5)
    document.add_paragraph("An die Eltern von\n{{ vorname }} {{ nachname }}\n{{ strasse }}\n{{ plz }} {{ ort }}")
    document.add_paragraph("{{ datum }}").alignment = WD_ALIGN_PARAGRAPH.RIGHT
    document.add_paragraph().add_run("Qualifikationen von {{ vorname }}").bold = True
    document.add_paragraph("Liebe Eltern,")
    document.add_paragraph(
        "{{ vorname }} ist seit {{ eingetreten }} bei uns in der Jugendfeuerwehr"
        "{% if gruppen %} ({{ gruppen }}){% endif %}."
    )
    document.add_paragraph("{%p if qualifikationen %}")
    document.add_paragraph("Diese Qualifikationen sind bei uns eingetragen:")
    table = document.add_table(rows=4, cols=3, style="Table Grid")
    for cell, text in zip(table.rows[0].cells, ("Qualifikation", "Erworben am", "Gültig bis"), strict=True):
        cell.paragraphs[0].add_run(text).bold = True
    table.rows[1].cells[0].text = "{%tr for q in qualifikationen %}"
    for cell, text in zip(
        table.rows[2].cells, ("{{ q.name }}", "{{ q.erworben }}", "{{ q.gueltig_bis }}"), strict=True
    ):
        cell.text = text
    table.rows[3].cells[0].text = "{%tr endfor %}"
    document.add_paragraph("{%p else %}")
    document.add_paragraph("Bisher sind bei uns keine Qualifikationen eingetragen.")
    document.add_paragraph("{%p endif %}")
    document.add_paragraph()
    document.add_paragraph("Viele Grüße\nEure Jugendfeuerwehr")
    return document


def _certificate(_extra_fields):
    document = _new_document(29.7, 21, 3)
    document.sections[0].orientation = WD_ORIENT.LANDSCAPE
    lines = (
        ("Urkunde", 48, True, 60),
        ("{{ vorname }} {{ nachname }}", 32, True, 40),
        ("geboren am {{ geburtsdatum }}", 14, False, 6),
        ("hat erfolgreich an der Ausbildung der Jugendfeuerwehr teilgenommen.", 16, False, 30),
        ("{{ abteilungen }}, {{ datum }}", 14, False, 40),
        ("______________________________\nUnterschrift", 12, False, 40),
    )
    for text, size, bold, space_before in lines:
        paragraph = document.add_paragraph()
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        paragraph.paragraph_format.space_before = Pt(space_before)
        run = paragraph.add_run(text)
        run.font.size = Pt(size)
        run.bold = bold
    return document


def _confirmation(_extra_fields):
    """Also the built-in template of the operations; most brigades sign and stamp it."""
    document = _new_document(21, 29.7, 2.5)
    document.add_paragraph("Freiwillige Feuerwehr\n{{ abteilung }}")
    document.add_paragraph("{{ datum }}").alignment = WD_ALIGN_PARAGRAPH.RIGHT
    title = document.add_paragraph()
    title.paragraph_format.space_before = Pt(24)
    title.paragraph_format.space_after = Pt(12)
    run = title.add_run("Bestätigung über die Teilnahme an einem Feuerwehreinsatz")
    run.bold, run.font.size = True, Pt(15)
    document.add_paragraph("Hiermit bestätigen wir, dass")
    person = document.add_paragraph().add_run("{{ name }}")
    person.bold, person.font.size = True, Pt(13)
    document.add_paragraph("als Mitglied der Freiwilligen Feuerwehr an einem Einsatz teilgenommen hat.")
    table = document.add_table(rows=0, cols=2, style="Table Grid")
    for label, value in (
        ("Beginn", "{{ teilnahme_von }}"),
        ("Ende", "{{ teilnahme_bis }}"),
        ("Nicht arbeitsfähig bis", "{{ nicht_arbeitsfaehig_bis }}"),
    ):
        cells = table.add_row().cells
        cells[0].text = label
        cells[1].paragraphs[0].add_run(value).bold = True
    note = document.add_paragraph()
    note.paragraph_format.space_before = Pt(12)
    note.add_run(
        '{% if aufschlag != "0" %}Die Zeit nach dem Einsatzende ({{ aufschlag }} Minuten) ist für Körperreinigung, Umkleiden '
        "und Erholung vorgesehen.{% endif %}"
    )
    signature = document.add_paragraph("______________________________\nUnterschrift, Stempel")
    signature.paragraph_format.space_before = Pt(60)
    return document


def _table(document, header, rows):
    table = document.add_table(rows=1, cols=len(header), style="Table Grid")
    for cell, text in zip(table.rows[0].cells, header, strict=True):
        cell.paragraphs[0].add_run(text).bold = True
    for row in rows:
        for cell, text in zip(table.add_row().cells, row, strict=False):
            cell.text = text


def _word_field(paragraph, code):
    """A field Word calculates itself, e.g. the page number."""
    for kind in ("begin", None, "end"):
        run = paragraph.add_run()._r
        if kind is None:
            instruction = OxmlElement("w:instrText")
            instruction.set(qn("xml:space"), "preserve")
            instruction.text = f" {code} "
            run.append(instruction)
            continue
        char = OxmlElement("w:fldChar")
        char.set(qn("w:fldCharType"), kind)
        run.append(char)


def _demo(extra_fields):
    document = _new_document(29.7, 21, 2)
    section = document.sections[0]
    section.orientation = WD_ORIENT.LANDSCAPE
    section.header.paragraphs[0].text = "Kopfzeile: {{ name }}, {{ abteilungen }}"
    footer = section.footer.paragraphs[0]
    footer.text = "Fußzeile: Stand {{ datum }}, Seite "
    _word_field(footer, "PAGE")
    footer.add_run(" von ")
    _word_field(footer, "SECTIONPAGES")

    document.add_heading("Alle Möglichkeiten für {{ name }}", 1)
    document.add_paragraph(
        "Öffne diese Vorlage in Word und erstelle daraus ein Dokument. Im Vergleich siehst du, was aus welchem "
        "Platzhalter wird. Kopiere heraus, was du brauchst. Nennt der JF-Manager Angaben, die du nicht sehen "
        "darfst, lösche den passenden Abschnitt."
    )

    document.add_heading("1. Angaben zum Mitglied", 2)
    _table(document, ("Angabe", "Inhalt"), [(field.label, f"{{{{ {field.key} }}}}") for field in FIELDS])
    formatted = document.add_paragraph("Die Formatierung in Word bleibt erhalten: ")
    formatted.add_run("{{ vorname }}").bold = True
    formatted.add_run(" und ")
    formatted.add_run("{{ nachname }}").italic = True

    document.add_heading("Foto", 3)
    document.add_paragraph(
        "Das graue Bild ist der Platzhalter für das Profilbild. In seinem Alternativtext steht der Platzhalter für "
        "das Foto (Rechtsklick auf das Bild, „Alternativtext“). Größe, Position und Rahmen des Bildes bleiben, das "
        "Foto wird passend zugeschnitten. Ohne Profilbild bleibt die Stelle leer."
    )
    document.add_picture(_stand_in(), width=Cm(3), height=Cm(4))
    document.inline_shapes[0]._inline.docPr.set("descr", "{{ foto }}")
    document.add_paragraph("{% if foto %}Profilbild vorhanden{% else %}Kein Profilbild hinterlegt{% endif %}")

    document.add_heading("2. Eigene Zusatzfelder", 2)
    if extra_fields:
        rows = [(definition.label, f"{{{{ {EXTRA}.{definition.key} }}}}") for definition in extra_fields]
        _table(document, ("Zusatzfeld", "Inhalt"), rows)
    else:
        document.add_paragraph(
            "Hier stehen eure Zusatzfelder, sobald welche für die Organisation angelegt sind. "
            "Die Schreibweise steht auf der Seite Dokumentvorlagen."
        )

    document.add_heading("3. Text unter einer Bedingung", 2)
    for text in (
        'Anrede: {% if geschlecht == "Weiblich" %}Liebe{% elif geschlecht == "Männlich" %}Lieber'
        "{% else %}Hallo{% endif %} {{ vorname }}",
        "Nur wenn ausgefüllt: {% if telefon %}Telefon {{ telefon }}{% else %}keine Telefonnummer{% endif %}",
        "Mehreres zusammen: {% if email and (telefon or mobil) %}per E-Mail und Telefon erreichbar"
        "{% else %}nicht auf beiden Wegen erreichbar{% endif %}",
        "Verneinung: {% if not gruppen %}noch in keiner Gruppe{% else %}zugeordnet zu {{ gruppen }}{% endif %}",
        'Kurzform: {{ "Schwimmer" if schwimmer == "Ja" else "Nichtschwimmer" }}',
        "Ganzer Absatz, der sonst samt Leerzeile verschwindet:",
        "{%p if ausgetreten %}",
        "{{ vorname }} ist am {{ ausgetreten }} ausgetreten.",
        "{%p else %}",
        "{{ vorname }} ist seit {{ eingetreten }} dabei.",
        "{%p endif %}",
    ):
        document.add_paragraph(text)

    document.add_heading("4. Groß, klein und Anzahl", 2)
    document.add_paragraph("Großbuchstaben: {{ nachname|upper }}")
    document.add_paragraph("Kleinbuchstaben: {{ nachname|lower }}")
    document.add_paragraph("Anzahl: {{ qualifikationen|length }} Qualifikationen")

    document.add_heading("5. Aufzählung", 2)
    document.add_paragraph(
        "Im Satz: {% for q in qualifikationen %}{{ q.name }}{% if not loop.last %}, {% endif %}"
        "{% else %}keine{% endfor %}"
    )
    document.add_paragraph("Als Liste:")
    document.add_paragraph("{%p for e in eltern %}")
    document.add_paragraph("{{ e.name }}", style="List Bullet")
    document.add_paragraph("{%p endfor %}")

    document.add_heading("6. Tabellen", 2)
    for entry in LISTS:
        document.add_heading(entry.label, 3)
        document.add_paragraph(f"{{%p if {entry.key} %}}")
        values = [f"{{{{ {entry.item}.{field.key} }}}}" for field in entry.fields]
        _table(
            document,
            ("Nr.", *(field.label for field in entry.fields)),
            [
                (f"{{%tr for {entry.item} in {entry.key} %}}",),
                ("{{ loop.index }}", *values),
                ("{%tr endfor %}",),
            ],
        )
        document.add_paragraph("{%p else %}")
        document.add_paragraph("Keine Einträge.")
        document.add_paragraph("{%p endif %}")
    return document


def _slide_certificate(_extra_fields):
    presentation = Presentation()
    presentation.slide_width, presentation.slide_height = SlideCm(29.7), SlideCm(21)
    slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    red = RGBColor(0xB9, 0x1C, 0x1C)
    frame = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, SlideCm(1), SlideCm(1), SlideCm(27.7), SlideCm(19))
    frame.fill.background()
    frame.line.color.rgb, frame.line.width = red, SlidePt(6)
    photo = slide.shapes.add_picture(_stand_in(), SlideCm(24), SlideCm(2.5), SlideCm(3.3), SlideCm(4.4))
    photo.name = "Foto"
    photo._element.nvPicPr.cNvPr.set("descr", "{{ foto }}")
    lines = (
        ("Urkunde", 60, True, red, 2.2, 3),
        ("{{ vorname }} {{ nachname }}", 40, True, None, 6, 2.2),
        ("geboren am {{ geburtsdatum }}", 16, False, None, 8.4, 1),
        ("hat erfolgreich an der Ausbildung der Jugendfeuerwehr teilgenommen.", 20, False, None, 10, 1.4),
        (
            "{% if qualifikationen %}Qualifikationen: {% for q in qualifikationen %}{{ q.name }}"
            "{% if not loop.last %}, {% endif %}{% endfor %}{% endif %}",
            14,
            False,
            None,
            12,
            2,
        ),
        ("{{ abteilungen }}, {{ datum }}", 16, False, None, 14.8, 1),
        ("______________________________\nUnterschrift", 12, False, None, 17, 1.6),
    )
    for text, size, bold, color, top, height in lines:
        box = slide.shapes.add_textbox(SlideCm(2.5), SlideCm(top), SlideCm(24.7), SlideCm(height)).text_frame
        box.word_wrap = True
        box.text = text
        for paragraph in box.paragraphs:
            paragraph.alignment = PP_ALIGN.CENTER
            paragraph.font.size, paragraph.font.bold = SlidePt(size), bold
            if color is not None:
                paragraph.font.color.rgb = color
    return presentation


@dataclass(frozen=True)
class Sample:
    filename: str
    build: Callable


SAMPLES = {
    "letter": Sample("Beispiel Serienbrief.docx", _letter),
    "certificate": Sample("Beispiel Urkunde.docx", _certificate),
    "slides": Sample("Beispiel Urkunde.pptx", _slide_certificate),
    "confirmation": Sample("Einsatzbestätigung.docx", _confirmation),
    "demo": Sample("Alle Möglichkeiten.docx", _demo),
}
