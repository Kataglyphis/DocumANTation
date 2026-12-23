"""A section slide: a huge number, the chapter's name, one sentence and a picture beside them."""

from __future__ import annotations

import sys
from collections.abc import Mapping
from pathlib import Path

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.components import draw  # noqa: E402
from md2pdfLib.presentation.pptx.content import Spec  # noqa: E402
from md2pdfLib.presentation.pptx.context import Context  # noqa: E402
from md2pdfLib.presentation.pptx.deck_info import (  # noqa: E402
    Deck,
    named_tone,
    slide_text,
    title_shape,
)
from md2pdfLib.presentation.pptx.drawing import ComponentError  # noqa: E402
from md2pdfLib.presentation.pptx.geometry import (  # noqa: E402
    EMU_PER_POINT,
    LEFT,
    SLIDE,
    WIDTH,
    Box,
    across,
    down,
)
from md2pdfLib.presentation.pptx.pictures import focus_point  # noqa: E402
from md2pdfLib.presentation.pptx.pptx_common import (  # noqa: E402
    TXBODY_RE,
    DeckParts,
    sized_runs,
)
from md2pdfLib.presentation.pptx.registry import section_figure  # noqa: E402
from md2pdfLib.presentation.pptx.slide_xml import (  # noqa: E402
    flush,
    place,
    recolor,
    refill,
    replace_shapes,
    set_background,
)
from md2pdfLib.presentation.pptx.tones import Tone  # noqa: E402
from md2pdfLib.presentation.pptx.typeset import (  # noqa: E402
    CAP_HEIGHT,
    Paragraph,
    Style,
    as_runs,
    em,
    fit,
    largest,
    settled,
    text_at,
    wrap,
)

TURNS = ("accent", "deep")
SECTION_TONES = ("accent", "deep", "night")
HALF = SLIDE.share(0.55, 0, 0.45, 1)
HALF_TEXT_CX = across(0.46)

NUMBER_X, NUMBER_BASELINE, NUMBER_TOP = 0.041, 0.556, 0.047
NUMBER_SIZE, NUMBER_MIN = 29000, 4000
TITLE_MAX, TITLE_MAX_ALONE, TITLE_MIN = 4200, 5400, 3000
# make_reference.py writes this pitch into the section layout's title.
SECTION_PITCH = 1.06
SENTENCE_BASELINE, SENTENCE_GAP = 0.918, 0.078
# Where a large sentence beside the number starts.
SENTENCE_X = 0.40
# The right edge a number may reach: alone, beside a large sentence, beside a picture.
NUMBER_END, NUMBER_END_SENTENCE, NUMBER_END_HALF = 0.94, 0.37, 0.52


def _title(sp: str, tone: Tone, last: int, cx: int, biggest: int) -> tuple[str, int]:
    """The title placeholder with its last line at *last*, and the y of its capitals' top."""
    text = slide_text(sp)
    lines: dict[int, int] = {}

    def fits(size: int) -> bool:
        wrapped = wrap(text, Style(size, tone.title, bold=True), cx)
        lines[size] = len(wrapped or ())
        return wrapped is not None and len(wrapped) <= (3 if biggest == TITLE_MAX else 2)

    size = largest(biggest, TITLE_MIN, fits)
    if size is None:
        raise ComponentError(f"the title does not fit at {TITLE_MIN / 100:g} pt; shorten it")
    style = Style(size, tone.title, bold=True, pitch=SECTION_PITCH)
    first = last - (lines[size] - 1) * style.line
    body = TXBODY_RE.search(sp)
    wide = settled([Paragraph(as_runs(text), style)], cx)
    box = Box(LEFT, first - style.ascent, wide, round((lines[size] + 0.2) * style.line))
    text = flush(recolor(sized_runs(body.group(2), size), tone.title)) if body else ""
    placed = place(refill(sp, text), box)
    return placed, first - em(size, CAP_HEIGHT)


