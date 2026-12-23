"""``::: area``: the slide is the large amount, one field of its grid the small one."""

from __future__ import annotations

import itertools
import math
import re
import sys
from collections.abc import Iterable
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
from md2pdfLib.presentation.pptx.pptx_common import NO_LINE  # noqa: E402
from md2pdfLib.presentation.pptx.source import source_lines, source_top  # noqa: E402
from md2pdfLib.presentation.pptx.tones import Tone, fill  # noqa: E402
from md2pdfLib.presentation.pptx.typeset import (  # noqa: E402
    Paragraph,
    Style,
    Text,
    as_runs,
    body_style,
    largest,
    measure,
    text_at,
    text_box,
    text_height,
    wrap,
)

# Outside this range a field covers the text or can hardly be seen.
RATIO_MIN, RATIO_MAX = 200, 4000
# How far a field may be from a square.
SQUARE = (0.7, 1.4)
WHOLE_MAX, WHOLE_MIN, PART = 13200, 6000, 4600
WHOLE_CX, PART_X = across(0.56), across(0.70)
TEXT_GAP, POINTS_GAP = points(5), down(0.045)
# The room between a line of the grid and the words beside it.
CLEAR = points(2)
# How far letters reach over and under their baseline, and how far a digit stands off its left edge.
RISE, FALL, BEARING = 0.75, 0.21, 0.025
GRID_WIDTH, GRID_ALPHA = 0.75, 0.28
PAGE_CX, FOOT_DESCENT = across(0.02), points(3)
_DESCENDER_RE = re.compile(r"[gjpqyQ,;()\[\]$/|_]")
_FRAME_RE = re.compile(
    r'<p:sp>.*?<a:off x="(-?\d+)" y="(-?\d+)"/><a:ext cx="(\d+)" cy="(\d+)"/>.*?</p:sp>', re.S
)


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

    def under(self, box: Box) -> set[tuple[int, int]]:
        """The fields that *box* covers a part of."""
        box = box.inset(-CLEAR)
        columns = range(
            max(0, box.x * self.columns // SLIDE.cx),
            min(self.columns, -(-box.right * self.columns // SLIDE.cx)),
        )
        rows = range(
            max(0, box.y * self.rows // SLIDE.cy),
            min(self.rows, -(-box.bottom * self.rows // SLIDE.cy)),
        )
        return {(column, row) for column in columns for row in rows}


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


def _lines(grid: Grid, cleared: set[tuple[int, int]]) -> str:
    """Path data in points of all lines between the fields, but not between two cleared ones."""
    wide, high = SLIDE.cx / EMU_PER_POINT / grid.columns, SLIDE.cy / EMU_PER_POINT / grid.rows
    data = []
    for row in range(1, grid.rows):
        y = f"{row * high:.3f}"
        kept = [not {(n, row - 1), (n, row)} <= cleared for n in range(grid.columns)]
        data += [f"M{a * wide:.3f} {y}L{b * wide:.3f} {y}" for a, b in _stretches(kept)]
    for column in range(1, grid.columns):
        x = f"{column * wide:.3f}"
        kept = [not {(column - 1, n), (column, n)} <= cleared for n in range(grid.rows)]
        data += [f"M{x} {a * high:.3f}L{x} {b * high:.3f}" for a, b in _stretches(kept)]
    return "".join(data)


def _ink(text: Text, x: int, baseline: int, cx: int, style: Style) -> Box:
    """What the letters of *text* cover when it is set *cx* wide, its first line on *baseline*."""
    size, widths = points(style.size / 100), wrap(text, style, cx) or [cx]
    top = baseline - round(size * RISE)
    fall = FALL if _DESCENDER_RE.search(plain(as_runs(text))) else 0
    bottom = baseline + (len(widths) - 1) * style.line + round(size * fall)
    return Box(x, top, max(widths), bottom - top)


def _frames(shapes: Iterable[str]) -> list[Box]:
    """Where the texts among *shapes* stand."""
    return [Box(*map(int, found)) for xml in shapes for found in _FRAME_RE.findall(xml)]


def _around_texts(context: Context) -> list[Box]:
    """Where the slide's own texts stand: its title, its source line and its page number."""
    xml = context.parts.read(context.slide)
    title = slide_title(xml)
    setting = title_size(title)
    out = [_ink(title, LEFT, down(setting.baseline), WIDTH, title_style(setting.size))]
    bottom = FOOT_BASELINE + FOOT_DESCENT
    top = bottom - points(11)
    out.append(Box(RIGHT - PAGE_CX, top, PAGE_CX, bottom - top))
    for spec in take_markers(xml)[1]:
        if spec.kind == "source":
            top, lines = source_top(spec, context.tone), source_lines(spec, context.tone)
            out.append(Box(LEFT, top, max(lines), bottom - top))
    return out


# The two amounts


class Amount(NamedTuple):
    """An amount in large type and what it is, with the room that they take."""

    head: Paragraph
    body: Paragraph
    cx: int

    @property
    def cy(self) -> int:
        """The height of both texts."""
        return self.head.style.line + (text_height([self.body], self.cx) or 0)

    def shapes(self, x: int, y: int) -> list[str]:
        """Both texts with their left edge at *x*."""
        name, style = plain(self.head.runs), self.head.style
        under = Box(x, y + style.line, self.cx, self.cy - style.line)
        # Without this, a large digit seems to start to the right of the text under it.
        left = x - round(points(style.size / 100) * BEARING)
        return [
            text_at(f"Amount {name}", left, y + style.ascent, self.head.runs, style),
            text_box(f"Text {name}", under, [self.body]),
        ]

    def inks(self, x: int, y: int) -> list[Box]:
        """What the letters of both texts cover."""
        head, body = self.head, self.body
        under = y + head.style.line + body.style.ascent
        return [
            _ink(head.runs, x, y + head.style.ascent, SLIDE.cx, head.style),
            _ink(body.runs, x, under, self.cx, body.style),
        ]


def _amount(item: Item, size: int, color: str, cx: int, tone: Tone) -> Amount:
    if not item.head:
        raise ComponentError(f"'{item.text[:40]}' needs its amount in bold first")
    style = Style(size, color, bold=True, pitch=1.05)
    return Amount(Paragraph(item.head, style), Paragraph(item.body, body_style(tone)), cx)


def _items(spec: Spec) -> tuple[Item, Item]:
    """The whole and the part of it, which is the one that carries ``.key``."""
    items = spec.items(".key")
    parts = [item for item in items if item.mark == "key"]
    if len(items) != 2 or len(parts) != 1:
        raise ComponentError("needs two items: the large amount, and the small one with {.key}")
    return next(item for item in items if item.mark != "key"), parts[0]


def _whole(item: Item, high: int, tone: Tone) -> Amount:
    """The large amount as large as its place allows."""

    def fits(size: int) -> bool:
        amount = _amount(item, size, tone.strong, WHOLE_CX, tone)
        return measure(item.head, amount.head.style) <= WHOLE_CX and amount.cy <= high

    size = largest(WHOLE_MAX, WHOLE_MIN, fits)
    if size is None:
        raise ComponentError(f"'{plain(item.head)}' needs more room; shorten the texts")
    return _amount(item, size, tone.strong, WHOLE_CX, tone)


def _points_below(spec: Spec, box: Box, context: Context) -> tuple[list[str], Box]:
    """The nested points at the foot of *box*, and the room that they leave."""
    others = spec.all(Spec)
    if [other.kind for other in others] not in ([], ["points"]):
        raise ComponentError("holds one ::: points beside its list")
    if not others:
        return [], box
    # The second pass puts the points at the foot of the box.
    used = context.draw(others[0], box, context).cy
    place = box._replace(y=box.bottom - used, cy=used)
    below = context.draw(others[0], place, context).shapes
    return below, box._replace(cy=box.cy - used - POINTS_GAP)


def _part(item: Item, field: Box, bottom: int, tone: Tone) -> Amount:
    """The small amount under its *field*."""
    # Gold letters need a dark ground; on a light one only the field is gold.
    color = tone.key if tone.dark else tone.strong
    small = _amount(item, PART, color, RIGHT - field.x, tone)
    if measure(small.head.runs, small.head.style) > small.cx:
        raise ComponentError(f"'{plain(item.head)}' is too long; shorten it")
    if field.bottom + TEXT_GAP + small.cy > bottom:
        raise ComponentError(f"the text of '{plain(item.head)}' is too long; shorten it")
    return small


def draw(spec: Spec, box: Box, context: Context) -> Drawn:
    """The grid over the whole slide, off all texts, with one gold field over the small amount."""
    spec.holds(Bullets, Spec)
    spec.takes("ratio")
    if not context.full:
        raise ComponentError("needs the slide for itself; put ::: points inside it")
    if "ratio" not in spec.attrs:
        raise ComponentError(
            "needs ratio=, how many times the small amount fits into the large one"
        )
    grid, tone = _grid(spec.count("ratio")), context.tone
    whole, part = _items(spec)
    below, box = _points_below(spec, box, context)
    column = math.ceil(PART_X * grid.columns / SLIDE.cx)
    row = math.ceil(box.y * grid.rows / SLIDE.cy)
    field = grid.field(column, row)
    small, top = _part(part, field, box.bottom, tone), field.bottom + TEXT_GAP
    large = _whole(whole, box.cy, tone)
    texts = [*large.shapes(box.x, box.y), *small.shapes(field.x, top)]
    inks = [*large.inks(box.x, box.y), *small.inks(field.x, top)]
    frames = [*_around_texts(context), *inks, *_frames(below)]
    cleared = {one for frame in frames for one in grid.under(frame)} - {(column, row)}
    ink = stroke(tone.muted, GRID_WIDTH, alpha=GRID_ALPHA)
    view = SLIDE.cx / EMU_PER_POINT, SLIDE.cy / EMU_PER_POINT
    lines = freeform("Grid", SLIDE, _lines(grid, cleared), view, "", ink)
    alt = f"The slide as {spec.count('ratio')} equal fields. {whole.text}. One field: {part.text}."
    marked = rectangle(
        "One field", field, fill(tone.key), NO_LINE if tone.dark else stroke(tone.outline, 1)
    )
    figure = group("Area", box, [*texts, marked], alt=alt)
    return Drawn([figure, *below], box.cy, behind=(lines,))
