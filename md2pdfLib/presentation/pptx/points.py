"""Text without boxes: a bold head over one or two sentences, and one item large as the lead."""

from __future__ import annotations

import itertools
import sys
from collections.abc import Iterable, Sequence
from dataclasses import replace
from pathlib import Path
from typing import NamedTuple

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.content import Bullets, Item, Spec, plain  # noqa: E402
from md2pdfLib.presentation.pptx.context import Context  # noqa: E402
from md2pdfLib.presentation.pptx.drawing import (  # noqa: E402
    ComponentError,
    Drawn,
    group,
    rectangle,
    whole,
)
from md2pdfLib.presentation.pptx.geometry import Box, across, down, points  # noqa: E402
from md2pdfLib.presentation.pptx.tones import Tone, fill  # noqa: E402
from md2pdfLib.presentation.pptx.typeset import (  # noqa: E402
    SIZE_STEP,
    Paragraph,
    Style,
    as_runs,
    block,
    body_style,
    head_style,
    measure,
    small_text,
    text_box,
    text_height,
)

SIZE = 1400
MAX_ITEMS = 6
# What a component may write on the opening span of an item.
TEXT_MARKS = (".accent", ".muted")
CARD_MARKS = (*TEXT_MARKS, ".dark", "span")
COLUMN_GAP = across(0.035)
ROW_GAP, ROW_GAP_MAX = down(0.045), down(0.085)
# A component alone on its slide spreads its rows this far.
ROW_GAP_ALONE = down(0.12)
# A longer line is hard to read back to its start.
LINE_MAX = across(0.36)
# Two columns of that length stand like the two halves of the slide.
COLUMN_GAP_MAX = across(0.0775)
# How much wider the column with the longest text may be than the one with the shortest.
WIDEST = 1.5
PANEL_PADDING = points(8)

LEAD_MAX, LEAD_MIN = 3000, 2400
LEAD_CX, REST_X = 0.432, 0.497
LEAD_GAP = down(0.05)


class Cell(NamedTuple):
    """One text block of a grid: an item and how it is set."""

    item: Item
    tone: Tone
    span: int = 1
    panel: str = ""
    """The colour of a quiet fill behind the text, if any."""

    def paragraphs(self, size: int) -> list[Paragraph]:
        """Head and body at *size*."""
        return block(self.item.head, self.item.body, self.tone, size)


class Grid(NamedTuple):
    """Cells in rows, with the left edge and width of every column unit."""

    rows: list[list[Cell]]
    columns: list[Box]

    def place(self, row: Sequence[Cell]) -> list[tuple[Cell, Box]]:
        """Each cell of *row* with the box of the columns it spans."""
        placed, start = [], 0
        for cell in row:
            first, last = self.columns[start], self.columns[start + cell.span - 1]
            placed.append((cell, first._replace(cx=last.right - first.x)))
            start += cell.span
        return placed


def cell(item: Item, tone: Tone) -> Cell:
    """*item* as a text block, coloured by the mark on its head."""
    span = whole(item.attrs, "span")
    if item.mark == "accent":
        return Cell(item, replace(tone, strong=tone.figure), span)
    if item.mark == "muted":
        return Cell(item, replace(tone, strong=tone.muted, body=tone.muted), span)
    return Cell(item, tone, span, tone.panel if item.mark == "dark" else "")


def _rows(cells: Sequence[Cell], columns: int) -> list[list[Cell]]:
    """Fill rows of *columns* units, a cell taking its span."""
    rows: list[list[Cell]] = [[]]
    for cell in cells:
        if cell.span > columns:
            name = plain(cell.item.head)
            raise ComponentError(f"'{name}' spans {cell.span} of {columns} columns")
        if sum(each.span for each in rows[-1]) + cell.span > columns:
            rows.append([])
        rows[-1].append(cell)
    return rows


def _weights(rows: list[list[Cell]], columns: int) -> list[float]:
    """Column weights by the longest text of each."""
    longest = [
        max((len(row[n].item.text) for row in rows if n < len(row)), default=1)
        for n in range(columns)
    ]
    return [max(length, max(longest) / WIDEST, 1) for length in longest]


