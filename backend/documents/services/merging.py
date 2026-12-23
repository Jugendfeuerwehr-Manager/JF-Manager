"""Joins copies of the same template into one document.

All copies come from one file, so styles, numbering definitions, images and relationship ids are
identical. Only the body and headers or footers with placeholders differ. Every copy keeps its own
sections: page format, margins, header and footer stay as in the template, and page numbers start
again at 1.
"""

from copy import deepcopy

from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.opc.packuri import PackURI
from docx.opc.part import XmlPart
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

W14 = "{http://schemas.microsoft.com/office/word/2010/wordml}"
EMPTY_PART = {
    "header": b'<w:hdr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:p/></w:hdr>',
    "footer": b'<w:ftr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:p/></w:ftr>',
}
# Must be unique in a document or point to something that is; copies do without them.
SINGLE_USE = ("w:bookmarkStart", "w:bookmarkEnd", "w:commentRangeStart", "w:commentRangeEnd", "w:commentReference")
# Elements that follow pgNumType in the schema order of sectPr.
AFTER_PAGE_NUMBERS = (
    "w:cols",
    "w:formProt",
    "w:vAlign",
    "w:noEndnote",
    "w:titlePg",
    "w:textDirection",
    "w:bidi",
    "w:rtlGutter",
    "w:docGrid",
    "w:printerSettings",
    "w:sectPrChange",
)


