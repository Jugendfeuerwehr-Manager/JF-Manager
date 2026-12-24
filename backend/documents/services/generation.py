"""Fills a template for several members and joins the results into one file."""

import io

from .engine import TemplateEnvironment, WordTemplate, filled_parts
from .formats import PPTX, format_of_content
from .merging import DocumentMerger
from .photos import insert_photos
from .placeholders import PHOTO
from .powerpoint import PowerPointTemplate

# Rendered inside the request; larger batches would block one of the few web workers.
MAX_MEMBERS = 200


def open_template(content):
    if format_of_content(content) == PPTX:
        return PowerPointTemplate(content)
    return WordTemplate(content)


def generate(content, contexts):
    template = open_template(content)
    env = TemplateEnvironment()
    photos = {str(context[PHOTO]): context[PHOTO] for context in contexts if PHOTO in context}
    if isinstance(template, PowerPointTemplate):
        return template.fill(contexts, env, photos)
    return _fill_word(template, contexts, env, photos)


def _fill_word(template, contexts, env, photos):
    merger = None
    for context in contexts:
        template.render(context, env, autoescape=True)
        if merger is None:
            merger = DocumentMerger(template.docx)
            # The first copy becomes the result; the next render must not touch it.
            template.docx = None
            continue
        merger.append(template.docx)
    for part in filled_parts(merger.document.part):
        insert_photos(part, part.element, photos)
    output = io.BytesIO()
    merger.document.save(output)
    return output.getvalue()
