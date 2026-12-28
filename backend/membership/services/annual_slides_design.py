"""Look of the annual report slides: theme from the brand colour, slide layouts and building blocks.

The slides use the elements of the application (cool ground, white cards with a fine border, logo)
and of the project website (small heading above the title, line art, large circles).

Everything refers to the colours and fonts of the theme, so the finished file can be restyled in
PowerPoint in one place. Charts stay native and editable.
"""

import colorsys
from io import BytesIO
from pathlib import Path

from lxml import etree
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_TICK_LABEL_POSITION, XL_TICK_MARK
from pptx.enum.dml import MSO_THEME_COLOR
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.opc.constants import RELATIONSHIP_TYPE
from pptx.oxml import parse_xml
from pptx.oxml.ns import nsdecls, qn
from pptx.util import Inches, Pt

from jf_manager_backend.branding import contrast
from membership.services.annual_slides_graphics import LOGO, illustration

WIDTH, HEIGHT, MARGIN = 13.333, 7.5, 0.7
# Area below the title, and the space between two cards.
TOP, CONTENT_HEIGHT, GAP = 1.8, 4.85, 0.25
CORNER = 0.16
FONT = "Calibri"

INK = MSO_THEME_COLOR.TEXT_1
WHITE = MSO_THEME_COLOR.BACKGROUND_1
DEEP = MSO_THEME_COLOR.TEXT_2
BRAND = MSO_THEME_COLOR.ACCENT_1
SOFT = MSO_THEME_COLOR.ACCENT_2
GREY = MSO_THEME_COLOR.ACCENT_3
MUTED = MSO_THEME_COLOR.ACCENT_4

TITLE_LAYOUT, CONTENT_LAYOUT, PHOTO_LAYOUT, OUTLOOK_LAYOUT, CLOSING_LAYOUT = range(5)
# Placeholder numbers of the layouts; the title is always 0.
SUBTITLE, KICKER = 10, 11
PHOTOS, CAPTIONS, NOTES = (20, 21, 22), (30, 31, 32), (40, 41, 42)


# ── Theme ───────────────────────────────────────────────────────────────────
def _mix(color, other, share):
    """``share`` of ``other`` in ``color``."""
    pairs = ((int(color[i : i + 2], 16), int(other[i : i + 2], 16)) for i in (1, 3, 5))
    return "#" + "".join(f"{round(a + (b - a) * share):02x}" for a, b in pairs)


def _with_lightness(color, limit):
    red, green, blue = (int(color[i : i + 2], 16) / 255 for i in (1, 3, 5))
    hue, lightness, saturation = colorsys.rgb_to_hls(red, green, blue)
    channels = colorsys.hls_to_rgb(hue, min(lightness, limit), min(saturation, 0.75))
    return "#" + "".join(f"{round(channel * 255):02x}" for channel in channels)


def palette(brand):
    """Theme colours from one brand colour; white text stays readable on accent1 and dk2."""
    strong = brand
    while contrast(strong, "#ffffff") < 4.5:
        strong = _mix(strong, "#000000", 0.08)
    return {
        # Neutral colours as in the application (frontend/src/theme/palette.ts).
        "dk1": "#172033",
        "lt1": "#ffffff",
        "dk2": _with_lightness(brand, 0.17),
        "lt2": "#f5f7fa",
        "accent1": strong,
        "accent2": _mix(strong, "#ffffff", 0.62),
        "accent3": "#a3adbb",
        "accent4": "#4b5565",
        "accent5": _mix(strong, "#ffffff", 0.88),
        "accent6": _mix(strong, "#ffffff", 0.35),
        "hlink": strong,
        "folHlink": "#4b5565",
    }


def _apply_theme(presentation, colors):
    part = presentation.slide_master.part.part_related_by(RELATIONSHIP_TYPE.THEME)
    theme = etree.fromstring(part.blob)
    theme.set("name", "Jahresbericht")
    scheme = theme.find(f".//{qn('a:clrScheme')}")
    scheme.set("name", "Jahresbericht")
    for name, value in colors.items():
        slot = scheme.find(qn(f"a:{name}"))
        for child in list(slot):
            slot.remove(child)
        etree.SubElement(slot, qn("a:srgbClr")).set("val", value[1:].upper())
    for kind in ("a:majorFont", "a:minorFont"):
        theme.find(f".//{qn(kind)}").find(qn("a:latin")).set("typeface", FONT)
    part._blob = etree.tostring(theme, xml_declaration=True, encoding="UTF-8", standalone=True)


