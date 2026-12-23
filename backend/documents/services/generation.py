"""Fills a template for several members and joins the results into one Word file."""

import io

from .engine import TemplateEnvironment, WordTemplate
from .merging import DocumentMerger

# Rendered inside the request; larger batches would block one of the few web workers.
MAX_MEMBERS = 200


def generate(content, contexts):
    template = WordTemplate(content)
    env = TemplateEnvironment()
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
