import io

from docx import Document
from pptx import Presentation
from pptx.util import Cm


def docx_bytes(*paragraphs, header=None, footer=None, table=None, numbered=(), build=None):
    """A small Word file; ``table`` is a list of rows."""
    document = Document()
    for text in paragraphs:
        document.add_paragraph(text)
    for text in numbered:
        document.add_paragraph(text, style="List Number")
    if table:
        grid = document.add_table(rows=len(table), cols=len(table[0]))
        for row, values in zip(grid.rows, table, strict=True):
            for cell, value in zip(row.cells, values, strict=True):
                cell.text = value
    if header:
        document.sections[0].header.paragraphs[0].text = header
    if footer:
        document.sections[0].footer.paragraphs[0].text = footer
    if build:
        build(document)
    output = io.BytesIO()
    document.save(output)
    return output.getvalue()


def read(content):
    return Document(io.BytesIO(content))


def texts(document):
    return [paragraph.text for paragraph in document.paragraphs if paragraph.text]


def pptx_bytes(*slides, build=None):
    """A PowerPoint file; every argument is the text of one slide."""
    presentation = Presentation()
    for text in slides:
        slide = presentation.slides.add_slide(presentation.slide_layouts[6])
        slide.shapes.add_textbox(0, 0, Cm(20), Cm(5)).text_frame.text = text
    if build:
        build(presentation)
    output = io.BytesIO()
    presentation.save(output)
    return output.getvalue()


def slides_of(content):
    return Presentation(io.BytesIO(content)).slides


def slide_texts(content):
    return [
        "|".join(shape.text_frame.text for shape in slide.shapes if shape.has_text_frame)
        for slide in slides_of(content)
    ]