# ── Layouts ─────────────────────────────────────────────────────────────────
def _emu(*values):
    return [int(Inches(value)) for value in values]


def _placeholder(number, kind, name, box, prompt, *, size, color="tx1", bold=False, anchor="t", caps=False):
    x, y, cx, cy = _emu(*box)
    # Without the flag PowerPoint shows its own "click to add text" instead of our hint.
    index = "" if number == 0 else f' idx="{number}" hasCustomPrompt="1"'
    fill = '<a:solidFill><a:schemeClr val="accent5"/></a:solidFill>' if kind == "pic" else ""
    shape = "roundRect" if kind == "pic" else "rect"
    adjust = '<a:gd name="adj" fmla="val 5000"/>' if kind == "pic" else ""
    return parse_xml(
        f"""<p:sp {nsdecls("p", "a")}><p:nvSpPr><p:cNvPr id="{number + 2}" name="{name}"/>
        <p:cNvSpPr><a:spLocks noGrp="1"/></p:cNvSpPr><p:nvPr><p:ph type="{kind}"{index}/></p:nvPr></p:nvSpPr>
        <p:spPr><a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>
        <a:prstGeom prst="{shape}"><a:avLst>{adjust}</a:avLst></a:prstGeom>{fill}</p:spPr>
        <p:txBody><a:bodyPr lIns="0" tIns="0" rIns="0" bIns="0" anchor="{anchor}"><a:normAutofit/></a:bodyPr>
        <a:lstStyle><a:lvl1pPr marL="0" indent="0" algn="l"><a:lnSpc><a:spcPct val="95000"/></a:lnSpc>
        <a:spcBef><a:spcPts val="0"/></a:spcBef><a:spcAft><a:spcPts val="600"/></a:spcAft><a:buNone/>
        <a:defRPr sz="{size * 100}" b="{int(bold)}"{' cap="all" spc="150"' if caps else ""}><a:solidFill><a:schemeClr val="{color}"/></a:solidFill></a:defRPr>
        </a:lvl1pPr></a:lstStyle><a:p><a:r><a:rPr lang="de-DE"/><a:t>{prompt}</a:t></a:r></a:p></p:txBody></p:sp>"""
    )


def _layout_text(layout, box, text, color, align=PP_ALIGN.LEFT, *, size=11, bold=False, middle=False, slidenum=False):
    """Fixed text of a layout; python-pptx offers shapes on slides only."""
    x, y, cx, cy = _emu(*box)
    side = "r" if align == PP_ALIGN.RIGHT else "l"
    run = f"<a:rPr lang='de-DE' sz='{size * 100}' b='{int(bold)}'><a:solidFill><a:schemeClr val='{color}'/></a:solidFill></a:rPr>"
    shape = parse_xml(
        f"""<p:sp {nsdecls("p", "a")}><p:nvSpPr><p:cNvPr id="{90 + slidenum}" name="{"Foliennummer" if slidenum else "Text"}"/>
        <p:cNvSpPr txBox="1"/><p:nvPr userDrawn="1"/></p:nvSpPr><p:spPr><a:xfrm><a:off x="{x}" y="{y}"/>
        <a:ext cx="{cx}" cy="{cy}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/></p:spPr>
        <p:txBody><a:bodyPr lIns="0" tIns="0" rIns="0" bIns="0" wrap="square" anchor="{"ctr" if middle else "t"}"/><a:lstStyle/>
        <a:p><a:pPr algn="{side}"/></a:p></p:txBody></p:sp>"""
    )
    paragraph = shape.find(f".//{qn('a:p')}")
    tag = "a:fld" if slidenum else "a:r"
    attributes = ' id="{B6F15528-21DE-4FAA-801E-634DDDAF4B2B}" type="slidenum"' if slidenum else ""
    element = parse_xml(f"<{tag} {nsdecls('a')}{attributes}>{run}<a:t/></{tag}>")
    element.find(qn("a:t")).text = text
    paragraph.append(element)
    layout.shapes._spTree.append(shape)


def _circle(layout, x, y, size, color):
    left, top, extent = _emu(x, y, size)
    layout.shapes._spTree.append(
        parse_xml(
            f"""<p:sp {nsdecls("p", "a")}><p:nvSpPr><p:cNvPr id="70" name="Kreis"/><p:cNvSpPr/>
            <p:nvPr userDrawn="1"/></p:nvSpPr><p:spPr><a:xfrm><a:off x="{left}" y="{top}"/>
            <a:ext cx="{extent}" cy="{extent}"/></a:xfrm><a:prstGeom prst="ellipse"><a:avLst/></a:prstGeom>
            <a:solidFill><a:schemeClr val="{color}"/></a:solidFill><a:ln><a:noFill/></a:ln></p:spPr></p:sp>"""
        )
    )


