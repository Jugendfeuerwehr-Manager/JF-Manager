"""Line art of the project website as native PowerPoint shapes, and the logo.

The SVG files in ``slide_graphics`` are copies from the website repository (``src/illustrations``).
Turned into shapes with theme colours they follow the colour scheme of the organisation, stay sharp
and can be moved, recoloured or taken apart in PowerPoint. Only what those files use is supported:
absolute M, C, L and Z, circles and rounded rectangles.
"""

import re
from io import BytesIO
from pathlib import Path

from lxml import etree
from PIL import Image
from pptx.oxml import parse_xml
from pptx.oxml.ns import nsdecls
from pptx.util import Inches

from jf_manager_backend.upload_safety import validate_upload

FOLDER = Path(__file__).parent / "slide_graphics"
LOGO = FOLDER / "logo.png"
FRAME_WIDTH, FRAME_HEIGHT = 480, 360
SVG = "{http://www.w3.org/2000/svg}"

# Colours of the website → theme colours: its orange becomes the brand colour, its blue a dark shade.
_LIGHTER = '<a:lumMod val="40000"/><a:lumOff val="60000"/>'
COLORS = {
    "#0f2238": '<a:schemeClr val="tx1"/>',
    "#e57a00": '<a:schemeClr val="accent1"/>',
    "#0b4ea2": '<a:schemeClr val="tx2"/>',
    "#e6eef9": '<a:schemeClr val="accent5"/>',
    "#fdeedc": f'<a:schemeClr val="accent2">{_LIGHTER}</a:schemeClr>',
    "#e2f0e6": '<a:schemeClr val="bg2"/>',
    "#fff": '<a:schemeClr val="bg1"/>',
}


def clean_logo(upload):
    """The uploaded logo, redrawn as a PNG of sensible size; transparency stays."""
    validate_upload(upload, image_only=True)
    with Image.open(upload) as image:
        image = image.convert("RGBA")
        image.thumbnail((1000, 1000))
        output = BytesIO()
        image.save(output, "PNG")
    return output.getvalue()


def _paint(value):
    return "<a:noFill/>" if value == "none" else f"<a:solidFill>{COLORS[value.lower()]}</a:solidFill>"


def _path(commands):
    """SVG path data in the units of the drawing, one tenth each."""
    parts, tokens = [], re.findall(r"[A-Za-z]|-?\d+(?:\.\d+)?", commands)
    command, position = None, 0
    names = {"M": ("moveTo", 1), "L": ("lnTo", 1), "C": ("cubicBezTo", 3)}
    while position < len(tokens):
        if tokens[position].isalpha():
            command = tokens[position]
            position += 1
        if command == "Z":
            parts.append("<a:close/>")
            continue
        name, count = names[command]
        numbers = [round(float(token) * 10) for token in tokens[position : position + 2 * count]]
        position += 2 * count
        points = "".join(f'<a:pt x="{x}" y="{y}"/>' for x, y in zip(numbers[::2], numbers[1::2], strict=True))
        parts.append(f"<a:{name}>{points}</a:{name}>")
    return "".join(parts)


def _geometry(element, fill):
    """Position in drawing units and the geometry of one SVG element."""
    number = {key: float(value) for key, value in element.attrib.items() if re.fullmatch(r"-?[\d.]+", value)}
    if element.tag == f"{SVG}circle":
        radius = number["r"]
        box = (number["cx"] - radius, number["cy"] - radius, 2 * radius, 2 * radius)
        return box, '<a:prstGeom prst="ellipse"><a:avLst/></a:prstGeom>'
    if element.tag == f"{SVG}rect":
        width, height = number["width"], number["height"]
        corner = min(50000, round(100000 * number.get("rx", 0) / min(width, height)))
        adjust = f'<a:avLst><a:gd name="adj" fmla="val {corner}"/></a:avLst>'
        return (number["x"], number["y"], width, height), f'<a:prstGeom prst="roundRect">{adjust}</a:prstGeom>'
    # A line without area would otherwise be filled between its ends.
    open_line = ' fill="none"' if fill == "none" else ""
    return (
        (0, 0, FRAME_WIDTH, FRAME_HEIGHT),
        "<a:custGeom><a:avLst/><a:gdLst/><a:ahLst/><a:cxnLst/>"
        '<a:rect l="0" t="0" r="r" b="b"/><a:pathLst>'
        f'<a:path w="{FRAME_WIDTH * 10}" h="{FRAME_HEIGHT * 10}"{open_line}>{_path(element.get("d"))}</a:path>'
        "</a:pathLst></a:custGeom>",
    )


def illustration(name, left, top, width, first_id=200):
    """Group shape of one drawing, ``width`` inches wide (4:3), for the shape tree of a slide or layout."""
    root = etree.parse(FOLDER / f"{name}.svg").getroot()
    drawing = root.find(f"{SVG}g")
    scale = Inches(width) / FRAME_WIDTH
    x, y, cx, cy = Inches(left), Inches(top), Inches(width), round(FRAME_HEIGHT * scale)
    frame = (
        f'<a:off x="{x}" y="{y}"/><a:ext cx="{cx}" cy="{cy}"/><a:chOff x="{x}" y="{y}"/><a:chExt cx="{cx}" cy="{cy}"/>'
    )
    shapes = []
    for number, element in enumerate(drawing, start=1):
        fill = element.get("fill", drawing.get("fill"))
        stroke = element.get("stroke", drawing.get("stroke"))
        thickness = round(float(element.get("stroke-width", drawing.get("stroke-width"))) * scale)
        (ex, ey, ew, eh), geometry = _geometry(element, fill)
        dash = '<a:prstDash val="sysDash"/>' if element.get("stroke-dasharray") else ""
        shapes.append(
            f'<p:sp><p:nvSpPr><p:cNvPr id="{first_id + number}" name="Form {number}"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>'
            f'<p:spPr><a:xfrm><a:off x="{x + round(ex * scale)}" y="{y + round(ey * scale)}"/>'
            f'<a:ext cx="{round(ew * scale)}" cy="{round(eh * scale)}"/></a:xfrm>{geometry}{_paint(fill)}'
            f'<a:ln w="{thickness}" cap="rnd">{_paint(stroke)}{dash}<a:round/></a:ln></p:spPr></p:sp>'
        )
    title = root.findtext(f"{SVG}title")
    return parse_xml(
        f'<p:grpSp {nsdecls("p", "a")}><p:nvGrpSpPr><p:cNvPr id="{first_id}" name="Zeichnung" descr="{title}"/>'
        f"<p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr><a:xfrm>{frame}</a:xfrm></p:grpSpPr>"
        f"{''.join(shapes)}</p:grpSp>"
    )
