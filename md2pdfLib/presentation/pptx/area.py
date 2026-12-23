"""``::: area``: the slide is the large amount, one field of its grid the small one."""

from __future__ import annotations

import itertools
import math
import re
import sys
from collections.abc import Iterable, Sequence
from dataclasses import replace
from pathlib import Path
from typing import NamedTuple

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.components import take_markers  # noqa: E402
from md2pdfLib.presentation.pptx.content import Bullets, Item, Spec, plain  # noqa: E402
from md2pdfLib.presentation.pptx.context import Context  # noqa: E402
from md2pdfLib.presentation.pptx.deck_info import slide_title  # noqa: E402
from md2pdfLib.presentation.pptx.drawing import (  # noqa: E402
    ComponentError,
    Drawn,
    group,
    rectangle,
    stroke,
)
from md2pdfLib.presentation.pptx.fit_titles import title_size, title_style  # noqa: E402
from md2pdfLib.presentation.pptx.geometry import (  # noqa: E402
    EMU_PER_POINT,
    FOOT_BASELINE,
    LEFT,
    RIGHT,
    SLIDE,
    WIDTH,
    Box,
    across,
    down,
    points,
)
from md2pdfLib.presentation.pptx.paths import freeform  # noqa: E402
from md2pdfLib.presentation.pptx.points import LINE_MAX, cell  # noqa: E402
from md2pdfLib.presentation.pptx.pptx_common import NO_LINE  # noqa: E402
from md2pdfLib.presentation.pptx.source import source_lines, source_top  # noqa: E402
from md2pdfLib.presentation.pptx.tones import TONES, Tone, fill  # noqa: E402
from md2pdfLib.presentation.pptx.typeset import (  # noqa: E402
    CAP_HEIGHT,
    Paragraph,
    Style,
    Text,
    as_runs,
    body_style,
    head_style,
    largest,
    measure,
    middle_baseline,
    text_at,
    text_height,
    wrap,
)
from md2pdfLib.presentation.pptx.values import in_full, times  # noqa: E402

# Outside this range a field covers the text or can hardly be seen.
RATIO_MIN, RATIO_MAX = 200, 4000
# How far a field may be from a square, and ratio= from what the two amounts say.
SQUARE = (0.7, 1.4)
RATIO_ERROR = 0.05
WHOLE_MAX, WHOLE_MIN, PART = 13200, 6000, 4200
WHOLE_CX, PART_X = across(0.56), across(0.70)
COLUMN_GAP, MAX_POINTS = across(0.035), 4
# The room between a line of the grid and the words beside it, and over and under a large amount.
CLEAR, AROUND = points(2), points(5)
# How far letters reach over and under their baseline, and how far a digit stands off its left edge.
RISE, FALL, BEARING = 0.75, 0.21, 0.025
# Between these, in em, a line of text can be as high as a field, or a whole part of it.
PITCH_MIN, PITCH_MAX = 1.2, 1.6
GRID_WIDTH, GRID_ALPHA = 0.75, 0.28
# With less of its lines left, nobody sees that the slide is made of fields.
KEPT_MIN = 0.5
PAGE_CX, FOOT_DESCENT = across(0.02), points(3)
_DESCENDER_RE = re.compile(r"[gjpqyQ,;()\[\]$/|_]")


class Grid(NamedTuple):
    """The slide cut into equal fields."""

    columns: int
    rows: int

    @property
    def squareness(self) -> float:
        """The width of a field against its height."""
        return SLIDE.cx * self.rows / (SLIDE.cy * self.columns)

    def x(self, column: int) -> int:
        """Where *column* starts."""
        return round(SLIDE.cx * column / self.columns)

    def y(self, row: int) -> int:
        """Where *row* starts."""
        return round(SLIDE.cy * row / self.rows)

    def field(self, column: int, row: int) -> Box:
        """One field."""
        x, y = self.x(column), self.y(row)
        return Box(x, y, self.x(column + 1) - x, self.y(row + 1) - y)

    def nearest(self, x: int) -> int:
        """The line of the grid nearest to *x*."""
        return self.x(round(x * self.columns / SLIDE.cx))