def _head_width(cells: Iterable[Cell]) -> int:
    """How wide a column is that keeps the heads of *cells* on one line."""
    widths = (
        measure(cell.item.head, head_style(cell.tone)) + 2 * _padding([cell]) for cell in cells
    )
    # A little more than measured, so that a rounded width breaks no head.
    return max(widths, default=0) + points(1)


def _for_heads(rows: list[list[Cell]], weights: list[float], cx: int) -> list[float]:
    """*weights*, or wider columns for long heads where the others have the room to spare."""
    usable = cx - COLUMN_GAP * (len(weights) - 1)
    needs = [_head_width(row[n] for row in rows if n < len(row)) for n in range(len(weights))]
    fixed = {n: need for n, need in enumerate(needs) if need * sum(weights) > weights[n] * usable}
    left = sum(weight for n, weight in enumerate(weights) if n not in fixed)
    if not fixed or not left:
        return weights
    share = (usable - sum(fixed.values())) / left
    widths = [fixed.get(n, weight * share) for n, weight in enumerate(weights)]
    fits = all(cx >= need for cx, need in zip(widths, needs, strict=True))
    return widths if fits else weights


def _columns(box: Box, weights: Sequence[float]) -> list[Box]:
    """Columns by *weights*, none wider than a readable line, and no hole between them."""
    widths = [min(each.cx, LINE_MAX) for each in box.columns(weights, COLUMN_GAP)]
    spare = (box.cx - sum(widths)) // max(1, len(widths) - 1)
    gap = min(spare, COLUMN_GAP_MAX)
    starts = itertools.accumulate((cx + gap for cx in widths[:-1]), initial=box.x)
    return [box._replace(x=x, cx=cx) for x, cx in zip(starts, widths, strict=True)]


def _text_width(cell: Cell, box: Box) -> int:
    """How wide the text of *cell* may run in its columns *box*."""
    return min(box.cx, LINE_MAX) - (2 * PANEL_PADDING if cell.panel else 0)


def _padding(row: Sequence[Cell]) -> int:
    """The room above and below the text of *row*, so that a panel stays off its neighbours."""
    return PANEL_PADDING if any(cell.panel for cell in row) else 0


def _row_heights(grid: Grid, size: int) -> list[int] | None:
    """The height of every row at *size*, None when a word would break."""
    out: list[int] = []
    for row in grid.rows:
        cells = [
            text_height(cell.paragraphs(size), _text_width(cell, box))
            for cell, box in grid.place(row)
        ]
        if None in cells:
            return None
        out.append(max(cy for cy in cells if cy is not None) + 2 * _padding(row))
    return out


def draw_grid(
    name: str,
    cells: Sequence[Cell],
    columns: int,
    box: Box,
    *,
    smallest: int = SIZE,
    equal: bool = False,
    alone: bool = False,
) -> Drawn:
    """*cells* on *columns* columns, *equal* or by their text, at the largest size that fits.

    A grid that is *alone* on its slide spreads its rows further.
    """
    rows = _rows(cells, columns)
    spans = any(cell.span > 1 for cell in cells)
    weights = [1.0] * columns
    if not equal and not spans:
        weights = _for_heads(rows, _weights(rows, columns), box.cx)
    # Steps keep the pitch of their line, whose stations the caller draws.
    grid = Grid(rows, box.columns(weights, COLUMN_GAP) if equal else _columns(box, weights))
    gaps = len(rows) - 1
    for size in range(SIZE, smallest - 1, -SIZE_STEP):
        taken = _row_heights(grid, size)
        if taken is not None and sum(taken) + gaps * ROW_GAP <= box.cy:
            break
    else:
        longest = max(cells, key=lambda cell: len(cell.item.text)).item
        raise ComponentError(
            f"the text of '{plain(longest.head) or longest.text[:40]}' does not fit at "
            f"{smallest / 100:g} pt; shorten it or use fewer columns"
        )
    spare = (box.cy - sum(taken)) // gaps if gaps else 0
    gap = min(ROW_GAP_ALONE if alone else ROW_GAP_MAX, spare)
    shapes: list[str] = []
    y = box.y
    for row, cy in zip(rows, taken, strict=True):
        shapes += _row(grid.place(row), y, size)
        y += cy + gap
    used = y - gap - box.y
    frame = box._replace(cy=used)
    drawn = [group(name, frame, shapes)] if len(shapes) > 1 else shapes
    return Drawn(drawn, used, notes=small_text(size))