def _layout_card(layout, number, box):
    """White card behind the placeholders; on the slide itself it would lie in front of them."""
    x, y, cx, cy = _emu(*box)
    corner = round(100000 * CORNER / min(box[2], box[3]))
    layout.shapes._spTree.append(
        parse_xml(
            f"""<p:sp {nsdecls("p", "a")}><p:nvSpPr><p:cNvPr id="{60 + number}" name="Karte {number + 1}"/><p:cNvSpPr/>
            <p:nvPr userDrawn="1"/></p:nvSpPr><p:spPr><a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>
            <a:prstGeom prst="roundRect"><a:avLst><a:gd name="adj" fmla="val {corner}"/></a:avLst></a:prstGeom>
            <a:solidFill><a:schemeClr val="bg1"/></a:solidFill><a:ln w="12700"><a:solidFill><a:schemeClr val="accent3">
            <a:lumMod val="40000"/><a:lumOff val="60000"/></a:schemeClr></a:solidFill></a:ln></p:spPr></p:sp>"""
        )
    )


def _place_logo(layout, logo, box, *, right=False):
    """The logo in its proportions inside ``box``; returns the width it takes."""
    x, y, width, height = box
    image, relation = layout.part.get_or_add_image_part(BytesIO(logo))
    pixels = image.image.size
    scale = min(width / pixels[0], height / pixels[1])
    actual = (pixels[0] * scale, pixels[1] * scale)
    left, top, cx, cy = _emu(x + width - actual[0] if right else x, y + (height - actual[1]) / 2, *actual)
    layout.shapes._spTree.append(
        parse_xml(
            f"""<p:pic {nsdecls("p", "a", "r")}><p:nvPicPr><p:cNvPr id="80" name="Logo" descr="Logo der Organisation"/>
            <p:cNvPicPr><a:picLocks noChangeAspect="1"/></p:cNvPicPr><p:nvPr userDrawn="1"/></p:nvPicPr>
            <p:blipFill><a:blip r:embed="{relation}"/><a:stretch><a:fillRect/></a:stretch></p:blipFill>
            <p:spPr><a:xfrm><a:off x="{left}" y="{top}"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>
            <a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr></p:pic>"""
        )
    )
    return actual[0]


def _reset_layout(layout, name, background):
    tree = layout.shapes._spTree
    for shape in list(layout.shapes):
        tree.remove(shape._element)
    # The type of the stock layout ("two objects" …) no longer fits.
    layout._element.attrib.pop("type", None)
    content = layout._element.cSld
    content.set("name", name)
    existing = content.find(qn("p:bg"))
    if existing is not None:
        content.remove(existing)
    content.insert(
        0,
        parse_xml(
            f'<p:bg {nsdecls("p", "a")}><p:bgPr><a:solidFill><a:schemeClr val="{background}"/></a:solidFill>'
            "<a:effectLst/></p:bgPr></p:bg>"
        ),
    )
    return tree


def _kicker(box, color="accent1"):
    return _placeholder(KICKER, "body", "Thema", box, "Thema", size=14, color=color, bold=True, caps=True, anchor="b")


def column(index, count, *, left=MARGIN, width=WIDTH - 2 * MARGIN, gap=GAP):
    """Left edge and width of one of ``count`` equal columns."""
    size = (width - gap * (count - 1)) / count
    return left + index * (size + gap), size


