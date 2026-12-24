"""Jinja and docxtpl, limited to what document templates need.

Templates come from users, so Jinja runs sandboxed and escaped, and ``checking`` accepts only a
small part of the language before anything is rendered.
"""

import io
import re

from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docxtpl import DocxTemplate
from jinja2.sandbox import ImmutableSandboxedEnvironment

from .photos import PICTURE_NEEDED, has_unusable_mark, mark_photos

TAG = re.compile(r"\{[{%].*?[%}]\}", re.DOTALL)

UNSUPPORTED_PARTS = (
    ("/word/footnotes.xml", "Fußnoten", "<w:footnoteReference"),
    ("/word/endnotes.xml", "Endnoten", "<w:endnoteReference"),
)


class TemplateEnvironment(ImmutableSandboxedEnvironment):
    """Compiles each part once; a batch renders the same parts for every member."""

    def __init__(self):
        super().__init__(autoescape=True)
        self.globals.clear()
        self._compiled = {}

    def from_string(self, source, *args, **kwargs):
        if source not in self._compiled:
            self._compiled[source] = super().from_string(source, *args, **kwargs)
        return self._compiled[source]


def filled_parts(main):
    """The body and every header and footer of a Word document."""
    related = [relation.target_part for relation in main.rels.values() if relation.reltype in (RT.HEADER, RT.FOOTER)]
    return [main, *related]


class WordTemplate(DocxTemplate):
    def __init__(self, content):
        super().__init__(io.BytesIO(content))
        self._patched = {}

    def patch_xml(self, src_xml):
        if src_xml not in self._patched:
            patched = super().patch_xml(src_xml)
            # German Word turns "Text" into „Text“; docxtpl only knows the closing quote.
            self._patched[src_xml] = mark_photos(TAG.sub(lambda match: match.group(0).replace("„", '"'), patched))
        return self._patched[src_xml]

    def render_properties(self, context, jinja_env=None):
        """Title, author etc. are plain text, not part of the template."""

    def render_footnotes(self, context, jinja_env=None):
        """Templates with footnotes are refused on upload."""

    def problems(self):
        """What the file contains that cannot be filled."""
        main = self.get_docx().part
        parts = {str(part.partname): part for part in main.package.iter_parts()}
        body = self.get_xml()
        problems = [
            f"{label} werden in Vorlagen nicht unterstützt. Bitte entfernen."
            for name, label, reference in UNSUPPORTED_PARTS
            if name in parts and reference in body
        ]
        if any(has_unusable_mark(part.element) for part in filled_parts(main)):
            problems.append(PICTURE_NEEDED)
        return problems

    def sources(self):
        """The Jinja source of the body and of every header and footer."""
        self.render_init()
        yield self.patch_xml(self.get_xml())
        for uri in (self.HEADER_URI, self.FOOTER_URI):
            for _key, part in self.get_headers_footers(uri):
                yield self.patch_xml(self.get_part_xml(part))
