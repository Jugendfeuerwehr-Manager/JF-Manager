"""PowerPoint templates: every member gets a copy of all slides.

The Jinja tags are the same as in Word, including ``{%p … %}`` for a paragraph and ``{%tr … %}``
for a table row, which disappear together with the paragraph or row they stand in.
"""

import copy
import io
import re

from lxml import etree
from pptx import Presentation
from pptx.opc.constants import CONTENT_TYPE as CT
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.opc.packuri import PackURI
from pptx.oxml import parse_xml
from pptx.oxml.ns import qn
from pptx.parts.slide import SlidePart

from .engine import TAG
from .photos import PICTURE_NEEDED, has_unusable_mark, insert_photos, mark_photos

STRUCTURE = re.compile(r"\{%(p|tr)\s+(.*?)%\}", re.DOTALL)
MARKER = "jf-marker"
MARKED = re.compile(rf"<{MARKER}[^>]*>(.*?)</{MARKER}>", re.DOTALL)
QUOTES = str.maketrans({"„": '"', "“": '"', "”": '"', "‚": "'", "‘": "'", "’": "'"})
RELATIONSHIP = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
ROW_ID = "{http://schemas.microsoft.com/office/drawing/2014/main}rowId"
SECTIONS = "{http://schemas.microsoft.com/office/powerpoint/2010/main}sectionLst"

# Parts several slides may share.
SHARED = {
    RT.SLIDE_LAYOUT,
    RT.IMAGE,
    RT.HYPERLINK,
    RT.AUDIO,
    RT.VIDEO,
    RT.MEDIA,
    "http://schemas.microsoft.com/office/2007/relationships/media",
    "http://schemas.microsoft.com/office/2007/relationships/hdphoto",
}
# Belong to one slide and are not part of the result.
DROPPED = {
    RT.NOTES_SLIDE,
    RT.COMMENTS,
    "http://schemas.microsoft.com/office/2018/10/relationships/comments",
}


class PowerPointTemplate:
    def __init__(self, content):
        self.presentation = Presentation(io.BytesIO(content))
        self.slides = list(self.presentation.slides)
        self._sources = [_jinja_source(slide.element) for slide in self.slides]

    def sources(self):
        """The Jinja source of every slide."""
        return self._sources

    def problems(self):
        """What the file contains that cannot be repeated for every member."""
        if not self.slides:
            return ["Die PowerPoint-Datei enthält keine Folie."]
        problems = [
            f"Folie {number} enthält ein Diagramm, SmartArt, ein eingebettetes Objekt oder einen Link auf eine "
            "andere Folie. Bitte entfernen oder als Bild einfügen."
            for number, slide in enumerate(self.slides, start=1)
            if any(rel.reltype not in SHARED | DROPPED for rel in slide.part.rels.values())
        ]
        if any(has_unusable_mark(slide.element) for slide in self.slides):
            problems.append(PICTURE_NEEDED)
        layouts = {slide.slide_layout.part.partname: slide.slide_layout for slide in self.slides}.values()
        backgrounds = [entry.element for layout in layouts for entry in (layout, layout.slide_master)]
        if any(TAG.search(_text(p)) for element in backgrounds for p in element.iter(qn("a:p"))):
            problems.append(
                "Platzhalter im Folienmaster oder Layout werden nicht ausgefüllt. Bitte direkt auf die Folie schreiben."
            )
        return problems

    def fill(self, contexts, env, photos):
        originals = [(slide.part, source) for slide, source in zip(self.slides, self._sources, strict=True)]
        root = self.presentation.part
        slide_ids = self.presentation.element.get_or_add_sldIdLst()
        old_ids = list(slide_ids)
        number = max(int(re.search(r"\d+", str(part.partname).rsplit("/", 1)[-1]).group()) for part, _ in originals)
        for context in contexts:
            for original, source in originals:
                number += 1
                element = _render(source, context, env)
                part = SlidePart(PackURI(f"/ppt/slides/slide{number}.xml"), CT.PML_SLIDE, root.package, element)
                _copy_relationships(original, part, element)
                insert_photos(part, element, photos, _shape_sizes(part.slide))
                slide_ids.add_sldId(root.relate_to(part, RT.SLIDE))
        for old in old_ids:
            slide_ids.remove(old)
            root.drop_rel(old.rId)
        _forget_slide_references(self.presentation.element)
        output = io.BytesIO()
        self.presentation.save(output)
        return output.getvalue()


