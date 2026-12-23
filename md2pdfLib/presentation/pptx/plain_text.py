"""Set the text that pandoc wrote on a slide: bullets, code, a lead line, closing links."""

from __future__ import annotations

import itertools
import re
import sys
from collections.abc import Sequence
from pathlib import Path
from xml.sax.saxutils import escape, unescape

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.content import Run  # noqa: E402
from md2pdfLib.presentation.pptx.deck_info import slide_text  # noqa: E402
from md2pdfLib.presentation.pptx.drawing import ComponentError  # noqa: E402
from md2pdfLib.presentation.pptx.geometry import Box, across, points  # noqa: E402
from md2pdfLib.presentation.pptx.pptx_common import (  # noqa: E402
    ENTITIES,
    SP_RE,
    TXBODY_RE,
    sized_runs,
)
from md2pdfLib.presentation.pptx.slide_xml import flush, place, refill  # noqa: E402
from md2pdfLib.presentation.pptx.style_code import (  # noqa: E402
    CODE_BOX_NAME,
    mono_font,
    mono_run_re,
)
from md2pdfLib.presentation.pptx.tones import fill  # noqa: E402
from md2pdfLib.presentation.pptx.typeset import (  # noqa: E402
    SAFE,
    Paragraph,
    Style,
    body_properties,
    lines_of,
    settled,
    wrap,
)

# make_reference.py writes these into the master's body style.
BODY_SIZES = (1800, 1600, 1400)
BODY_PITCH = 1.28
BODY_INDENT = points(18)
BODY_SPACE = 6
BODY_MIN = 1100

LEAD_SIZE = 1600
LINK_SIZE = 1200
LINK_PITCH = 1.28
LINK_SPACE = points(9)

_CONTENT_PH_RE = re.compile(r'<p:ph\b(?![^>]*\btype=)[^>]*\bidx="\d+"')
_PLACEHOLDER_RE = re.compile(r"<p:ph\b[^>]*/>")
CAPTION_RE = re.compile(r'<p:cNvPr\b[^>]*\bname="TextBox\b')
P_RE = re.compile(r"<a:p>.*?</a:p>", re.S)
_P_PROPERTIES_RE = re.compile(r"<a:pPr\b(?:[^>\"]|\"[^\"]*\")*?(?:/>|>.*?</a:pPr>)", re.S)
_LEVEL_RE = re.compile(r'<a:pPr\b[^>]*\blvl="(\d)"')
_RUN_RE = re.compile(r"(<a:r>.*?<a:t>)(.*?)(</a:t></a:r>)|<a:br\b[^>]*/>|<a:br>.*?</a:br>", re.S)
# A run's properties, or a whole code box, whose runs keep their font.
_CODE_RUN_RE = re.compile(
    rf'<p:sp><p:nvSpPr><p:cNvPr\b[^>]*\bname="{CODE_BOX_NAME}.*?</p:sp>'
    rf"|<a:rPr\b((?:[^>\"/]|\"[^\"]*\")*)>((?:(?!</a:rPr>).)*?)</a:rPr>",
    re.S,
)


def set_inline_code(xml: str, color: str = "") -> str:
    """*xml* with its inline code in the theme font, bold and in *color*.

    The brand's monospaced font is missing on most computers that show a deck.
    """
    mono = mono_run_re(mono_font())

    def themed(match: re.Match[str]) -> str:
        attrs, inner = match.group(1), match.group(2) or ""
        if attrs is None or not mono.search(inner):
            return match.group(0)
        weight = "" if ' b="' in attrs else ' b="1"'
        paint = fill(color) if color and "<a:solidFill>" not in inner else ""
        return f"<a:rPr{attrs}{weight}>{paint}{mono.sub('', inner)}</a:rPr>"

    return _CODE_RUN_RE.sub(themed, xml)


def content_shapes(xml: str) -> list[str]:
    """The content placeholders with text, without the captions pandoc sets under pictures."""
    return [
        sp
        for sp in SP_RE.findall(xml)
        if _CONTENT_PH_RE.search(sp) and not CAPTION_RE.search(sp) and slide_text(sp).strip()
    ]


def text_runs(fragment: str) -> list[Run]:
    """The runs that pandoc wrote into *fragment*, each line break as a run of its own."""
    return [
        Run(
            slide_text(found.group(0)) or "\n",
            bold=' b="1"' in (found.group(1) or ""),
            link="link" if "<a:hlinkClick" in (found.group(1) or "") else "",
        )
        for found in _RUN_RE.finditer(fragment)
    ]


def _level(paragraph: str) -> int:
    found = _LEVEL_RE.search(paragraph)
    return int(found.group(1)) if found else 0


def _paragraph_style(paragraph: str, biggest: int, cx: int) -> tuple[Style, int]:
    """How a bullet is set when the first level has *biggest*, and how wide its lines may be."""
    level = _level(paragraph)
    style = Style(level_size(level, biggest), "", pitch=BODY_PITCH)
    # Nothing adjusts the width of a placeholder, so a line needs some reserve.
    return style, round((cx - (level + 1) * BODY_INDENT) * SAFE)


