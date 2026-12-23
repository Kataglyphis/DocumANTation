"""A slide without components: text, pictures and tables that pandoc wrote, in clean columns."""

from __future__ import annotations

import re
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.context import Context  # noqa: E402
from md2pdfLib.presentation.pptx.deck_info import slide_text, title_shape  # noqa: E402
from md2pdfLib.presentation.pptx.drawing import ComponentError  # noqa: E402
from md2pdfLib.presentation.pptx.fit_titles import below_title  # noqa: E402
from md2pdfLib.presentation.pptx.geometry import RIGHT, Box, across, down, points  # noqa: E402
from md2pdfLib.presentation.pptx.plain_tables import set_table  # noqa: E402
from md2pdfLib.presentation.pptx.plain_text import (  # noqa: E402
    BODY_MIN,
    BODY_SIZES,
    P_RE,
    bullets_height,
    content_shapes,
    set_bullets,
)
from md2pdfLib.presentation.pptx.pptx_common import (  # noqa: E402
    SP_RE,
    TXBODY_RE,
    geometry_of,
    sized_runs,
)
from md2pdfLib.presentation.pptx.slide_xml import flush, place, recolor, refill  # noqa: E402
from md2pdfLib.presentation.pptx.style_code import CODE_BOX_NAME, placeholder_box  # noqa: E402
from md2pdfLib.presentation.pptx.tones import Tone  # noqa: E402
from md2pdfLib.presentation.pptx.typeset import (  # noqa: E402
    NATURAL_PITCH,
    SIZE_STEP,
    Paragraph,
    Style,
    as_runs,
    settled,
    wrap,
)

# The placeholders that hold a layout's content; every other layout has one with idx 1.
COLUMN_LAYOUTS = {"Two Content": (1, 2), "Comparison": (2, 4)}

CAPTION_SIZE = 1400
CAPTION_GAP = points(5)
BLOCK_GAP = down(0.04)
PICTURE_GAP = across(0.035)
# A picture that shares its column keeps at least this height.
PICTURE_MIN = down(0.2)

_FIGURE_RE = re.compile(
    r"(<p:pic>.*?</p:pic>|<p:graphicFrame>.*?</p:graphicFrame>)"
    r'(<p:sp><p:nvSpPr><p:cNvPr\b[^>]*\bname="TextBox\b.*?</p:sp>)?',
    re.S,
)
_WEIGHT_RE = re.compile(r'(<a:rPr\b)(?:([^>]*?) b="[01]")?')
_NOTE_RE = re.compile(r'<p:ph\b[^>]*\btype="body"')


@dataclass(frozen=True)
class Block:
    """One thing that pandoc put into a column: a text, a picture or a table."""

    xml: str
    box: Box
    caption: str = ""
    """The shape with the line under a picture or a table, "" without one."""

    @property
    def is_text(self) -> bool:
        """Whether the block is a text placeholder."""
        return self.xml.startswith("<p:sp>")

    @property
    def is_picture(self) -> bool:
        """Whether the block is a picture, whose shape stays as it is."""
        return self.xml.startswith("<p:pic>")

    @property
    def source(self) -> str:
        """What the block replaces on the slide."""
        return self.xml + self.caption


def _caption_height(block: Block, cx: int) -> int:
    """The room that the line under *block* takes, gap included."""
    if not block.caption:
        return 0
    style = Style(CAPTION_SIZE, "", pitch=NATURAL_PITCH)
    return len(wrap(slide_text(block.caption), style, cx) or [0]) * style.line + CAPTION_GAP


