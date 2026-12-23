import io

from docx import Document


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