def best_grid(ratio: int) -> Grid | None:
    """The grid of exactly *ratio* fields that are closest to squares, None when there is none."""
    pairs = [Grid(ratio // rows, rows) for rows in range(1, ratio + 1) if ratio % rows == 0]
    best = min(pairs, key=lambda grid: max(grid.squareness, 1 / grid.squareness))
    return best if SQUARE[0] <= best.squareness <= SQUARE[1] else None


def _grid(ratio: int) -> Grid:
    if not RATIO_MIN <= ratio <= RATIO_MAX:
        raise ComponentError(
            f"ratio={ratio}: the slide holds {RATIO_MIN} to {RATIO_MAX} fields; use ::: chart"
        )
    grid = best_grid(ratio)
    if grid is None:
        near = min(
            (n for n in range(RATIO_MIN, RATIO_MAX + 1) if best_grid(n)),
            key=lambda n: abs(n - ratio),
        )
        raise ComponentError(f"{ratio} fields make no even grid on a slide; ratio={near} does")
    return grid


def _stretches(kept: Iterable[bool]) -> list[tuple[int, int]]:
    """From where to where the true values of *kept* follow each other."""
    out, at = [], 0
    for keep, run in itertools.groupby(kept):
        end = at + len(list(run))
        if keep:
            out.append((at, end))
        at = end
    return out


def _lines(grid: Grid, inks: Sequence[Box]) -> tuple[str, float]:
    """Path data in points of the grid's lines wherever no words stand, and the share of them."""
    around = [ink.inset(-CLEAR) for ink in inks]

    def kept(piece: Box) -> bool:
        return not any(piece.meets(ink) for ink in around)

    data, left = [], 0
    for row in range(1, grid.rows):
        pieces = (grid.field(n, row)._replace(cy=1) for n in range(grid.columns))
        for a, b in _stretches(map(kept, pieces)):
            data.append((grid.x(a), grid.y(row), grid.x(b), grid.y(row)))
            left += b - a
    for column in range(1, grid.columns):
        pieces = (grid.field(column, n)._replace(cx=1) for n in range(grid.rows))
        for a, b in _stretches(map(kept, pieces)):
            data.append((grid.x(column), grid.y(a), grid.x(column), grid.y(b)))
            left += b - a
    every = 2 * grid.columns * grid.rows - grid.columns - grid.rows
    ends = (tuple(f"{value / EMU_PER_POINT:.3f}" for value in piece) for piece in data)
    return "".join(f"M{a} {b}L{c} {d}" for a, b, c, d in ends), left / every


def _ink(text: Text, x: int, baseline: int, cx: int, style: Style) -> list[Box]:
    """What the letters of *text* cover, line by line, when it is set *cx* wide."""
    size, runs = points(style.size / 100), as_runs(text)
    fall = FALL if _DESCENDER_RE.search(plain(runs)) else 0
    widths = wrap(runs, style, cx) or [cx]
    # Lines of one text end at one line of the grid, or its right side looks torn.
    first = Box(x, baseline - round(size * RISE), max(widths), round(size * (RISE + fall)))
    return [first._replace(y=first.y + n * style.line) for n in range(len(widths))]


def _around_texts(context: Context, top: int) -> list[Box]:
    """What the slide's own texts cover: its title, its source line and its page number."""
    xml = context.parts.read(context.slide)
    title = slide_title(xml)
    setting = title_size(title)
    if top > down(setting.top):
        raise ComponentError("no text may stand above it; write that text into its list")
    out = _ink(title, LEFT, down(setting.baseline), WIDTH, title_style(setting.size))
    bottom = FOOT_BASELINE + FOOT_DESCENT
    foot = bottom - points(11)
    out.append(Box(RIGHT - PAGE_CX, foot, PAGE_CX, bottom - foot))
    for spec in take_markers(xml)[1]:
        if spec.kind == "source":
            above, lines = source_top(spec, context.tone), source_lines(spec, context.tone)
            out.append(Box(LEFT, above, max(lines), bottom - above))
    return out


# The words, written on the grid as on squared paper


def _pitch(grid: Grid, size: int) -> int:
    """The distance of text lines of *size* that keeps the grid's lines between them, or usual."""
    high, em = SLIDE.cy / grid.rows, points(size / 100)
    pitches = [high / n for n in (1, 2, 3)] + [high * n for n in (2, 3)]
    fitting = [each for each in pitches if PITCH_MIN * em <= each <= PITCH_MAX * em]
    return round(min(fitting, default=body_style(TONES["white"], size).line))


class Block(NamedTuple):
    """Words from *x* on: what is large or bold, and the running text under it."""

    head: Paragraph
    body: Paragraph
    x: int
    cx: int
    high: int
    """The height of the head's own line; the text goes on in steps of its pitch."""

    @property
    def cy(self) -> int:
        """The height of all lines."""
        return self.high + (text_height([self.body], self.cx) or 0)

    def baselines(self, y: int) -> tuple[int, int]:
        """The first baselines of both texts, their letters in the middle of their lines."""
        size = self.head.style.size
        # Running text also has letters that hang under the line, a large amount has none.
        large = middle_baseline(y + self.high // 2, size)
        small = y + self.high // 2 + points(size / 100 * (RISE - FALL) / 2)
        body = self.body.style
        under = y + self.high + body.line // 2 + points(body.size / 100 * (RISE - FALL) / 2)
        return large if size >= PART else small, under

    def shapes(self, y: int) -> list[str]:
        """Both texts from *y* on."""
        name = plain(self.head.runs)
        top, under = self.baselines(y)
        # Without this, a large digit seems to start to the right of the text under it.
        left = self.x - round(points(self.head.style.size / 100) * BEARING)
        out = [text_at(name, left, top, self.head.runs, self.head.style)]
        if self.body.runs:
            style = self.body.style
            out.append(text_at(f"Text {name}", self.x, under, self.body.runs, style, cx=self.cx))
        return out

    def inks(self, y: int) -> list[Box]:
        """What the letters of both texts cover."""
        top, under = self.baselines(y)
        out = _ink(self.head.runs, self.x, top, SLIDE.cx, self.head.style)
        return out + (
            _ink(self.body.runs, self.x, under, self.cx, self.body.style) if self.body.runs else []
        )


def _items(spec: Spec) -> tuple[Item, Item]:
    """The whole and the part of it, which is the one that carries ``.key``."""
    items = spec.items(".key")
    parts = [item for item in items if item.mark == "key"]
    if len(items) != 2 or len(parts) != 1:
        raise ComponentError("needs two items: the large amount, and the small one with {.key}")
    for item in items:
        if not item.head:
            raise ComponentError(f"'{item.text[:40]}' needs its amount in bold first")
    return next(item for item in items if item.mark != "key"), parts[0]


def _checked(whole: Item, part: Item, ratio: int) -> tuple[str, ...]:
    """Refuse a ratio that the two amounts contradict; a note when they say nothing about it."""
    large, small = plain(whole.head), plain(part.head)
    found = times(large, small)
    if found is None:
        return (f"nothing shows that '{small}' goes {ratio} times into '{large}'; check ratio=",)
    if abs(found / ratio - 1) > RATIO_ERROR:
        raise ComponentError(
            f"ratio={ratio}, but {large} is {in_full(round(found, 1))} times {small}"
        )
    return ()


class Page(NamedTuple):
    """The grid, and the lines that text is written on."""

    grid: Grid
    pitch: int
    tone: Tone

    def rows(self, cy: int) -> int:
        """How high *cy* is in whole lines."""
        return -(-cy // self.pitch)

    def block(self, item: Item, head: Style, x: int, cx: int) -> Block:
        """*item* with its head in *head* and lines that lie between those of the grid."""
        style = body_style(self.tone)
        style = replace(style, pitch=self.pitch / points(style.size / 100))
        high = points(head.size / 100 * (RISE + FALL if head.size < PART else CAP_HEIGHT))
        block = Block(
            Paragraph(item.head, head),
            Paragraph(item.body, style),
            x,
            cx,
            self.rows(high + 2 * (AROUND if head.size >= PART else CLEAR)) * self.pitch,
        )
        if measure(item.head, head) > cx or text_height([block.body], cx) is None:
            raise ComponentError(f"'{plain(item.head)}' does not fit its place; shorten it")
        return block


def _below(spec: Spec, page: Page, last: int) -> list[Block]:
    """The nested points side by side, the last one at the x of the small amount."""
    others = spec.all(Spec)
    if [other.kind for other in others] not in ([], ["points"]):
        raise ComponentError("holds one ::: points beside its list")
    if not others:
        return []
    others[0].holds(Bullets)
    others[0].takes("columns")
    items = others[0].items(".accent")
    if len(items) > MAX_POINTS or others[0].count("columns", len(items)) != len(items):
        raise ComponentError(f"its points stand in one row of at most {MAX_POINTS}")
    count = max(1, len(items) - 1)
    starts = [LEFT + (last - LEFT) * n // count for n in range(count)]
    starts = [LEFT, *(page.grid.nearest(x) for x in starts[1:]), last][: len(items)]
    out = []
    for item, (x, end) in zip(
        items, itertools.pairwise([*starts, RIGHT + COLUMN_GAP]), strict=True
    ):
        head = head_style(cell(item, page.tone).tone)
        out.append(page.block(item, head, x, min(LINE_MAX, end - COLUMN_GAP - x)))
    return out


def _whole(item: Item, page: Page, room: int) -> Block:
    """The large amount as large as its place allows."""
    style = Style(WHOLE_MAX, page.tone.strong, bold=True, pitch=1.05)

    def fits(size: int) -> bool:
        if measure(item.head, style.at(size)) > WHOLE_CX:
            return False
        return page.block(item, style.at(size), LEFT, WHOLE_CX).cy <= room

    size = largest(WHOLE_MAX, WHOLE_MIN, fits)
    if size is None:
        raise ComponentError(f"'{plain(item.head)}' needs more room; shorten the texts")
    return page.block(item, style.at(size), LEFT, WHOLE_CX)


def draw(spec: Spec, box: Box, context: Context) -> Drawn:
    """The grid over the whole slide, off all words, with one gold field over the small amount."""
    spec.holds(Bullets, Spec)
    spec.takes("ratio")
    if not context.full:
        raise ComponentError("needs the slide for itself; put ::: points inside it")
    if "ratio" not in spec.attrs:
        raise ComponentError(
            "needs ratio=, how many times the small amount fits into the large one"
        )
    ratio, tone = spec.count("ratio"), context.tone
    whole, part = _items(spec)
    grid, notes = _grid(ratio), _checked(whole, part, ratio)
    page = Page(grid, _pitch(grid, body_style(tone).size), tone)
    row = math.ceil(box.y * grid.rows / SLIDE.cy)
    field = grid.field(math.ceil(PART_X * grid.columns / SLIDE.cx), row)
    below = _below(spec, page, field.x)
    # One free line keeps the points apart from the amounts.
    foot = max((block.cy for block in below), default=-page.pitch)
    room = (box.bottom - field.y) // page.pitch * page.pitch - foot - page.pitch
    large = _whole(whole, page, room)
    # Gold letters need a dark ground; on a light one only the field is gold.
    gold = Style(PART, tone.key if tone.dark else tone.strong, bold=True, pitch=1.05)
    small = page.block(part, gold, field.x, RIGHT - field.x)
    if field.cy + small.cy > room:
        raise ComponentError(f"the text of '{plain(part.head)}' is too long; shorten it")
    placed = [(large, field.y), (small, field.bottom)]
    placed += [(block, field.y + room + page.pitch) for block in below]
    inks = [ink for block, y in placed for ink in block.inks(y)]
    data, kept = _lines(grid, [*_around_texts(context, box.y), *inks])
    if kept < KEPT_MIN:
        raise ComponentError(
            "its words hide more than half of the grid; shorten them or leave out a point"
        )
    view = SLIDE.cx / EMU_PER_POINT, SLIDE.cy / EMU_PER_POINT
    ink = stroke(tone.muted, GRID_WIDTH, alpha=GRID_ALPHA)
    alt = f"The slide as {ratio} equal fields. {whole.text}. One field: {part.text}."
    marked = rectangle(
        "One field", field, fill(tone.key), NO_LINE if tone.dark else stroke(tone.outline, 1)
    )
    texts = [shape for block, y in placed for shape in block.shapes(y)]
    figure = group("Area", box, [*texts, marked], alt=alt)
    lines = freeform("Grid", SLIDE, data, view, "", ink)
    return Drawn([figure], box.cy, behind=(lines,), notes=notes)