def _caption(block: Block, under: Box, cx: int, tone: Tone) -> str:
    """The line of *block* small and quiet, at the left edge of what it describes."""
    body = TXBODY_RE.search(block.caption)
    if body is None:
        return ""
    style = Style(CAPTION_SIZE, tone.muted, pitch=NATURAL_PITCH)
    text = _WEIGHT_RE.sub(_unbold, sized_runs(body.group(2), CAPTION_SIZE))
    text = flush(recolor(text, tone.muted)).replace(' algn="ctr"', ' algn="l"')
    wide = settled([Paragraph(as_runs(slide_text(block.caption)), style)], cx)
    cy = _caption_height(block, cx) - CAPTION_GAP
    box = Box(under.x, under.bottom + CAPTION_GAP, wide, cy)
    return place(refill(block.caption, text), box)


def _unbold(match: re.Match[str]) -> str:
    return f'{match.group(1)}{match.group(2) or ""} b="0"'


def _moved(xml: str, box: Box) -> str:
    """Picture *xml* at *box*."""
    frame = f'<a:off x="{box.x}" y="{box.y}"/><a:ext cx="{box.cx}" cy="{box.cy}"/>'
    return re.sub(r"<a:off\b[^>]*/>\s*<a:ext\b[^>]*/>", frame, xml, count=1)


def _picture(block: Block, area: Box, cx: int, tone: Tone) -> str:
    """A picture as large as *area* allows, at its top left, and its line in *cx*."""
    scale = min(area.cx / block.box.cx, area.cy / block.box.cy)
    box = area._replace(cx=round(block.box.cx * scale), cy=round(block.box.cy * scale))
    return _moved(block.xml, box) + _caption(block, box, cx, tone)


def _beside(pair: Sequence[Block], columns: Sequence[Box], tone: Tone) -> list[str]:
    """Two pictures at one height, so that their lines stand on one baseline too."""
    left, right = columns
    ratios = [block.box.cx / block.box.cy for block in pair]
    under = 0
    for _ in range(3):
        cy = min(left.cy - under, (RIGHT - left.x - PICTURE_GAP) / sum(ratios))
        first, second = (round(cy * ratio) for ratio in ratios)
        x = max(right.x, left.x + first + PICTURE_GAP)
        x = min(x, RIGHT - second)
        widths = x - left.x - PICTURE_GAP, RIGHT - x
        # A narrower column may need one more line, which costs the pictures some height.
        needed = max(_caption_height(*each) for each in zip(pair, widths, strict=True))
        if needed <= under:
            break
        under = needed
    boxes = Box(left.x, left.y, first, round(cy)), Box(x, left.y, second, round(cy))
    return [
        _moved(block.xml, box) + _caption(block, box, cx, tone)
        for block, box, cx in zip(pair, boxes, widths, strict=True)
    ]


def _text_heights(blocks: Sequence[Block], cx: int, biggest: int) -> list[int]:
    """The height of every text among *blocks*, 0 for the others."""
    return [
        bullets_height(P_RE.findall(block.xml), biggest, cx) if block.is_text else 0
        for block in blocks
    ]


