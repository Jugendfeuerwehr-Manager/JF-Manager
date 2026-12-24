"""The member's photo: it takes the place of a picture whose alternative text is ``{{ foto }}``.

The template picture defines position, size, frame and effects. Rendering only marks it with the
number of the member; the photo itself is put in once the copies for all members are joined.
"""

import io
import re

from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.oxml.ns import qn
from PIL import Image, ImageOps

from .placeholders import PHOTO

MARK = "jf-foto"
ALT_TEXT = re.compile(rf'(\sdescr=")\s*\{{\{{\s*{PHOTO}\s*\}}\}}\s*(?=")')
MARKED_ALT_TEXT = f"{MARK} {{{{ {PHOTO} }}}}"
MARKED = re.compile(rf"{MARK} (\d+)")
PICTURE_NEEDED = "„{{ foto }}“ steht im Alternativtext von etwas, das kein Bild ist. Bitte ein Bild einfügen."

EMU_PER_INCH = 914400
RESOLUTION = 220
MAX_PIXELS = 1200
# Without a known size: portrait format.
DEFAULT_SIZE = (3 * 360000, 4 * 360000)
# When a portrait photo is cut, keep more of the top: that is where the face is.
CENTERING = (0.5, 0.35)
IMAGE_ERRORS = (OSError, ValueError, SyntaxError, Image.DecompressionBombError)


class Photo:
    """The value of ``{{ foto }}``; true if there is a photo, so conditions work."""

    def __init__(self, number, file=None):
        self.number = number
        self.file = file

    def __bool__(self):
        return bool(self.file)

    def __str__(self):
        return str(self.number)

    def fitted(self, size):
        """The photo cut to the format of the template picture, or an empty picture."""
        try:
            return self._cut(size) if self.file else _empty_picture()
        except IMAGE_ERRORS:  # missing in the storage or damaged: like a member without a photo
            return _empty_picture()

    def _cut(self, size):
        scale = min(RESOLUTION / EMU_PER_INCH, MAX_PIXELS / max(size))
        pixels = tuple(max(1, round(length * scale)) for length in size)
        with self.file.open("rb") as stream, Image.open(stream) as image:
            # Lets JPEG decode at a smaller size right away.
            image.draft("RGB", (max(pixels) * 2, max(pixels) * 2))
            upright = ImageOps.exif_transpose(image).convert("RGB")
        output = io.BytesIO()
        ImageOps.fit(upright, pixels, centering=CENTERING).save(output, "JPEG", quality=85)
        output.seek(0)
        return output


def _empty_picture():
    """Invisible, so the layout stays the same for members without a photo."""
    output = io.BytesIO()
    Image.new("RGBA", (1, 1), (0, 0, 0, 0)).save(output, "PNG")
    output.seek(0)
    return output


def mark_photos(source):
    return ALT_TEXT.sub(lambda match: match.group(1) + MARKED_ALT_TEXT, source)


def has_unusable_mark(element):
    """Whether ``{{ foto }}`` is the alternative text of something without a picture."""
    marked = [node for node in element.iter() if ALT_TEXT.search(f' descr="{node.get("descr") or ""}"')]
    return any(not _pictures(node) for node in marked)


def insert_photos(part, element, photos, fallback_sizes=None):
    """Replace the marked pictures of one document part (body, header, footer or slide)."""
    marked = [(node, MARKED.fullmatch(node.get("descr") or "")) for node in element.iter()]
    replaced = set()
    for node, match in marked:
        if match is None:
            continue
        node.set("descr", "Foto")
        photo = photos.get(match.group(1))
        for picture in _pictures(node) if photo is not None else ():
            size = _size(node) or (fallback_sizes or {}).get(node.get("id")) or DEFAULT_SIZE
            image_part = part.package.get_or_add_image_part(photo.fitted(size))
            replaced.add(picture.get(qn("r:embed")))
            picture.set(qn("r:embed"), part.relate_to(image_part, RT.IMAGE))
            _show_whole_picture(picture)
    _drop_unused(part, element, replaced)


def _container(node):
    """The drawing around the element that carries the alternative text."""
    parent = node.getparent()
    return parent if node.tag == qn("wp:docPr") else parent.getparent()


def _pictures(node):
    if not node.tag.endswith(("}docPr", "}cNvPr")):
        return []
    return list(_container(node).iter(qn("a:blip")))


def _size(node):
    container = _container(node)
    extents = [*container.iter(qn("a:ext")), *container.iter(qn("wp:extent"))]
    sizes = [(int(extent.get("cx")), int(extent.get("cy"))) for extent in extents if extent.get("cx")]
    return next((size for size in sizes if min(size) > 0), None)


def _show_whole_picture(picture):
    """Cropping and vector or effect variants belong to the picture that was replaced."""
    picture.attrib.pop(qn("r:link"), None)
    for child in picture.findall(qn("a:extLst")):
        picture.remove(child)
    for crop in picture.getparent().findall(qn("a:srcRect")):
        picture.getparent().remove(crop)


def _drop_unused(part, element, relationship_ids):
    used = {value for node in element.iter() for value in node.attrib.values()}
    for relationship_id in relationship_ids - used - {None}:
        part.rels.pop(relationship_id)