def _build_layouts(presentation, organisation, footer, logo):
    layouts = list(presentation.slide_layouts)
    for spare in layouts[5:]:
        presentation.slide_layouts.remove(spare)

    layout = layouts[TITLE_LAYOUT]
    tree = _reset_layout(layout, "Titelfolie", "bg2")
    _circle(layout, 6.9, -0.6, 8.7, "accent5")
    taken = _place_logo(layout, logo, (MARGIN, 0.6, 2.6, 0.85))
    _layout_text(layout, (MARGIN + taken + 0.25, 0.6, 3.2, 0.85), organisation, "tx1", size=20, bold=True, middle=True)
    tree.append(_kicker((MARGIN, 2.0, 6.2, 0.65)))
    tree.append(
        _placeholder(0, "title", "Titel", (MARGIN, 2.8, 6.3, 2.1), "Titel", size=66, color="tx1", bold=True, anchor="t")
    )
    tree.append(
        _placeholder(SUBTITLE, "body", "Untertitel", (MARGIN, 5.05, 5.6, 1.1), "Untertitel", size=20, color="accent4")
    )

    for index, name in ((CONTENT_LAYOUT, "Inhalt"), (PHOTO_LAYOUT, "Fotos"), (OUTLOOK_LAYOUT, "Ausblick")):
        layout = layouts[index]
        tree = _reset_layout(layout, name, "bg2")
        tree.append(_kicker((MARGIN, 0.38, 9, 0.3)))
        box = (MARGIN, 0.72, 10.1, 0.8)
        tree.append(_placeholder(0, "title", "Titel", box, "Titel", size=36, bold=True, anchor="ctr"))
        _place_logo(layout, logo, (WIDTH - MARGIN - 1.7, 0.5, 1.7, 0.8), right=True)
        _layout_text(layout, (MARGIN, 6.95, 10, 0.25), footer, "accent4")
        _layout_text(layout, (WIDTH - MARGIN - 1.5, 6.95, 1.5, 0.25), "‹Nr.›", "accent4", PP_ALIGN.RIGHT, slidenum=True)
    tree = layouts[PHOTO_LAYOUT].shapes._spTree
    for index in range(3):
        left, width = column(index, 3)
        _layout_card(layouts[PHOTO_LAYOUT], index, (left, TOP, width, CONTENT_HEIGHT))
        photo, text = (left + 0.15, TOP + 0.15, width - 0.3, 3.3), (left + 0.3, TOP + 3.65, width - 0.6, 1.0)
        tree.append(_placeholder(PHOTOS[index], "pic", f"Foto {index + 1}", photo, "Foto einfügen", size=14))
        tree.append(_placeholder(CAPTIONS[index], "body", f"Text {index + 1}", text, "Was war besonders?", size=20))
    tree = layouts[OUTLOOK_LAYOUT].shapes._spTree
    prompts = ("Zum Beispiel Zeltlager, Wettkampf, Ausflug", "Was nehmen wir uns vor?", "Was brauchen wir dafür?")
    for index, prompt in enumerate(prompts):
        x, y, width, height = outlook_row(index)
        _layout_card(layouts[OUTLOOK_LAYOUT], index, (x, y, width, height))
        box = (x + 2.95, y + 0.2, width - 3.25, height - 0.4)
        tree.append(_placeholder(NOTES[index], "body", f"Stichpunkte {index + 1}", box, prompt, size=18, anchor="ctr"))

    layout = layouts[CLOSING_LAYOUT]
    tree = _reset_layout(layout, "Schlussfolie", "accent1")
    _circle(layout, 6.9, -0.6, 8.7, "bg1")
    tree.append(
        _placeholder(0, "title", "Titel", (MARGIN, 1.9, 5.8, 1.5), "Titel", size=80, color="bg1", bold=True, anchor="b")
    )
    tree.append(_placeholder(SUBTITLE, "body", "Text", (MARGIN, 3.7, 5.5, 2.4), "Text", size=22, color="bg1"))


def outlook_row(index):
    height = (CONTENT_HEIGHT - 2 * GAP) / 3
    return 4.9, TOP + index * (height + GAP), WIDTH - MARGIN - 4.9, height


def _fit_master(presentation):
    """The stock master is 4:3; its own placeholders only matter for slides added by hand."""
    boxes = {
        "title": (MARGIN, 0.72, 10.1, 0.8),
        "body": (MARGIN, TOP, WIDTH - 2 * MARGIN, CONTENT_HEIGHT),
    }
    for shape in list(presentation.slide_master.placeholders):
        kind = shape._element.find(f".//{qn('p:ph')}").get("type")
        if kind not in boxes:
            shape._element.getparent().remove(shape._element)
            continue
        shape.left, shape.top, shape.width, shape.height = _emu(*boxes[kind])


def new_presentation(brand, organisation, footer, logo=None):
    """``logo``: PNG or JPEG data; without one the slides carry the mark of the JF-Manager."""
    presentation = Presentation()
    presentation.slide_width, presentation.slide_height = Inches(WIDTH), Inches(HEIGHT)
    _apply_theme(presentation, palette(brand))
    _fit_master(presentation)
    _build_layouts(presentation, organisation, footer, logo or Path(LOGO).read_bytes())
    return presentation