class DocumentMerger:
    def __init__(self, document):
        self.document = document
        self.part = document.part
        self.body = document.element.body
        self.shape_id = 0
        self.part_number = 1000
        self.style_lists = None
        # Compared with every copy: header and footer parts as the first member has them.
        self.first_parts = {
            key: relation.target_part.blob
            for key, relation in self.part.rels.items()
            if relation.reltype in (RT.HEADER, RT.FOOTER)
        }
        self._drop_attached_template()
        self._start_document(self.body)
        self._number_shapes(self.body)

    def append(self, copy):
        self._close_last_section()
        relations = self._take_over_parts(copy.part)
        source = copy.element.body
        for tag in SINGLE_USE:
            for element in list(source.iter(qn(tag))):
                element.getparent().remove(element)
        for reference in source.iter(qn("w:headerReference"), qn("w:footerReference")):
            key = reference.get(qn("r:id"))
            reference.set(qn("r:id"), relations.get(key, key))
        for element in source.iter(qn("w:p"), qn("w:tr")):
            element.attrib.pop(f"{W14}paraId", None)
            element.attrib.pop(f"{W14}textId", None)
        for properties in source.iter(qn("w:sdtPr")):
            for identifier in properties.findall(qn("w:id")):
                properties.remove(identifier)
        self._restart_lists(source)
        self._start_document(source)
        self._number_shapes(source)
        for element in list(source):
            self.body.append(element)

    def _start_document(self, body):
        """The first section of a copy starts on a new page with page number 1."""
        sections = list(body.iter(qn("w:sectPr")))
        if not sections:
            sections = [OxmlElement("w:sectPr")]
            body.append(sections[0])
        first = sections[0]
        for kind in first.findall(qn("w:type")):
            if kind.get(qn("w:val")) == "continuous":
                first.remove(kind)
        numbers = first.find(qn("w:pgNumType"))
        if numbers is None:
            numbers = OxmlElement("w:pgNumType")
            first.insert_element_before(numbers, *AFTER_PAGE_NUMBERS)
        if numbers.get(qn("w:start")) is None:
            numbers.set(qn("w:start"), "1")
        self._stop_inheritance(first, sections[1:])

    def _stop_inheritance(self, first, later):
        """A section without a header shows the one before it, here that of the previous member."""
        for kind in ("footer", "header"):
            tag = qn(f"w:{kind}Reference")
            present = {reference.get(qn("w:type")) for reference in first.findall(tag)}
            used = {reference.get(qn("w:type")) for section in later for reference in section.findall(tag)}
            for variant in sorted(used - present):
                reference = OxmlElement(f"w:{kind}Reference")
                reference.set(qn("w:type"), variant)
                reference.set(qn("r:id"), self._empty_part(kind))
                first.insert(0, reference)

    def _empty_part(self, kind):
        reltype = RT.HEADER if kind == "header" else RT.FOOTER
        content_type = f"application/vnd.openxmlformats-officedocument.wordprocessingml.{kind}+xml"
        return self._add_part(kind, reltype, content_type, EMPTY_PART[kind]).rId

    def _add_part(self, kind, reltype, content_type, blob):
        self.part_number += 1
        name = PackURI(f"/word/{kind}{self.part_number}.xml")
        new_part = XmlPart.load(name, content_type, blob, self.part.package)
        key = self.part.relate_to(new_part, reltype)
        return self.part.rels[key]

    def _close_last_section(self):
        """Move the final section settings into the last paragraph, so another section can follow."""
        section = self.body.find(qn("w:sectPr"))
        self.body.remove(section)
        last = self.body[-1] if len(self.body) else None
        if last is None or last.tag != qn("w:p") or last.find(f"{qn('w:pPr')}/{qn('w:sectPr')}") is not None:
            last = self._tiny_paragraph()
            self.body.append(last)
        last.get_or_add_pPr().append(section)
        changes = last.pPr.find(qn("w:pPrChange"))
        if changes is not None:
            last.pPr.append(changes)

    @staticmethod
    def _tiny_paragraph():
        """Holds a section break after a table without pushing it onto another page."""
        paragraph = OxmlElement("w:p")
        spacing = OxmlElement("w:spacing")
        for name, value in (("before", "0"), ("after", "0"), ("line", "20"), ("lineRule", "exact")):
            spacing.set(qn(f"w:{name}"), value)
        paragraph.get_or_add_pPr().append(spacing)
        return paragraph

    def _take_over_parts(self, part):
        """Headers and footers that differ from the first member; returns old -> new relationship id."""
        mapped = {}
        for key, relation in part.rels.items():
            if relation.reltype not in (RT.HEADER, RT.FOOTER):
                continue
            blob = relation.target_part.blob
            if blob == self.first_parts.get(key):
                continue
            kind = "header" if relation.reltype == RT.HEADER else "footer"
            added = self._add_part(kind, relation.reltype, relation.target_part.content_type, blob)
            original = self.part.rels[key].target_part
            for inner_key, inner in original.rels.items():
                added.target_part.load_rel(inner.reltype, inner._target, inner_key, inner.is_external)
            mapped[key] = added.rId
        return mapped

    def _restart_lists(self, source):
        """Numbered lists count from the start for every member."""
        self._name_style_lists(source)
        used = {element.get(qn("w:val")) for element in source.iter(qn("w:numId"))} - {"0", None}
        if not used:
            return
        numbering = self.part.numbering_part.element
        mapped = {}
        for number in used:
            original = next((n for n in numbering.findall(qn("w:num")) if n.get(qn("w:numId")) == number), None)
            if original is None:
                continue
            copy = deepcopy(original)
            new_id = str(max(int(n.get(qn("w:numId"))) for n in numbering.findall(qn("w:num"))) + 1)
            copy.set(qn("w:numId"), new_id)
            for level in range(9):
                self._start_level(copy, level, self._level_start(numbering, original, level))
            numbering.findall(qn("w:num"))[-1].addnext(copy)
            mapped[number] = new_id
        for element in source.iter(qn("w:numId")):
            element.set(qn("w:val"), mapped.get(element.get(qn("w:val")), element.get(qn("w:val"))))

    def _name_style_lists(self, source):
        """Write the list of a paragraph style ("Listennummer") into the paragraph, so it can restart."""
        if self.style_lists is None:
            self.style_lists = self._lists_of_styles()
        for paragraph in source.iter(qn("w:p")):
            if paragraph.pPr is None or paragraph.pPr.numPr is not None or paragraph.pPr.style is None:
                continue
            settings = self.style_lists.get(paragraph.pPr.style)
            if settings is not None:
                paragraph.pPr._insert_numPr(deepcopy(settings))

    def _lists_of_styles(self):
        styles = {style.get(qn("w:styleId")): style for style in self.document.styles.element.findall(qn("w:style"))}
        lists = {}
        for name, style in styles.items():
            seen = set()
            while style is not None and style.get(qn("w:styleId")) not in seen:
                seen.add(style.get(qn("w:styleId")))
                settings = style.find(f"{qn('w:pPr')}/{qn('w:numPr')}")
                if settings is not None and settings.find(qn("w:numId")) is not None:
                    lists[name] = settings
                    break
                base = style.find(qn("w:basedOn"))
                style = styles.get(base.get(qn("w:val"))) if base is not None else None
        return lists

    @staticmethod
    def _level_start(numbering, number, level):
        abstract_id = number.find(qn("w:abstractNumId")).get(qn("w:val"))
        for abstract in numbering.findall(qn("w:abstractNum")):
            if abstract.get(qn("w:abstractNumId")) != abstract_id:
                continue
            for definition in abstract.findall(qn("w:lvl")):
                start = definition.find(qn("w:start"))
                if definition.get(qn("w:ilvl")) == str(level) and start is not None:
                    return start.get(qn("w:val"))
        return "1"

    @staticmethod
    def _start_level(number, level, start):
        for existing in number.findall(qn("w:lvlOverride")):
            if existing.get(qn("w:ilvl")) == str(level):
                if existing.find(qn("w:startOverride")) is not None or existing.find(qn("w:lvl")) is not None:
                    return
                number.remove(existing)
        override = OxmlElement("w:lvlOverride")
        override.set(qn("w:ilvl"), str(level))
        begin = OxmlElement("w:startOverride")
        begin.set(qn("w:val"), start)
        override.append(begin)
        number.append(override)

    def _number_shapes(self, body):
        for element in body.iter(qn("wp:docPr")):
            self.shape_id += 1
            element.set("id", str(self.shape_id))

    def _drop_attached_template(self):
        """A linked .dotx would be loaded when the recipient opens the file."""
        settings = self.document.settings.element
        for element in settings.findall(qn("w:attachedTemplate")):
            settings.remove(element)
        part = self.part.part_related_by(RT.SETTINGS)
        for key, relation in list(part.rels.items()):
            if relation.reltype.endswith("/attachedTemplate"):
                part.rels.pop(key)
