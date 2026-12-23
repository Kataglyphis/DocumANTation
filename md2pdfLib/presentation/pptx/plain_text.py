"""Set the text that pandoc wrote on a slide: bullets, captions, a lead line, closing links."""

from __future__ import annotations

import re
import sys
from collections.abc import Sequence
from pathlib import Path

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.content import Run  # noqa: E402
from md2pdfLib.presentation.pptx.deck_info import slide_text  # noqa: E402
from md2pdfLib.presentation.pptx.drawing import ComponentError  # noqa: E402
from md2pdfLib.presentation.pptx.geometry import GAP, Box, across, points  # noqa: E402
from md2pdfLib.presentation.pptx.pptx_common import (  # noqa: E402
    SP_RE,
    TXBODY_RE,
    DeckParts,
    geometry_of,
    sized_runs,
)
from md2pdfLib.presentation.pptx.slide_xml import flush, place, recolor, refill  # noqa: E402
from md2pdfLib.presentation.pptx.style_code import placeholder_box  # noqa: E402
from md2pdfLib.presentation.pptx.tones import Tone  # noqa: E402
from md2pdfLib.presentation.pptx.typeset import (  # noqa: E402
    NATURAL_PITCH,
    SIZE_STEP,
    Style,
    body_properties,
    wrap,
)

# make_reference.py writes these into the master's body style.
BODY_SIZES = (1800, 1600, 1400)
BODY_PITCH = 1.28
BODY_INDENT = points(18)
BODY_SPACE = 6
BODY_MIN = 1100

LEAD_SIZE = 1600
CAPTION_SIZE = 1400
CAPTION_GAP = points(5)
# These layouts put pictures side by side.
_COLUMN_LAYOUTS = {"Two Content": '<p:ph idx="1"/>', "Comparison": '<p:ph idx="2"/>'}
LINK_SIZE = 1200
LINK_PITCH = 1.28
LINK_SPACE = points(9)

_CONTENT_PH_RE = re.compile(r'<p:ph\b(?![^>]*\btype=)[^>]*\bidx="\d+"')
_PLACEHOLDER_RE = re.compile(r"<p:ph\b[^>]*/>")
_WEIGHT_RE = re.compile(r'(<a:rPr\b)(?:([^>]*?) b="[01]")?')
_PIC_RE = re.compile(r"<p:pic>.*?</p:pic>", re.S)
_CAPTION_RE = re.compile(r'<p:cNvPr\b[^>]*\bname="TextBox\b')
_P_RE = re.compile(r"<a:p>.*?</a:p>", re.S)
_P_PROPERTIES_RE = re.compile(r"<a:pPr\b(?:[^>\"]|\"[^\"]*\")*?(?:/>|>.*?</a:pPr>)", re.S)
_LEVEL_RE = re.compile(r'<a:pPr\b[^>]*\blvl="(\d)"')
_BOLD_RE = re.compile(r"<a:r>.*?</a:r>", re.S)


def content_shapes(xml: str) -> list[str]:
    """The content placeholders with text, without the captions pandoc sets under pictures."""
    return [
        sp
        for sp in SP_RE.findall(xml)
        if _CONTENT_PH_RE.search(sp) and not _CAPTION_RE.search(sp) and slide_text(sp).strip()
    ]


def _runs(paragraph: str) -> list[Run]:
    return [Run(slide_text(run), bold=' b="1"' in run) for run in _BOLD_RE.findall(paragraph)]


def _height(paragraphs: Sequence[str], biggest: int, cx: int) -> int:
    """The height of bullets whose first level is set at *biggest*."""
    total = 0
    for paragraph in paragraphs:
        found = _LEVEL_RE.search(paragraph)
        level = int(found.group(1)) if found else 0
        size = level_size(level, biggest)
        style = Style(size, "", pitch=BODY_PITCH)
        lines = wrap(_runs(paragraph), style, cx - (level + 1) * BODY_INDENT)
        # An unbreakable word is cut by the renderer, which the next smaller size may avoid.
        total += (len(lines) if lines else 1) * style.line + points(BODY_SPACE)
    return total


def level_size(level: int, biggest: int) -> int:
    """The size of a bullet at *level* when the first level is set at *biggest*."""
    standard = BODY_SIZES[min(level, len(BODY_SIZES) - 1)]
    return max(BODY_MIN, standard - (BODY_SIZES[0] - biggest))


def fit_bullets(xml: str, layout: str, master: str) -> str:
    """*xml* with every text placeholder that overflows set smaller."""
    for sp in content_shapes(xml):
        body, frame = TXBODY_RE.search(sp), placeholder_box(sp, layout, master)
        if body is None or frame is None:
            continue
        cx, cy = frame[2:]
        paragraphs = _P_RE.findall(body.group(2))
        for biggest in range(BODY_SIZES[0], BODY_MIN - 1, -SIZE_STEP):
            if _height(paragraphs, biggest, cx) <= cy:
                break
        else:
            raise ComponentError(f"the text does not fit at {BODY_MIN / 100:g} pt; split the slide")
        if biggest == BODY_SIZES[0]:
            continue
        sized = body.group(2)
        for paragraph in paragraphs:
            found = _LEVEL_RE.search(paragraph)
            size = level_size(int(found.group(1)) if found else 0, biggest)
            sized = sized.replace(paragraph, sized_runs(paragraph, size), 1)
        xml = xml.replace(sp, refill(sp, sized), 1)
    return xml


