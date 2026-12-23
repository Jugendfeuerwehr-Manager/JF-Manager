"""Ready-made example templates: they show the placeholders in a working file."""

import io

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt


def build_sample(kind):
    document = SAMPLES[kind]()
    document.core_properties.author = "JF-Manager"
    document.core_properties.title = SAMPLE_NAMES[kind]
    output = io.BytesIO()
    document.save(output)
    return output.getvalue()


def _new_document(width, height, margin):
    document = Document()
    section = document.sections[0]
    section.page_width, section.page_height = Cm(width), Cm(height)
    section.left_margin = section.right_margin = Cm(margin)
    section.top_margin = section.bottom_margin = Cm(2)
    document.styles["Normal"].font.name = "Arial"
    document.styles["Normal"].font.size = Pt(11)
    return document


def _letter():
    document = _new_document(21, 29.7, 2.5)
    document.add_paragraph("An die Eltern von\n{{ vorname }} {{ nachname }}\n{{ strasse }}\n{{ plz }} {{ ort }}")
    document.add_paragraph("{{ datum }}").alignment = WD_ALIGN_PARAGRAPH.RIGHT
    document.add_paragraph().add_run("Qualifikationen von {{ vorname }}").bold = True
    document.add_paragraph("Liebe Eltern,")
    document.add_paragraph(
        "{{ vorname }} ist seit {{ eingetreten }} bei uns in der Jugendfeuerwehr"
        "{% if gruppen %} und gehört zur Gruppe {{ gruppen }}{% endif %}."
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


def _certificate():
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


SAMPLES = {"letter": _letter, "certificate": _certificate}
SAMPLE_NAMES = {"letter": "Beispiel Serienbrief", "certificate": "Beispiel Urkunde"}
