"""docxtpl, limited to what document templates need.

Templates come from users, so Jinja runs sandboxed and escaped, and ``checking`` accepts only a
small part of the language before anything is rendered.
"""

import io
import re

from docxtpl import DocxTemplate
from jinja2.sandbox import ImmutableSandboxedEnvironment

TAG = re.compile(r"\{[{%].*?[%}]\}", re.DOTALL)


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


class WordTemplate(DocxTemplate):
    def __init__(self, content):
        super().__init__(io.BytesIO(content))
        self._patched = {}

    def patch_xml(self, src_xml):
        if src_xml not in self._patched:
            patched = super().patch_xml(src_xml)
            # German Word turns "Text" into „Text“; docxtpl only knows the closing quote.
            self._patched[src_xml] = TAG.sub(lambda match: match.group(0).replace("„", '"'), patched)
        return self._patched[src_xml]

    def render_properties(self, context, jinja_env=None):
        """Title, author etc. are plain text, not part of the template."""

    def render_footnotes(self, context, jinja_env=None):
        """Templates with footnotes are refused on upload."""

    def sources(self):
        """The Jinja source of the body and of every header and footer."""
        self.render_init()
        yield self.patch_xml(self.get_xml())
        for uri in (self.HEADER_URI, self.FOOTER_URI):
            for _key, part in self.get_headers_footers(uri):
                yield self.patch_xml(self.get_part_xml(part))