def bullets_height(paragraphs: Sequence[str], biggest: int, cx: int) -> int:
    """The height of bullets whose first level is set at *biggest*."""
    total = 0
    for paragraph in paragraphs:
        style, room = _paragraph_style(paragraph, biggest, cx)
        lines = wrap(text_runs(paragraph), style, room)
        # An unbreakable word is cut by the renderer, which the next smaller size may avoid.
        total += (len(lines) if lines else 1) * style.line + points(BODY_SPACE)
    return total


def level_size(level: int, biggest: int) -> int:
    """The size of a bullet at *level* when the first level is set at *biggest*."""
    standard = BODY_SIZES[min(level, len(BODY_SIZES) - 1)]
    return max(BODY_MIN, standard - (BODY_SIZES[0] - biggest))


def break_before_links(paragraph: str, style: Style, cx: int) -> str:
    """*paragraph* with a real break where a link starts a line: LibreOffice splits its word."""
    runs = text_runs(paragraph)
    lines = lines_of(runs, style, cx) or []
    linked = [bool(run.link) for run in runs for _ in run.text]
    breaks = {line.start - 1 for line in lines[1:] if linked[line.start]}
    at = 0

    def broken(match: re.Match[str]) -> str:
        nonlocal at
        length = len(slide_text(match.group(0)))
        inside = sorted(place - at for place in breaks if at <= place < at + length)
        at += length
        if not inside or match.group(1) is None:
            return match.group(0)
        head, text, tail = match.groups()
        words = unescape(text, ENTITIES)
        cuts = [-1, *inside, len(words)]
        parts = [words[start + 1 : end] for start, end in itertools.pairwise(cuts)]
        return "<a:br/>".join(f"{head}{escape(part)}{tail}" if part else "" for part in parts)

    return _RUN_RE.sub(broken, paragraph)


def set_bullets(sp: str, biggest: int, cx: int, *, flat: bool = False) -> str:
    """Text placeholder *sp* with its first level at *biggest*, in a box *cx* wide.

    *flat* text has no insets, as it stands at the edge of components.
    """
    body = TXBODY_RE.search(sp)
    if body is None:
        return sp

    def sized(match: re.Match[str]) -> str:
        style, room = _paragraph_style(match.group(0), biggest, cx)
        paragraph = break_before_links(match.group(0), style, room)
        return paragraph if biggest == BODY_SIZES[0] else sized_runs(paragraph, style.size)

    text = P_RE.sub(sized, body.group(2))
    return refill(sp, flush(text) if flat else text)


def pin_lead(xml: str, region: Box, gap: int) -> tuple[str, Box]:
    """Set the slide's own text *gap* above its components; return the slide and what is left."""
    leads = content_shapes(xml)
    if not leads:
        return xml, region
    if len(leads) > 1:
        raise ComponentError("text must stand before the components, not between or after them")
    body = TXBODY_RE.search(leads[0])
    if body is None:
        return xml, region
    style = Style(LEAD_SIZE, "", pitch=BODY_PITCH)
    cy = bullets_height(P_RE.findall(body.group(2)), LEAD_SIZE, region.cx)
    lead = place(set_bullets(leads[0], LEAD_SIZE, region.cx, flat=True), region._replace(cy=cy))
    used = cy + gap + (style.line - style.ascent) // 2
    return xml.replace(leads[0], lead, 1), region._replace(y=region.y + used, cy=region.cy - used)


def two_columns(xml: str, region: Box) -> str:
    """*xml* with its list in two columns of small lines, as the closing slide sets its links."""
    lists = content_shapes(xml)
    if len(lists) != 1:
        raise ComponentError("layout=closing takes a slide with one list")
    sp, body = lists[0], TXBODY_RE.search(lists[0])
    paragraphs = P_RE.findall(body.group(2)) if body else []
    columns = region.columns([1, 1], across(0.04))
    style = Style(LINK_SIZE, "", pitch=LINK_PITCH)
    heights = [
        len(wrap(text_runs(paragraph), style, columns[0].cx) or [0]) * style.line + LINK_SPACE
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

    def entry(paragraph: str) -> str:
        paragraph = break_before_links(paragraph, style, columns[0].cx)
        paragraph = _P_PROPERTIES_RE.sub("", paragraph, count=1)
        return sized_runs(paragraph.replace("<a:p>", f"<a:p>{properties}", 1), LINK_SIZE)

    def column(part: Sequence[str], box: Box) -> str:
        text = "".join(map(entry, part))
        cx = settled([Paragraph(tuple(text_runs(each)), style) for each in part], box.cx)
        body = f"{body_properties()}<a:lstStyle/>{text or '<a:p/>'}"
        return place(refill(sp, body), box._replace(cx=cx))

    parts = [paragraphs[:split], paragraphs[split:]]
    drawn = [column(part, box) for part, box in zip(parts, columns, strict=True) if part]
    # Two shapes must not claim one placeholder.
    drawn[1:] = [_PLACEHOLDER_RE.sub("", text) for text in drawn[1:]]
    return xml.replace(sp, "".join(drawn), 1)
