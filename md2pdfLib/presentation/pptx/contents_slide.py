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
from md2pdfLib.presentation.pptx.package import SLIDE_JUMP, relate  # noqa: E402
from md2pdfLib.presentation.pptx.paths import freeform  # noqa: E402
from md2pdfLib.presentation.pptx.pptx_common import DeckParts  # noqa: E402
from md2pdfLib.presentation.pptx.slide_xml import (  # noqa: E402
    place,
    recolor,
    refill,
    replace_shapes,
    set_background,
)
from md2pdfLib.presentation.pptx.tones import TONES, Tone, fill  # noqa: E402
from md2pdfLib.presentation.pptx.typeset import (  # noqa: E402
    Style,
    fit,
    largest,
    measure,
    text_at,
)

TITLE_MAX, TITLE_MIN = 4400, 2200
TITLE_X, TITLE_END, TITLE_BASELINE = 0.0575, 0.6375, 0.156
FIRST_ROW, LAST_ROW, PITCH_MAX = 0.273, 0.91, 0.12
# The smallest pitch, in lines of the name, at which two rows do not touch.
ROW_LINES = 1.12
NUMBER_X, NAME_X = 0.06, 0.101
NAME_MAX, NAME_MIN = 1900, 1400
FRAMES_X, FRAMES_END = 0.6625, 0.90
FRAME_CX, FRAME_CY, FRAME_PITCH = 0.0219, 0.0222, 0.0256


def _frames(chapter: Chapter, baseline: int, pitch: float) -> list[str]:
    """The chapter's slides as small frames *pitch* apart, the section slide in white."""
    tone = TONES["deep"]
    scale = pitch / FRAME_PITCH
    cx, cy = across(scale * FRAME_CX), down(scale * FRAME_CY)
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
    jump = f'<a:hlinkClick r:id="{rel_id}" action="{SLIDE_JUMP}"/>'
    text = text_at(f"Chapter {chapter.number}", across(NAME_X), baseline, chapter.title, style)
    return re.sub(r"(<p:cNvPr\b[^>]*?)/>", rf"\1>{jump}</p:cNvPr>", text, count=1)


def _title(sp: str, name: str, tone: Tone) -> str:
    """The title placeholder with *name* on one line."""
    style = Style(TITLE_MAX, tone.title, bold=True, pitch=1.1)
    room = across(TITLE_END - TITLE_X)
    style = fit(name, style, room, smallest=TITLE_MIN)
    run = f'<a:r><a:rPr lang="en-US" sz="{style.size}"/><a:t>{escape(name)}</a:t></a:r>'
    body = f"<a:bodyPr/><a:lstStyle/><a:p>{recolor(run, tone.title)}</a:p>"
    top = down(TITLE_BASELINE) - style.ascent
    # Wider than its text may be, so no renderer breaks the line.
    return place(refill(sp, body), Box(across(TITLE_X), top, round(room * 1.03), style.line * 2))


def _name_style(chapters: tuple[Chapter, ...], pitch: int, tone: Tone) -> Style:
    """The largest style in which every name stays off the frames and off the next row."""
    style = Style(NAME_MAX, tone.title, bold=True)
    room = across(FRAMES_X - NAME_X - 0.02)

    def fits(size: int) -> bool:
        at = style.at(size)
        high = round(ROW_LINES * size / 100 * EMU_PER_POINT)
        return high <= pitch and all(measure(each.title, at) <= room for each in chapters)

    size = largest(NAME_MAX, NAME_MIN, fits)
    if size is not None:
        return style.at(size)
    if pitch < round(ROW_LINES * NAME_MIN / 100 * EMU_PER_POINT):
        raise ComponentError(
            f"the contents slide has no room for {len(chapters)} sections; join some of them"
        )
    longest = max(chapters, key=lambda chapter: measure(chapter.title, style)).title
    raise ComponentError(f"the chapter name '{longest}' is too long for the contents slide")


def draw_contents(xml: str, parts: DeckParts, slide: str, deck: Deck) -> str:
    """The contents slide *xml*, drawn from the deck's chapters."""
    title = title_shape(xml)
    if title is None:
        raise ComponentError("the contents slide has no title")
    tone, chapters = TONES["deep"], deck.chapters
    pitch = down(min(PITCH_MAX, (LAST_ROW - FIRST_ROW) / max(1, len(chapters) - 1)))
    style = _name_style(chapters, pitch, tone)
    # One pitch for all rows, so that equal chapters look equal.
    most = max(chapter.slides for chapter in chapters)
    step = min(FRAME_PITCH, (FRAMES_END - FRAMES_X) / most)
    key, small = "One frame is one slide", Style(1200, tone.muted)
    shapes = [
        _title(title, deck.meta.get("toc-title", "Contents"), tone),
        text_at("Key", across(FRAMES_X), down(TITLE_BASELINE), key, small),
    ]
    for row, chapter in enumerate(chapters):
        baseline = down(FIRST_ROW) + row * pitch
        number = replace(style, color=tone.figure)
        page = Style(min(style.size, 1400), tone.muted)
        shapes += [
            text_at(
                f"Number {chapter.number}", across(NUMBER_X), baseline, str(chapter.number), number
            ),
            _name(chapter, baseline, style, parts, slide),
            *_frames(chapter, baseline, step),
            text_at(f"Page {chapter.number}", RIGHT, baseline, str(chapter.start), page, align="r"),
        ]
    return set_background(replace_shapes(xml, shapes), tone)