def to_bytes(presentation):
    output = BytesIO()
    presentation.save(output)
    return output.getvalue()


# ── Building blocks ─────────────────────────────────────────────────────────
def add_illustration(slide, name, left, top, width):
    slide.shapes._spTree.append(illustration(name, left, top, width))


def _flat(shape, color, *, border=False):
    """Plain fill without the shadow that shapes get from the stock style, on request with a fine border."""
    shape.fill.solid()
    shape.fill.fore_color.theme_color = color
    if border:
        shape.line.color.theme_color = GREY
        shape.line.color.brightness = 0.6
        shape.line.width = Pt(1)
    else:
        shape.line.fill.background()
    shape._element.remove(shape._element.find(qn("p:style")))


def add_slide(presentation, layout, title, notes="", kicker=""):
    slide = presentation.slides.add_slide(presentation.slide_layouts[layout])
    slide.shapes.title.text_frame.text = title
    if kicker:
        fill(slide, KICKER, kicker)
    if notes:
        slide.notes_slide.notes_text_frame.text = notes
    return slide


def fill(slide, number, text):
    slide.placeholders[number].text_frame.text = text


def add_text(slide, box, lines, *, anchor=MSO_ANCHOR.TOP, align=PP_ALIGN.LEFT, name=None):
    """``lines``: (text, size, colour, bold) per paragraph."""
    shape = slide.shapes.add_textbox(*_emu(*box))
    if name:
        shape.name = name
    frame = shape.text_frame
    frame.word_wrap = True
    frame.vertical_anchor = anchor
    frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = 0
    for index, (text, size, color, bold) in enumerate(lines):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        paragraph.alignment = align
        paragraph.line_spacing = 0.95
        run = paragraph.add_run()
        run.text = text
        run.font.size, run.font.bold = Pt(size), bold
        run.font.color.theme_color = color
    return shape


def add_card(slide, box, color=WHITE, name="Karte"):
    card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, *_emu(*box))
    card.name = name
    # The same corner on every card, whatever its size.
    card.adjustments[0] = CORNER / min(box[2], box[3])
    _flat(card, color, border=color == WHITE)
    return card


def add_badge(slide, box, text):
    """Number in a filled circle."""
    badge = slide.shapes.add_shape(MSO_SHAPE.OVAL, *_emu(*box))
    badge.name = f"Nummer {text}"
    _flat(badge, BRAND)
    add_text(slide, box, [(text, 24, WHITE, True)], anchor=MSO_ANCHOR.MIDDLE, align=PP_ALIGN.CENTER)


def add_chart_card(slide, box, caption=""):
    """Card for a chart, with a line above it saying what is shown; returns the space for the chart."""
    x, y, width, height = box
    add_card(slide, box)
    if not caption:
        return x + 0.2, y + 0.25, width - 0.4, height - 0.4
    add_text(slide, (x + 0.35, y + 0.25, width - 0.7, 0.35), [(caption, 16, MUTED, False)], name="Beschriftung")
    return x + 0.2, y + 0.75, width - 0.4, height - 0.9


def add_figure(slide, box, value, label, hint="", *, strong=False, size=48):
    """Card with one large number, what it counts and one line of context."""
    x, y, width, height = box
    add_card(slide, box, BRAND if strong else WHITE)
    text, muted, number = (WHITE, WHITE, WHITE) if strong else (INK, MUTED, BRAND)
    lines = [(value, size, number, True), (label, 18 if not strong else 24, text, True)]
    if hint:
        lines.append((hint, 14 if not strong else 18, muted, False))
    add_text(slide, (x + 0.3, y + 0.2, width - 0.6, height - 0.4), lines, anchor=MSO_ANCHOR.MIDDLE, name=label)


# ── Charts ──────────────────────────────────────────────────────────────────
def _font(font, color=MUTED, size=14, bold=False):
    font.name = "+mn-lt"
    font.size, font.bold = Pt(size), bold
    font.color.theme_color = color


def _add_chart(slide, kind, box, categories, series, description):
    data = CategoryChartData()
    data.categories = categories
    for name, values in series:
        data.add_series(name, values)
    frame = slide.shapes.add_chart(kind, *_emu(*box), data)
    frame.name = "Diagramm"
    frame._element.nvGraphicFramePr.cNvPr.set("descr", description)
    chart = frame.chart
    chart.has_title = chart.has_legend = False
    chart.font.name = "+mn-lt"
    return chart


