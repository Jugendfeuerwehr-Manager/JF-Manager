import io

from django.core.files.base import ContentFile
from django.test import SimpleTestCase
from docx.oxml.ns import qn
from docx.shared import Cm
from PIL import Image

from documents.services.checking import TemplateProblem, check_template
from documents.services.generation import generate
from documents.services.photos import Photo

from .helpers import docx_bytes, pptx_bytes, read, slides_of

COLORS = {"red": (255, 0, 0), "blue": (0, 0, 255), "green": (0, 128, 0)}


def picture(color, size=(400, 400), kind="PNG"):
    output = io.BytesIO()
    Image.new("RGB", size, color).save(output, kind)
    output.seek(0)
    return output


def contexts(*colors):
    """One member per colour; None has no photo."""
    return [
        {"foto": Photo(number, ContentFile(picture(color).getvalue()) if color else None)}
        for number, color in enumerate(colors, start=1)
    ]


def word_template(where="body", alt="{{ foto }}"):
    def build(document):
        target = document if where == "body" else document.sections[0].header.paragraphs[0].add_run()
        target.add_picture(picture("green"), width=Cm(3), height=Cm(4))
        root = document.element.body if where == "body" else document.sections[0].header._element
        next(root.iter(qn("wp:docPr"))).set("descr", alt)

    return docx_bytes("Text", build=build)


def slide_template(*slides, alt="{{ foto }}"):
    def build(presentation):
        shape = presentation.slides[0].shapes.add_picture(picture("green"), 0, 0, Cm(3), Cm(4))
        shape.crop_left = 0.2
        shape._element.nvPicPr.cNvPr.set("descr", alt)

    return pptx_bytes(*(slides or ("Text",)), build=build)


def problems(content):
    try:
        check_template(content, ())
    except TemplateProblem as problem:
        return problem.messages
    return []


def look(blob):
    """Size ratio and colour of a picture."""
    with Image.open(io.BytesIO(blob)) as image:
        if image.mode == "RGBA":
            return "empty" if image.getpixel((0, 0))[3] == 0 else "visible"
        pixel = image.getpixel((image.width // 2, image.height // 2))
        name = min(COLORS, key=lambda color: sum(abs(a - b) for a, b in zip(COLORS[color], pixel, strict=True)))
        return round(image.width / image.height, 2), name


def word_photos(part):
    return [look(part.rels[blip.get(qn("r:embed"))].target_part.blob) for blip in part.element.iter(qn("a:blip"))]


def slide_photos(content):
    return [look(shape.image.blob) for slide in slides_of(content) for shape in slide.shapes if hasattr(shape, "image")]


class CheckPhotoTests(SimpleTestCase):
    def test_alternative_text_and_conditions_are_recognised(self):
        condition = "{% if foto %}mit{% else %}ohne{% endif %}"
        for content in (word_template(), word_template("header"), slide_template(), docx_bytes(condition)):
            self.assertTrue(check_template(content, ()).photo)
        self.assertTrue(check_template(slide_template(alt="{{foto}}"), ()).photo)
        self.assertFalse(check_template(docx_bytes("{{ vorname }}"), ()).photo)

    def test_photo_as_text_explains_the_alternative_text(self):
        for source in ("{{ foto }}", "{{ foto|upper }}"):
            self.assertIn("Alternativtext", problems(docx_bytes(source))[0])
            self.assertIn("Alternativtext", problems(pptx_bytes(source))[0])

    def test_alternative_text_needs_a_picture(self):
        def build(presentation):
            presentation.slides[0].shapes[0]._element.nvSpPr.cNvPr.set("descr", "{{ foto }}")

        self.assertIn("kein Bild", problems(pptx_bytes("Text", build=build))[0])


class GeneratePhotoTests(SimpleTestCase):
    def test_word_shows_every_member_their_own_photo_in_the_format_of_the_template(self):
        document = read(generate(word_template(), contexts("red", None, "blue")))
        self.assertEqual(word_photos(document.part), [(0.75, "red"), "empty", (0.75, "blue")])
        self.assertEqual([shape.width for shape in document.inline_shapes], [Cm(3)] * 3)

    def test_word_headers_have_their_own_photo(self):
        document = read(generate(word_template("header"), contexts("red", "blue")))
        photos = [word_photos(section.header.part) for section in document.sections]
        self.assertEqual(photos, [[(0.75, "red")], [(0.75, "blue")]])

    def test_slides_show_every_member_their_own_photo(self):
        content = generate(slide_template("Vorn", "Hinten"), contexts("red", None, "blue"))
        self.assertEqual(slide_photos(content), [(0.75, "red"), "empty", (0.75, "blue")])
        shapes = [shape for slide in slides_of(content) for shape in slide.shapes if hasattr(shape, "image")]
        self.assertEqual({(shape.width, shape.height, shape.crop_left) for shape in shapes}, {(Cm(3), Cm(4), 0)})
        self.assertNotIn(b"jf-foto", content)

    def test_the_template_picture_is_not_part_of_the_result(self):
        document = read(generate(word_template(), contexts("red")))
        images = [part.blob for part in document.part.package.iter_parts() if "/media/" in str(part.partname)]
        self.assertEqual([look(blob) for blob in images], [(0.75, "red")])

    def test_missing_or_damaged_files_count_as_no_photo(self):
        class Missing:
            def open(self, _mode):
                raise FileNotFoundError

        broken = [{"foto": Photo(1, Missing())}, {"foto": Photo(2, ContentFile(b"kein Bild"))}]
        self.assertEqual(slide_photos(generate(slide_template(), broken)), ["empty", "empty"])

    def test_other_pictures_stay(self):
        self.assertEqual(slide_photos(generate(slide_template(alt="Logo"), contexts("red"))), [(1.0, "green")])
