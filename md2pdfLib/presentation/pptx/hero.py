"""``::: hero``: one huge number or one sentence, with the facts beside or under it."""

from __future__ import annotations

import re
import sys
from collections.abc import Callable, Sequence
from functools import partial
from pathlib import Path
from typing import NamedTuple

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.content import (  # noqa: E402
    Bullets,
    Heading,
    Item,
    Prose,
    Run,
    Spec,
    plain,
    recolored,
)
from md2pdfLib.presentation.pptx.context import Context  # noqa: E402
from md2pdfLib.presentation.pptx.drawing import (  # noqa: E402
    ComponentError,
    Drawn,
    group,
)
from md2pdfLib.presentation.pptx.geometry import (  # noqa: E402
    Box,
    across,
    down,
    points,
)
from md2pdfLib.presentation.pptx.headings import draw_heading  # noqa: E402
from md2pdfLib.presentation.pptx.points import (  # noqa: E402
    COLUMN_GAP,
    LINE_MAX,
    ROW_GAP,
    TEXT_MARKS,
    Cell,
    cell,
    draw_grid,
)
from md2pdfLib.presentation.pptx.tones import Tone  # noqa: E402
from md2pdfLib.presentation.pptx.typeset import (  # noqa: E402
    Paragraph,
    Style,
    block,
    height_of,
    largest,
    measure,
    text_at,
    text_box,
    text_height,
)

MAX_FIGURES, MAX_FACTS = 3, 4
NUMBER_MAX, NUMBER_MIN = 19000, 4000
CAP_HEIGHT = 0.711
CAP_MAX = down(0.31)
# The unit is a third of its number, and stands this many em of the number behind it.
UNIT, UNIT_GAP, UNIT_MIN = 1 / 3, 0.08, 1600
# Digits carry this much white, in em, at their left side.
OPTICAL_SHIFT = 0.04
# Beside facts the number takes the left half of the slide.
NUMBER_CX, FACTS_X = across(0.405), across(0.4375)
WIDE = across(0.6)
# Large numbers beside each other need this much more room than texts.
FIGURE_GAP = across(0.025)
SENTENCE_MAX, SENTENCE_MIN, SENTENCE_LINES = 5400, 2800, 4
SENTENCE_CX = across(0.75)
TEXT_GAP = down(0.035)
# A hero alone on its slide stands a little above the middle of its room.
OPTICAL_MIDDLE = 0.42
# The number and, behind a non-breaking space, its unit. Groups of three digits are one number.
_NUMBER_RE = re.compile(
    r"([^\xa0\d]*\d{1,3}(?:\xa0\d{3})+(?:[.,]\d+)?(?=\xa0|$)|[^\xa0]*)\xa0?(.*)", re.S
)


class Figure(NamedTuple):
    """One heading of a hero and the text under it."""

    runs: tuple[Run, ...]
    text: Item | None = None

    @property
    def sentence(self) -> bool:
        """Whether it is words with plain spaces, and no number with or without a unit."""
        return " " in plain(self.runs).strip()

    @property
    def number(self) -> str:
        """What is set large: digits, or whatever stands before a non-breaking space."""
        return _NUMBER_RE.sub(r"\1", plain(self.runs))

    @property
    def unit(self) -> str:
        """What is set small behind the number."""
        return _NUMBER_RE.sub(r"\2", plain(self.runs))

    def width(self, size: int) -> int:
        """How wide number and unit are at *size*."""
        wide = measure(self.number, Style(size, "", bold=True))
        if self.unit:
            wide += _em(size, UNIT_GAP) + measure(self.unit, Style(unit_size(size), "", bold=True))
        return wide - _em(size, OPTICAL_SHIFT)

    def paragraphs(self, tone: Tone) -> list[Paragraph]:
        """The text under the number."""
        return block(self.text.head, self.text.body, tone) if self.text else []


def _em(size: int, share: float) -> int:
    return points(size / 100 * share)


def unit_size(size: int) -> int:
    """The size of the unit behind a number of *size*."""
    return max(UNIT_MIN, round(size * UNIT / 100) * 100)


def _figure(runs: tuple[Run, ...]) -> Figure:
    """A heading as a sentence or a number, refused when a part of it would be lost."""
    figure, text = Figure(runs), plain(runs)
    Item(runs).check(".accent", inner=(".accent",))
    if not figure.number.strip():
        raise ComponentError("a heading is empty, or a unit without its number")
    if not figure.sentence and any(run != Run(run.text, run.bold, span=run.span) for run in runs):
        raise ComponentError(
            f"the number '{text}' takes no link and no mark; put them into the text under it"
        )
    return figure