def _quiet_axes(chart, maximum=None):
    """Values stand on the bars, so the value axis stays out of sight."""
    chart.value_axis.visible = False
    chart.value_axis.has_major_gridlines = False
    chart.value_axis.minimum_scale = 0
    if maximum:
        chart.value_axis.maximum_scale = maximum
    axis = chart.category_axis
    axis.has_major_gridlines = False
    axis.major_tick_mark = XL_TICK_MARK.NONE
    axis.tick_label_position = XL_TICK_LABEL_POSITION.LOW
    axis.format.line.color.theme_color = GREY
    _font(axis.tick_labels.font)


def _labels(series, number_format, position, color=INK):
    labels = series.data_labels
    labels.show_value = True
    labels.number_format, labels.number_format_is_linked = number_format, False
    if position is not None:
        labels.position = position
    _font(labels.font, color, 16, True)


def _paint(target, color):
    target.format.fill.solid()
    target.format.fill.fore_color.theme_color = color


def add_bars(slide, box, categories, values, name, description, *, horizontal=False, number_format="0", highlight=()):
    """One series; ``highlight`` lists the bars in the full brand colour, by default all of them."""
    kind = XL_CHART_TYPE.BAR_CLUSTERED if horizontal else XL_CHART_TYPE.COLUMN_CLUSTERED
    chart = _add_chart(slide, kind, box, categories, [(name, values)], description)
    peak = max((value for value in values if value is not None), default=0)
    _quiet_axes(chart, maximum=peak * 1.15 or 1)
    plot = chart.plots[0]
    # Few horizontal bars would otherwise become thick beams.
    plot.gap_width = 130 if horizontal and len(values) <= 3 else 45
    plot.vary_by_categories = False
    series = plot.series[0]
    _paint(series, SOFT if highlight else BRAND)
    for index in highlight:
        _paint(series.points[index], BRAND)
    _labels(series, number_format, XL_LABEL_POSITION.OUTSIDE_END)
    if horizontal:
        chart.category_axis.reverse_order = True
        _font(chart.category_axis.tick_labels.font, INK, 16)
    return chart


def add_waterfall(slide, box, steps, description):
    """``steps``: (label, kind, value) with kind ``total``, ``plus`` or ``minus``; the sums must match."""
    level, base, totals, gains, losses = 0, [], [], [], []
    for _label, kind, value in steps:
        start = level
        if kind == "total":
            start, level = 0, value
        elif kind == "plus":
            level += value
        else:
            level -= value
            start = level
        base.append(start or None)
        totals.append(value if kind == "total" else None)
        gains.append(value if kind == "plus" else None)
        losses.append(value if kind == "minus" else None)
    # One person more or less is a very flat bar in a large department: too flat for a number on it.
    signs = {"total": "", "plus": "+", "minus": "−"}
    chart = _add_chart(
        slide,
        XL_CHART_TYPE.COLUMN_STACKED,
        box,
        [label if kind == "total" else f"{signs[kind]}{value} {label}" for label, kind, value in steps],
        [("Sockel", base), ("Bestand", totals), ("Zugänge", gains), ("Abgänge", losses)],
        description,
    )
    _quiet_axes(chart)
    plot = chart.plots[0]
    plot.gap_width, plot.overlap = 35, 100
    foundation, *visible = plot.series
    foundation.format.fill.background()
    for series, color in zip(visible, (BRAND, SOFT, GREY), strict=True):
        _paint(series, color)
    _labels(visible[0], "0", XL_LABEL_POSITION.CENTER, WHITE)
    return chart


def add_ring(slide, box, share, label, description):
    """One share of a whole with the percentage in the middle."""
    chart = _add_chart(
        slide,
        XL_CHART_TYPE.DOUGHNUT,
        box,
        [label, "übrige"],
        [("Anteil", (round(share, 3), round(1 - share, 3)))],
        description,
    )
    plot = chart.plots[0]
    for index, color in enumerate((BRAND, SOFT)):
        point = plot.series[0].points[index]
        _paint(point, color)
        point.format.line.color.rgb = RGBColor(255, 255, 255)
        point.format.line.width = Pt(3)
    plot._element.find(qn("c:holeSize")).set("val", "68")
    x, y, width, height = box
    add_text(
        slide,
        (x + width * 0.22, y + height * 0.25, width * 0.56, height * 0.5),
        [(f"{round(share * 100)} %", 40, BRAND, True), (label, 16, INK, False)],
        anchor=MSO_ANCHOR.MIDDLE,
        align=PP_ALIGN.CENTER,
        name="Anteil",
    )
    return chart
