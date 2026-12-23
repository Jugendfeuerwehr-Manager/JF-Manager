"""Fills a template for several members and joins the results into one file."""

import io

from .engine import TemplateEnvironment, WordTemplate
from .formats import PPTX, format_of_content
from .merging import DocumentMerger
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
    if isinstance(template, PowerPointTemplate):
        return template.fill(contexts, env)
    return _fill_word(template, contexts, env)


def _fill_word(template, contexts, env):
    merger = None
    for context in contexts:
        template.render(context, env, autoescape=True)
        if merger is None:
            merger = DocumentMerger(template.docx)
            # The first copy becomes the result; the next render must not touch it.
            template.docx = None
            continue
        merger.append(template.docx)
    output = io.BytesIO()
    merger.document.save(output)
    return output.getvalue()