def _packed(blocks: Sequence[Block], column: Box, tone: Tone, biggest: int) -> list[str]:
    """*blocks* below each other in *column*, its text at *biggest*."""
    texts = _text_heights(blocks, column.cx, biggest)
    captions = [_caption_height(block, column.cx) for block in blocks]
    free = column.cy - sum(texts) - sum(captions) - BLOCK_GAP * (len(blocks) - 1)
    others = sum(1 for block in blocks if not block.is_text)
    if free < sum(PICTURE_MIN for block in blocks if block.is_picture):
        raise ComponentError(f"the text does not fit at {BODY_MIN / 100:g} pt; split the slide")
    out, y = [], column.y
    for block, text, caption in zip(blocks, texts, captions, strict=True):
        area = column._replace(y=y, cy=text or free // max(1, others))
        if block.is_text:
            out.append(place(set_bullets(block.xml, biggest, area.cx), area))
        elif block.is_picture:
            out.append(_picture(block, area, column.cx, tone))
        else:
            table, cy = set_table(block.xml, area, tone)
            # What the table leaves goes to the figures after it.
            free, others, area = free - cy, others - 1, area._replace(cy=cy)
            out.append(table + _caption(block, area, column.cx, tone))
        y += area.cy + caption + BLOCK_GAP
    return out


def _pack(blocks: Sequence[Block], column: Box, tone: Tone) -> list[str]:
    """*blocks* in *column* with the largest text that lets all of them fit."""
    for biggest in range(BODY_SIZES[0], BODY_MIN, -SIZE_STEP):
        try:
            return _packed(blocks, column, tone, biggest)
        except ComponentError:
            continue
    return _packed(blocks, column, tone, BODY_MIN)


def _blocks(xml: str, context: Context) -> list[Block]:
    """What pandoc wrote between the title and the foot, in reading order."""
    layout, master = context.parts.layout(context.slide), context.parts.master()
    found = [
        (match.start(), Block(match.group(1), Box(*frame), match.group(2) or ""))
        for match in _FIGURE_RE.finditer(xml)
        if (frame := geometry_of(match.group(1)))
    ]
    found += [
        (xml.index(sp), Block(sp, Box(*frame)))
        for sp in content_shapes(xml)
        if (frame := placeholder_box(sp, layout, master))
    ]
    return [block for _, block in sorted(found, key=lambda pair: pair[0])]


def _columns(xml: str, context: Context, region: Box) -> list[Box]:
    """The layout's content areas, below the title and above the source line."""
    parts, slide = context.parts, context.slide
    out = []
    for idx in COLUMN_LAYOUTS.get(parts.layout_name(slide), (1,)):
        frame = placeholder_box(f'<p:ph idx="{idx}"/>', parts.layout(slide), parts.master())
        if frame:
            box = below_title(Box(*frame), title_shape(xml))
            out.append(box._replace(cy=min(box.bottom, region.bottom) - box.y))
    return out


def _set_notes(xml: str, context: Context) -> str:
    """The heads and notes beside the content, moved down with it and set to fit."""
    layout, master = context.parts.layout(context.slide), context.parts.master()
    for sp in SP_RE.findall(xml):
        frame = placeholder_box(sp, layout, master) if _NOTE_RE.search(sp) else None
        if frame is None or not slide_text(sp).strip():
            continue
        box = below_title(Box(*frame), title_shape(xml))
        cx, paragraphs = box.cx, P_RE.findall(sp)
        for size in range(BODY_SIZES[1], BODY_MIN - 1, -SIZE_STEP):
            if bullets_height(paragraphs, size, cx) <= box.cy:
                break
        else:
            raise ComponentError(f"'{slide_text(sp)[:40]}' does not fit beside the content")
        smaller = size < BODY_SIZES[1]
        if smaller or box != Box(*frame):
            new = place(sp, box)
            xml = xml.replace(sp, sized_runs(new, size) if smaller else new, 1)
    return xml


def set_plain_slide(xml: str, context: Context, region: Box) -> str:
    """The slide *xml* with everything on it in its column, nothing over anything else."""
    columns = _columns(xml, context, region)
    if CODE_BOX_NAME in xml or not columns:
        return xml
    xml = _set_notes(xml, context)
    blocks = _blocks(xml, context)
    held = [
        [block for block in blocks if _column_of(block, columns) == n] for n in range(len(columns))
    ]
    if len(held) > 1 and all(len(each) == 1 and each[0].is_picture for each in held):
        pair = [each[0] for each in held]
        done = [(pair, _beside(pair, columns, context.tone))]
    else:
        done = [
            (each, _pack(each, column, context.tone))
            for each, column in zip(held, columns, strict=True)
        ]
    for sources, drawn in done:
        for block, new in zip(sources, drawn, strict=True):
            xml = xml.replace(block.source, new, 1)
    return xml


def _column_of(block: Block, columns: Sequence[Box]) -> int:
    """The number of the column in which the middle of *block* lies."""
    middle = block.box.x + block.box.cx // 2
    return max(n for n, column in enumerate(columns) if n == 0 or middle >= column.x)