def _row(placed: Sequence[tuple[Cell, Box]], y: int, size: int) -> list[str]:
    """The texts of one row at *y*, over panels as high as the longest text on a panel."""
    top, shapes = y + _padding([cell for cell, _ in placed]), []
    texts = [(cell, box, cell.paragraphs(size), _text_width(cell, box)) for cell, box in placed]
    high = max((text_height(text, cx) or 0 for cell, _, text, cx in texts if cell.panel), default=0)
    for cell, box, paragraphs, cx in texts:
        label = plain(cell.item.head) or "Text"
        x = box.x
        if cell.panel:
            panel = Box(x, y, cx + 2 * PANEL_PADDING, high + 2 * PANEL_PADDING)
            shapes.append(rectangle(f"Panel {label}", panel, fill(cell.panel)))
            x += PANEL_PADDING
        cy = text_height(paragraphs, cx) or 0
        shapes.append(text_box(label, Box(x, top, cx, cy), paragraphs))
    return shapes


def _lead(item: Item, box: Box, tone: Tone) -> tuple[str, int]:
    """The one large sentence on the left and its height; text after its bold head stays small."""
    for size in range(LEAD_MAX, LEAD_MIN - 1, -SIZE_STEP):
        paragraphs = [
            Paragraph(as_runs(item.head), Style(size, tone.strong, bold=True, pitch=1.14)),
            Paragraph(as_runs(item.body), body_style(tone, 1600), before=points(7)),
        ]
        paragraphs = [each for each in paragraphs if each.runs]
        cy = text_height(paragraphs, box.cx)
        if cy is not None and cy <= box.cy:
            return text_box("Lead", box._replace(cy=cy), paragraphs), cy
    raise ComponentError(f"the lead '{item.text[:40]}…' does not fit at {LEAD_MIN / 100:g} pt")


def default_columns(count: int) -> int:
    """One row up to four items, then rows of three."""
    return count if count <= 4 else 3


def _beside(lead: Item, rest: Sequence[Cell], spec: Spec, box: Box, context: Context) -> Drawn:
    """The lead on the left half, the others on the right."""
    text, cy = _lead(lead, box.share(0, 0, LEAD_CX, 1), context.tone)
    columns = spec.count("columns", 1 if len(rest) < 3 else 2)
    right = box.share(REST_X, 0, 1 - REST_X, 1)
    grid = draw_grid("Points", rest, columns, right, alone=context.full)
    return Drawn([text, *grid.shapes], max(cy, grid.cy))


def _above(lead: Item, rest: Sequence[Cell], spec: Spec, box: Box, tone: Tone) -> Drawn:
    """The lead over the whole width, the others in columns under it."""
    text, cy = _lead(lead, box.share(0, 0, 1, 0.4), tone)
    used = cy + LEAD_GAP
    columns = spec.count("columns", default_columns(len(rest)))
    under = box._replace(y=box.y + used, cy=box.cy - used)
    grid = draw_grid("Points", rest, columns, under)
    return Drawn([text, *grid.shapes], used + grid.cy)


def draw(spec: Spec, box: Box, context: Context) -> Drawn:
    """The lead large, if there is one, and the other items on a grid."""
    spec.holds(Bullets)
    spec.takes("columns")
    items, tone = spec.items(".lead", ".accent", "span"), context.tone
    if len(items) > MAX_ITEMS:
        raise ComponentError(f"holds at most {MAX_ITEMS} items, not {len(items)}")
    leads = [item for item in items if item.mark == "lead"]
    rest = [cell(item, tone) for item in items if item.mark != "lead"]
    if len(leads) > 1:
        raise ComponentError("has one lead at most")
    if not leads:
        columns = spec.count("columns", default_columns(len(rest)))
        return draw_grid("Points", rest, columns, box, alone=context.full)
    if not rest:
        text, cy = _lead(leads[0], box, tone)
        return Drawn([text], cy)
    try:
        return _beside(leads[0], rest, spec, box, context)
    except ComponentError:
        # Many or long points need the full width; what does not fit there either is an error.
        return _above(leads[0], rest, spec, box, tone)
