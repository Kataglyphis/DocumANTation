"""Text without boxes: a bold head over one or two sentences, and one item large as the lead."""

from __future__ import annotations

import sys
from collections.abc import Sequence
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
    positive,
    rectangle,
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
    text_box,
    text_height,
)

SIZE_MAX, SIZE_MIN = 1400, 1300
MAX_ITEMS = 6
CARD_MARKS = ("accent", "dark", "muted")
COLUMN_GAP = across(0.035)
ROW_GAP, ROW_GAP_MAX = down(0.045), down(0.085)
# A longer line is hard to read back to its start.
LINE_MAX = across(0.36)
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


def cell(item: Item, tone: Tone, *marks: str) -> Cell:
    """*item* as a text block; the mark on its head, which must be one of *marks*, colours it."""
    mark, span = item.marked(*marks), int(positive(item.attrs, "span"))
    if mark == "accent":
        return Cell(item, replace(tone, strong=tone.figure), span)
    if mark == "muted":
        return Cell(item, replace(tone, strong=tone.muted, body=tone.muted), span)
    return Cell(item, tone, span, tone.panel if mark == "dark" else "")


def _rows(cells: Sequence[Cell], columns: int) -> list[list[Cell]]:
    """Fill rows of *columns* units, a cell taking its span."""
    rows: list[list[Cell]] = [[]]
    for cell in cells:
        if not 1 <= cell.span <= columns:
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


def _row_heights(grid: Grid, size: int) -> list[int] | None:
    """The height of every row at *size*, None when a word would break."""
    out: list[int] = []
    for row in grid.rows:
        cells = [
            text_height(cell.paragraphs(size), min(box.cx, LINE_MAX))
            for cell, box in grid.place(row)
        ]
        if None in cells:
            return None
        out.append(max(cy for cy in cells if cy is not None))
    return out


def draw_grid(
    name: str,
    cells: Sequence[Cell],
    columns: int,
    box: Box,
    *,
    smallest: int = SIZE_MIN,
    equal: bool = False,
) -> Drawn:
    """*cells* on *columns* columns, *equal* or by their text, at the largest size that fits."""
    rows = _rows(cells, columns)
    spans = any(cell.span > 1 for cell in cells)
    weights = [1.0] * columns if equal or spans else _weights(rows, columns)
    grid = Grid(rows, box.columns(weights, COLUMN_GAP))
    gaps = len(rows) - 1
    for size in range(SIZE_MAX, smallest - 1, -SIZE_STEP):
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
    gap = min(ROW_GAP_MAX, spare)
    shapes: list[str] = []
    y = box.y
    for row, cy in zip(rows, taken, strict=True):
        for cell, column in grid.place(row):
            shapes += _cell(cell, Box(column.x, y, min(column.cx, LINE_MAX), cy), size)
        y += cy + gap
    used = y - gap - box.y
    frame = box._replace(cy=used)
    return Drawn([group(name, frame, shapes)] if len(shapes) > 1 else shapes, used)


def _cell(cell: Cell, box: Box, size: int) -> list[str]:
    """The text of one cell, over its panel when it has one."""
    label = plain(cell.item.head) or "Text"
    text = text_box(label, box, cell.paragraphs(size))
    if not cell.panel:
        return [text]
    return [rectangle(f"Panel {label}", box.inset(-PANEL_PADDING), fill(cell.panel)), text]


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


def _beside(lead: Item, rest: Sequence[Cell], spec: Spec, box: Box, tone: Tone) -> Drawn:
    """The lead on the left half, the others on the right."""
    text, cy = _lead(lead, box.share(0, 0, LEAD_CX, 1), tone)
    columns = int(spec.number("columns", 1 if len(rest) < 3 else 2))
    grid = draw_grid("Points", rest, columns, box.share(REST_X, 0, 1 - REST_X, 1))
    return Drawn([text, *grid.shapes], max(cy, grid.cy))


def _above(lead: Item, rest: Sequence[Cell], spec: Spec, box: Box, tone: Tone) -> Drawn:
    """The lead over the whole width, the others in columns under it."""
    text, cy = _lead(lead, box.share(0, 0, 1, 0.4), tone)
    used = cy + LEAD_GAP
    columns = int(spec.number("columns", default_columns(len(rest))))
    grid = draw_grid("Points", rest, columns, box._replace(y=box.y + used, cy=box.cy - used))
    return Drawn([text, *grid.shapes], used + grid.cy)


def draw(spec: Spec, box: Box, context: Context) -> Drawn:
    """The lead large, if there is one, and the other items on a grid."""
    spec.holds(Bullets)
    spec.takes("columns")
    items, tone = spec.items(), context.tone
    if len(items) > MAX_ITEMS:
        raise ComponentError(f"holds at most {MAX_ITEMS} items, not {len(items)}")
    leads = [item for item in items if "lead" in item.marks]
    rest = [cell(item, tone, "lead", "accent") for item in items if "lead" not in item.marks]
    if len(leads) > 1:
        raise ComponentError("has one lead at most")
    if not leads:
        columns = int(spec.number("columns", default_columns(len(rest))))
        return draw_grid("Points", rest, columns, box)
    if not rest:
        text, cy = _lead(leads[0], box, tone)
        return Drawn([text], cy)
    try:
        return _beside(leads[0], rest, spec, box, tone)
    except ComponentError:
        # Many or long points need the full width; what does not fit there either is an error.
        return _above(leads[0], rest, spec, box, tone)