def top_align_pictures(xml: str, top: int) -> str:
    """*xml* with the pictures of its columns starting at *top*, not each in its own middle."""

    def moved(match: re.Match[str]) -> str:
        return re.sub(r'(<a:off\s+x="-?\d+"\s+y=)"-?\d+"', rf'\1"{top}"', match.group(0), count=1)

    return _PIC_RE.sub(moved, xml)


def _unbold(match: re.Match[str]) -> str:
    return f'{match.group(1)}{match.group(2) or ""} b="0"'


def quiet_captions(xml: str, tone: Tone) -> str:
    """*xml* with the lines under its pictures small, muted and close to them."""
    pictures = [Box(*found) for found in map(geometry_of, _PIC_RE.findall(xml)) if found]
    style = Style(CAPTION_SIZE, tone.muted, pitch=NATURAL_PITCH)
    for sp in SP_RE.findall(xml):
        body = TXBODY_RE.search(sp) if _CAPTION_RE.search(sp) else None
        frame = geometry_of(sp)
        if body is None or frame is None:
            continue
        box = Box(*frame)
        above = [p for p in pictures if p.x < box.right and p.right > box.x and p.y < box.y]
        y = max((picture.bottom for picture in above), default=box.y) + CAPTION_GAP
        cy = len(wrap(slide_text(sp), style, box.cx) or [0]) * style.line
        text = _WEIGHT_RE.sub(_unbold, sized_runs(body.group(2), CAPTION_SIZE))
        text = flush(recolor(text, tone.muted))
        xml = xml.replace(sp, place(refill(sp, text), box._replace(y=y, cy=cy)), 1)
    return xml


def pin_lead(xml: str, region: Box) -> tuple[str, Box]:
    """Set the slide's own text above its components; return the slide and what is left."""
    leads = content_shapes(xml)
    if not leads:
        return xml, region
    if len(leads) > 1:
        raise ComponentError("text must stand before the components, not between or after them")
    body = TXBODY_RE.search(leads[0])
    if body is None:
        return xml, region
    style = Style(LEAD_SIZE, "", pitch=BODY_PITCH)
    cy = _height(_P_RE.findall(body.group(2)), LEAD_SIZE, region.cx)
    text = flush(sized_runs(body.group(2), LEAD_SIZE))
    lead = place(refill(leads[0], text), region._replace(cy=cy))
    used = cy + GAP + (style.line - style.ascent) // 2
    return xml.replace(leads[0], lead, 1), region._replace(y=region.y + used, cy=region.cy - used)


def two_columns(xml: str, region: Box) -> str:
    """*xml* with its list in two columns of small lines, as the closing slide sets its links."""
    lists = content_shapes(xml)
    if len(lists) != 1:
        raise ComponentError("layout=closing takes a slide with one list")
    sp, body = lists[0], TXBODY_RE.search(lists[0])
    paragraphs = _P_RE.findall(body.group(2)) if body else []
    columns = region.columns([1, 1], across(0.04))
    style = Style(LINK_SIZE, "", pitch=LINK_PITCH)
    heights = [
        len(wrap(_runs(paragraph), style, columns[0].cx) or [0]) * style.line + LINK_SPACE
        for paragraph in paragraphs
    ]
    # The first column takes the entry that would tip the balance.
    split = min(
        range(len(heights) + 1), key=lambda n: (abs(sum(heights[:n]) - sum(heights[n:])), -n)
    )
    if max(sum(heights[:split]), sum(heights[split:])) > region.cy:
        raise ComponentError(f"the links do not fit in two columns at {LINK_SIZE / 100:g} pt")
    properties = (
        f'<a:pPr marL="0" indent="0"><a:lnSpc><a:spcPct val="{round(LINK_PITCH / 1.2 * 100000)}"/>'
        f'</a:lnSpc><a:spcBef><a:spcPts val="0"/></a:spcBef><a:spcAft><a:spcPts val="900"/>'
        "</a:spcAft><a:buNone/></a:pPr>"
    )

    def column(part: Sequence[str], box: Box) -> str:
        text = "".join(
            sized_runs(
                _P_PROPERTIES_RE.sub("", paragraph, count=1).replace("<a:p>", f"<a:p>{properties}"),
                LINK_SIZE,
            )
            for paragraph in part
        )
        return place(refill(sp, f"{body_properties()}<a:lstStyle/>{text or '<a:p/>'}"), box)

    parts = [paragraphs[:split], paragraphs[split:]]
    drawn = [column(part, box) for part, box in zip(parts, columns, strict=True) if part]
    # Two shapes must not claim one placeholder.
    drawn[1:] = [_PLACEHOLDER_RE.sub("", text) for text in drawn[1:]]
    return xml.replace(sp, "".join(drawn), 1)


def has_code_box(xml: str) -> bool:
    """Whether style_code.py boxed code on the slide and so already placed its text."""
    return 'name="Brand Code Block' in xml


def set_plain_text(xml: str, parts: DeckParts, slide: str, tone: Tone) -> str:
    """A slide without components: its bullets fitted, its captions quiet."""
    if not has_code_box(xml):
        xml = fit_bullets(xml, parts.layout(slide), parts.master())
    if column := _COLUMN_LAYOUTS.get(parts.layout_name(slide)):
        frame = placeholder_box(column, parts.layout(slide), parts.master())
        xml = top_align_pictures(xml, frame[1]) if frame else xml
    return quiet_captions(xml, tone)