def _figures(spec: Spec) -> list[Figure]:
    """Every heading with the paragraph under it."""
    figures: list[Figure] = []
    for one in spec.blocks:
        if isinstance(one, Heading):
            figures.append(_figure(one.runs))
        elif isinstance(one, Prose):
            if not figures or figures[-1].text:
                raise ComponentError("a text stands under a heading, and one is enough")
            figures[-1] = figures[-1]._replace(text=Item(one.runs).check())
    if not 1 <= len(figures) <= MAX_FIGURES:
        raise ComponentError(f"holds 1 to {MAX_FIGURES} headings (# 43), not {len(figures)}")
    return figures


def _facts(spec: Spec, tone: Tone) -> list[Cell]:
    facts = [cell(item, tone) for item in spec.items(*TEXT_MARKS)] if spec.all(Bullets) else []
    if len(facts) > MAX_FACTS:
        raise ComponentError(f"holds at most {MAX_FACTS} facts, not {len(facts)}")
    return facts


def _biggest(spec: Spec, context: Context, kind: str, sizes: tuple[int, int]) -> int:
    """The largest size that the author and the other heroes of the row leave to this one."""
    smallest, biggest = sizes
    asked = spec.count("size", biggest // 100) * 100
    if not smallest <= asked <= biggest:
        raise ComponentError(
            f"size={asked // 100} is out of range: a {kind} takes "
            f"{smallest // 100} to {biggest // 100}"
        )
    return min(asked, context.sizes.get(kind, biggest))


def _number(figure: Figure, x: int, baseline: int, size: int, tone: Tone) -> str:
    """The number and its unit on one baseline, as one object."""
    style = Style(size, tone.figure, bold=True, pitch=1.2)
    left = x - _em(size, OPTICAL_SHIFT)
    shapes = [text_at("Number", left, baseline, figure.number, style)]
    if figure.unit:
        behind = left + measure(figure.number, style) + _em(size, UNIT_GAP)
        unit = style.at(unit_size(size))
        shapes.append(text_at("Unit", behind, baseline, figure.unit, unit))
    cap = _em(size, CAP_HEIGHT)
    text = plain(figure.runs)
    return group(f"Hero {text}", Box(x, baseline - cap, figure.width(size), cap), shapes, alt=text)


def _numbers(
    figures: Sequence[Figure], columns: Sequence[Box], cy: int, tone: Tone, biggest: int
) -> Drawn:
    """One number per column, all at the largest size that fits, the text of each under it."""
    texts = [figure.paragraphs(tone) for figure in figures]
    widths = [min(column.cx, LINE_MAX) for column in columns]
    under = [height_of(text, cx) for text, cx in zip(texts, widths, strict=True)]
    room = min(CAP_MAX, cy - (max(under) + TEXT_GAP if any(under) else 0))

    gap = FIGURE_GAP if len(figures) > 1 else 0

    def fits(size: int) -> bool:
        return _em(size, CAP_HEIGHT) <= room and all(
            figure.width(size) <= column.cx - gap
            for figure, column in zip(figures, columns, strict=True)
        )

    size = largest(biggest, NUMBER_MIN, fits)
    if size is None:
        names = ", ".join(plain(figure.runs) for figure in figures)
        raise ComponentError(f"'{names}' does not fit at {NUMBER_MIN / 100:g} pt")
    cap, shapes = _em(size, CAP_HEIGHT), []
    for figure, column, text, cx, high in zip(figures, columns, texts, widths, under, strict=True):
        shapes.append(_number(figure, column.x, column.y + cap, size, tone))
        if text:
            place = Box(column.x, column.y + cap + TEXT_GAP, cx, high)
            shapes.append(text_box(f"Text {plain(figure.runs)}", place, text))
    used = cap + (TEXT_GAP + max(under) if any(under) else 0)
    return Drawn(shapes, used, sizes={"number": size})


def _sentence(figure: Figure, box: Box, tone: Tone, biggest: int) -> Drawn:
    """One sentence in large type."""
    if figure.text:
        raise ComponentError("a sentence takes facts in a list, no text under it")
    runs = recolored(figure.runs, {"accent": tone.figure})
    cx = min(box.cx, SENTENCE_CX)

    def paragraph(size: int) -> Paragraph:
        return Paragraph(runs, Style(size, tone.title, bold=True, pitch=1.1))

    def fits(size: int) -> bool:
        cy, line = text_height([paragraph(size)], cx), paragraph(size).style.line
        return cy is not None and cy <= min(box.cy, SENTENCE_LINES * line)

    size = largest(biggest, SENTENCE_MIN, fits)
    if size is None:
        raise ComponentError(
            f"the sentence does not fit at {SENTENCE_MIN / 100:g} pt; shorten it, "
            "or give the hero more height"
        )
    cy = height_of([paragraph(size)], cx)
    text = text_box("Sentence", Box(box.x, box.y, cx, cy), [paragraph(size)])
    return Drawn([text], cy, sizes={"sentence": size})


def _facts_height(facts: Sequence[Cell], cx: int) -> int:
    texts = [height_of(fact.paragraphs(1400), min(cx, LINE_MAX)) for fact in facts]
    return sum(texts) + ROW_GAP * (len(facts) - 1)


def _beside(figure: Figure, facts: Sequence[Cell], box: Box, tone: Tone, biggest: int) -> Drawn:
    """The number on the left half, the facts on the right, both around one middle."""
    right = box._replace(x=box.x + FACTS_X, cx=box.cx - FACTS_X)
    left = box._replace(cx=NUMBER_CX)

    def number(room: Box) -> Drawn:
        return _numbers([figure], [room], box.cy, tone, biggest)

    high = min(box.cy, max(number(left).cy, _facts_height(facts, right.cx)))

    def centred(part: Callable[[Box], Drawn], room: Box) -> Drawn:
        spare = high - part(room).cy
        return part(room._replace(y=room.y + spare // 2))

    grid = partial(draw_grid, "Facts", facts, 1)
    head, texts = centred(number, left), centred(grid, right._replace(cy=high))
    return head._replace(shapes=[*head.shapes, *texts.shapes], cy=high)


def _above(
    figures: Sequence[Figure], facts: Sequence[Cell], box: Box, tone: Tone, biggest: int
) -> Drawn:
    """The numbers or the sentence over the whole width, the facts in columns under it."""
    # As many facts as numbers stand each under its own number.
    paired = len(facts) == len(figures) > 1
    columns = len(facts) if paired or box.cx > WIDE else 1
    grid = partial(draw_grid, "Facts", facts, columns, equal=paired)
    needed = 0
    if facts:
        # Facts under each other keep the distance that the first one has from the text above.
        needed = grid(box).cy if columns > 1 else _facts_height(facts, box.cx)
    room = box._replace(cy=box.cy - (needed + ROW_GAP if facts else 0))
    if figures[0].sentence:
        head = _sentence(figures[0], room, tone, biggest)
    else:
        places = room.columns([1] * len(figures), COLUMN_GAP)
        head = _numbers(figures, places, room.cy, tone, biggest)
    if not facts:
        return head
    top = head.cy + ROW_GAP
    under = grid(box._replace(y=box.y + top, cy=needed))
    return head._replace(shapes=[*head.shapes, *under.shapes], cy=top + under.cy)


def draw(spec: Spec, box: Box, context: Context) -> Drawn:
    """The number or the sentence as large as it fits, the facts at the usual size."""
    spec.holds(Heading, Prose, Bullets)
    spec.takes("size", "title")
    figures, facts = _figures(spec), _facts(spec, context.tone)
    sentence = figures[0].sentence
    if len(figures) > 1 and any(figure.sentence for figure in figures):
        raise ComponentError("two headings are two numbers; a sentence stands alone")
    limits = (SENTENCE_MIN, SENTENCE_MAX) if sentence else (NUMBER_MIN, NUMBER_MAX)
    biggest = _biggest(spec, context, "sentence" if sentence else "number", limits)
    heading, rest = draw_heading(spec.attrs.get("title", ""), box, context)

    def drawn(room: Box) -> Drawn:
        single = len(figures) == 1 and not sentence
        if single and facts and room.cx > WIDE:
            return _beside(figures[0], facts, room, context.tone, biggest)
        return _above(figures, facts, room, context.tone, biggest)

    out = drawn(rest)
    lower = round((rest.cy - out.cy) * OPTICAL_MIDDLE) if context.full else 0
    if lower > 0:
        out = drawn(rest._replace(y=rest.y + lower, cy=rest.cy - lower))
    used = rest.y - box.y + lower + out.cy
    return out._replace(shapes=[*heading, *out.shapes], cy=used)