def _text(element):
    # Not itertext(): python-pptx's own ``text`` of runs and paragraphs would count it several times.
    return "".join(node.text or "" for node in element.iter(qn("a:t")))


def _jinja_source(slide):
    tree = copy.deepcopy(slide)
    for paragraph in tree.iter(qn("a:p")):
        _join_tags(paragraph)
    # Rows first: their tags stand in paragraphs, too.
    for kind, name in (("tr", "a:tr"), ("p", "a:p")):
        for element in list(tree.iter(qn(name))):
            tags = [tag for found, tag in STRUCTURE.findall(_text(element)) if found == kind]
            if not tags:
                continue
            marker = etree.Element(MARKER)
            marker.text = "".join(f"{{% {tag}%}}" for tag in tags)
            element.getparent().replace(element, marker)
    source = MARKED.sub(r"\1", etree.tostring(tree, encoding="unicode"))
    return mark_photos(TAG.sub(lambda match: _unescape(match.group(0)).translate(QUOTES), source))


def _shape_sizes(slide):
    """By shape id; pictures in a placeholder take their size from the layout."""
    return {str(shape.shape_id): (shape.width, shape.height) for shape in slide.shapes if shape.width and shape.height}


def _unescape(tag):
    return tag.replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&")


def _join_tags(paragraph):
    """PowerPoint splits text into runs at will; a tag belongs to the run it starts in."""
    nodes = list(paragraph.iter(qn("a:t")))
    text = "".join(node.text or "" for node in nodes)
    owners = [index for index, node in enumerate(nodes) for _ in node.text or ""]
    split = False
    for match in TAG.finditer(text):
        start, end = match.span()
        if owners[start] == owners[end - 1]:
            continue
        owners[start:end] = [owners[start]] * (end - start)
        split = True
    if not split:
        return
    for index, node in enumerate(nodes):
        node.text = "".join(char for char, owner in zip(text, owners, strict=True) if owner == index)


def _render(source, context, env):
    element = parse_xml(env.from_string(source).render(context).encode())
    for node in list(element.iter(qn("a:t"))):
        if "\n" in (node.text or ""):
            _break_lines(node)
    for name in ("p:txBody", "a:txBody"):
        for body in element.iter(qn(name)):
            # A text body needs a paragraph, even if a condition removed all of them.
            if body.find(qn("a:p")) is None:
                etree.SubElement(body, qn("a:p"))
    for number, row_id in enumerate(element.iter(ROW_ID), start=10000):
        row_id.set("val", str(number))
    return element


def _break_lines(node):
    run = node.getparent()
    if run.tag != qn("a:r"):
        node.text = node.text.replace("\n", " ")
        return
    first, *others = node.text.split("\n")
    node.text = first
    previous = run
    for line in others:
        line_break = etree.Element(qn("a:br"))
        properties = run.find(qn("a:rPr"))
        if properties is not None:
            line_break.append(copy.deepcopy(properties))
        following = copy.deepcopy(run)
        following.find(qn("a:t")).text = line
        previous.addnext(line_break)
        line_break.addnext(following)
        previous = following


def _copy_relationships(original, part, element):
    ids = {}
    for old_id, rel in original.rels.items():
        if rel.reltype in DROPPED:
            continue
        target = rel.target_ref if rel.is_external else rel.target_part
        ids[old_id] = part.relate_to(target, rel.reltype, is_external=rel.is_external)
    for node in element.iter():
        for name, value in node.attrib.items():
            if name.startswith(RELATIONSHIP) and value in ids:
                node.set(name, ids[value])


def _forget_slide_references(presentation):
    """Sections and custom shows list the original slides; PowerPoint would want to repair the file."""
    for sections in list(presentation.iter(SECTIONS)):
        extension = sections.getparent()
        extension.getparent().remove(extension)
    for shows in presentation.findall(qn("p:custShowLst")):
        presentation.remove(shows)