def _number(number: int, tone: Tone, title_top: int, end: float) -> str:
    """The chapter's number, smaller when a long title or a second digit needs the room."""
    baseline = min(down(NUMBER_BASELINE), title_top - down(0.05))
    size = round((baseline - down(NUMBER_TOP)) / EMU_PER_POINT / CAP_HEIGHT) * 100
    style = Style(min(size, NUMBER_SIZE), tone.figure, bold=True, pitch=1.2)
    style = fit(str(number), style, across(end - NUMBER_X), smallest=NUMBER_MIN)
    return text_at("Chapter number", across(NUMBER_X), baseline, str(number), style)


def _sentence(line: str, tone: Tone) -> tuple[list[str], int]:
    """The sentence under the title, and the baseline of the title above it."""
    if not line:
        return [], down(SENTENCE_BASELINE)
    style = Style(1700, tone.strong, pitch=1.2)
    style = fit(line, style, HALF_TEXT_CX, smallest=1400, lines=2)
    count = len(wrap(line, style, HALF_TEXT_CX) or ())
    first = down(SENTENCE_BASELINE) - (count - 1) * style.line // 2
    text = text_at("Sentence", LEFT, first, line, style, cx=HALF_TEXT_CX)
    return [text], first - down(SENTENCE_GAP)


def _half(attrs: Mapping[str, str], tone: Tone, context: Context) -> list[str]:
    """What fills the right half: a picture or a drawing."""
    if "picture" in attrs:
        picture = context.picture(attrs["picture"])
        return [picture.placed(HALF, focus_point(attrs.get("focus"))).xml(attrs.get("alt", ""))]
    figure = attrs["figure"]
    if not tone.dark:
        raise ComponentError(f"figure={figure} needs tone=deep or tone=night")
    box = HALF.share(0.06, 0.08, 0.86, 0.84)
    return list(section_figure(figure)(Spec(figure), box, context.within(HALF)).shapes)


def section_tone(attrs: Mapping[str, str], number: int) -> Tone:
    """The tone the author picked, else the next in turn; a figure needs a dark one."""
    turn = "deep" if "figure" in attrs else TURNS[(number - 1) % len(TURNS)]
    tone = named_tone(attrs, turn)
    if tone.name not in SECTION_TONES:
        raise ComponentError(f"a section slide is {', '.join(SECTION_TONES)}, not {tone.name}")
    return tone


def draw_section(
    xml: str, attrs: Mapping[str, str], parts: DeckParts, slide: str, deck: Deck
) -> str:
    """The section slide *xml* in the deck's look."""
    if "picture" in attrs and "figure" in attrs:
        raise ComponentError("a section slide takes a picture or a figure, not both")
    if "layout" in attrs:
        raise ComponentError("layout= belongs on a content slide")
    if "picture" not in attrs and (lonely := {"alt", "focus"} & attrs.keys()):
        raise ComponentError(f"{min(lonely)}= describes a picture, and picture= is missing")
    title, chapter = title_shape(xml), deck.chapter_at(slide)
    if title is None:
        raise ComponentError("the section has no title")
    tone, line = section_tone(attrs, chapter.number), attrs.get("line", "").strip()
    context = Context(parts, slide, tone, SLIDE, deck.folder, draw, deck.drawn_charts)
    halved = "picture" in attrs or "figure" in attrs
    shapes = _half(attrs, tone, context) if halved else []
    if halved:
        sentence, last = _sentence(line, tone)
        placed, top = _title(title, tone, last, HALF_TEXT_CX, TITLE_MAX)
    else:
        sentence = []
        placed, top = _title(title, tone, down(0.88), WIDTH, TITLE_MAX_ALONE)
        if line:
            style = Style(3000, tone.strong, bold=True, pitch=1.14)
            cx = across(0.54)
            count = max(1, (top - down(0.05) - down(0.22)) // style.line + 1)
            style = fit(as_runs(line), style, cx, smallest=2000, lines=count)
            sentence = [text_at("Sentence", across(SENTENCE_X), down(0.22), line, style, cx=cx)]
    end = NUMBER_END_HALF if halved else NUMBER_END_SENTENCE if line else NUMBER_END
    shapes += [_number(chapter.number, tone, top, end), placed, *sentence]
    return set_background(replace_shapes(xml, shapes), tone)
