"""The contents slide: one row per chapter, one small frame per slide in it."""

from __future__ import annotations

import re
import sys
from dataclasses import replace
from pathlib import Path
from xml.sax.saxutils import escape

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.deck_info import Chapter, Deck, title_shape  # noqa: E402
from md2pdfLib.presentation.pptx.drawing import ComponentError  # noqa: E402
from md2pdfLib.presentation.pptx.geometry import (  # noqa: E402
    EMU_PER_POINT,
    RIGHT,
    Box,
    across,
    down,
)
from md2pdfLib.presentation.pptx.package import relate  # noqa: E402
from md2pdfLib.presentation.pptx.paths import freeform  # noqa: E402
from md2pdfLib.presentation.pptx.pptx_common import DeckParts  # noqa: E402
from md2pdfLib.presentation.pptx.slide_xml import (  # noqa: E402
    place,
    recolor,
    refill,
    replace_shapes,
    set_background,
)
from md2pdfLib.presentation.pptx.tones import TONES, fill  # noqa: E402
from md2pdfLib.presentation.pptx.typeset import Style, largest, measure, text_at  # noqa: E402

TITLE_SIZE = 4400
FIRST_ROW, LAST_ROW, PITCH_MAX = 0.273, 0.91, 0.12
NUMBER_X, NAME_X = 0.06, 0.101
NAME_MAX, NAME_MIN = 1900, 1400
FRAMES_X, FRAMES_END = 0.6625, 0.885
FRAME_CX, FRAME_CY, FRAME_PITCH = 0.0219, 0.0222, 0.0256
_LINK_RE = re.compile(r'action="ppaction://hlinksldjump"')


def is_contents(xml: str, chapters: tuple[Chapter, ...]) -> bool:
    """Whether pandoc wrote this slide for ``--toc``: every chapter is a link to a slide."""
    return bool(chapters) and len(_LINK_RE.findall(xml)) >= len(chapters)


def _frames(chapter: Chapter, baseline: int) -> list[str]:
    """The chapter's slides as small frames, the section slide in white."""
    tone = TONES["deep"]
    pitch = min(FRAME_PITCH, (FRAMES_END - FRAMES_X) / chapter.slides)
    cx, cy = across(pitch * FRAME_CX / FRAME_PITCH), down(FRAME_CY)
    x, y = across(FRAMES_X), baseline - cy - down(0.004)
    first = freeform("Section slide", Box(x, y, cx, cy), "M0 0H1V1H0Z", (1, 1), fill(tone.title))
    count = chapter.slides - 1
    if not count:
        return [first]
    step = across(pitch)
    data = "".join(f"M{n * step} 0h{cx}v{cy}h-{cx}Z" for n in range(count))
    width = (count - 1) * step + cx
    row = Box(x + step, y, width, cy)
    return [first, freeform(f"{count} slides", row, data, (width, cy), fill(tone.figure))]


def _name(chapter: Chapter, baseline: int, style: Style, parts: DeckParts, slide: str) -> str:
    """The chapter's name; the whole shape is the link, so the text gets no underline."""
    rel_id = relate(parts, slide, "slide", f"slide{chapter.start}.xml")
    jump = f'<a:hlinkClick r:id="{rel_id}" action="ppaction://hlinksldjump"/>'
    text = text_at(f"Chapter {chapter.number}", across(NAME_X), baseline, chapter.title, style)
    return re.sub(r"(<p:cNvPr\b[^>]*?)/>", rf"\1>{jump}</p:cNvPr>", text, count=1)


def draw_contents(xml: str, parts: DeckParts, slide: str, deck: Deck) -> str:
    """The contents slide *xml*, drawn from the deck's chapters."""
    title = title_shape(xml)
    if title is None:
        raise ComponentError("the contents slide has no title")
    tone, chapters = TONES["deep"], deck.chapters
    pitch = min(PITCH_MAX, (LAST_ROW - FIRST_ROW) / max(1, len(chapters) - 1))
    room = across(FRAMES_X - NAME_X - 0.02)
    style = Style(NAME_MAX, tone.title, bold=True)
    size = largest(
        NAME_MAX,
        NAME_MIN,
        lambda s: all(measure(chapter.title, style.at(s)) <= room for chapter in chapters),
    )
    if size is None:
        longest = max(chapters, key=lambda chapter: len(chapter.title)).title
        raise ComponentError(f"the chapter name '{longest}' is too long for the contents slide")
    # Rows closer than a line would print over each other.
    row = round(down(pitch) / EMU_PER_POINT / 1.12 * 100)
    if row < NAME_MIN:
        raise ComponentError(f"the contents slide has no room for {len(chapters)} sections")
    style = style.at(min(size, row))
    head = Style(TITLE_SIZE, tone.title, bold=True, pitch=1.1)
    name = deck.meta.get("toc-title", "Contents")
    run = f'<a:r><a:rPr lang="en-US" sz="{TITLE_SIZE}"/><a:t>{escape(name)}</a:t></a:r>'
    placed = place(
        refill(title, f"<a:bodyPr/><a:lstStyle/><a:p>{recolor(run, tone.title)}</a:p>"),
        Box(across(0.0575), down(0.156) - head.ascent, across(0.58), round(head.line * 1.1)),
    )
    small = Style(1200, tone.muted)
    shapes = [
        placed,
        text_at("Key", across(FRAMES_X), down(0.156), "One frame is one slide", small),
    ]
    for row, chapter in enumerate(chapters):
        baseline = down(FIRST_ROW + row * pitch)
        number = replace(style, color=tone.figure)
        page = Style(min(size, 1400), tone.muted)
        shapes += [
            text_at(
                f"Number {chapter.number}", across(NUMBER_X), baseline, str(chapter.number), number
            ),
            _name(chapter, baseline, style, parts, slide),
            *_frames(chapter, baseline),
            text_at(f"Page {chapter.number}", RIGHT, baseline, str(chapter.start), page, align="r"),
        ]
    return set_background(replace_shapes(xml, shapes), tone)
