"""``::: corrections``: what was said, struck through, and what is right, in large type."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path
from typing import NamedTuple

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.content import Item, Run, Spec, Table, plain, sentence  # noqa: E402
from md2pdfLib.presentation.pptx.context import Context  # noqa: E402
from md2pdfLib.presentation.pptx.drawing import (  # noqa: E402
    ComponentError,
    Drawn,
    group,
    line,
    stroke,
)
from md2pdfLib.presentation.pptx.geometry import Box, across, down, points  # noqa: E402
from md2pdfLib.presentation.pptx.tones import Tone  # noqa: E402
from md2pdfLib.presentation.pptx.typeset import (  # noqa: E402
    Paragraph,
    Style,
    body_style,
    em,
    fit,
    height_of,
    largest,
    measure,
    text_at,
    text_box,
)

MAX_ROWS = 4
# The answers share a largest size; a longer one takes less, down to the smallest.
ANSWER_MAX, ANSWER_SHARED, ANSWER_MIN = 3800, 2600, 2000
TEXT_SIZE = 1400
# What was asked, what was said and what is right; without the question the last is the widest.
WEIGHTS = {2: (1.0, 1.25), 3: (0.30, 0.2925, 0.2175)}
COLUMN_GAP = across(0.035)
HEAD_CY = down(0.05)
ROW_GAP, ROW_GAP_MAX = down(0.028), down(0.06)
# The line through an answer: its height over the baseline and its width in em, its overhang.
STRIKE_AT, STRIKE_WIDTH, STRIKE_OUT = 0.29, 0.065, across(0.005)
# A gap in the slide's colour, in em, parts the line from letters that are as bright as it.
STRIKE_GAP = 0.025
SMALL_GAP = points(9)


class Answer(NamedTuple):
    """The large words of a cell and the small ones behind them."""

    large: tuple[Run, ...]
    small: tuple[Run, ...]
    style: Style

    @property
    def width(self) -> int:
        """How wide the large words are."""
        return measure(self.large, self.style)

    @property
    def spoken(self) -> str:
        """All its words, the small ones in brackets."""
        return plain(self.large) + (f" ({plain(self.small)})" if self.small else "")

    def small_beside(self, cx: int, small: Style) -> bool:
        """Whether the small words fit behind the large ones in *cx*."""
        return bool(self.small) and self.width + SMALL_GAP + measure(self.small, small) <= cx


def _strip(runs: Sequence[Run]) -> tuple[Run, ...]:
    """*runs* without the blanks around them."""
    text = list(runs)
    if text:
        text[0] = text[0]._replace(text=text[0].text.lstrip())
        text[-1] = text[-1]._replace(text=text[-1].text.rstrip())
    return tuple(run for run in text if run.text)


def _parts(cell: Item) -> tuple[tuple[Run, ...], tuple[Run, ...]]:
    """The large words of a cell and the small ones, which are always the last."""
    runs = cell.runs
    first = next((at for at, run in enumerate(runs) if "small" in run.marks), len(runs))
    if any(run.text.strip() and "small" not in run.marks for run in runs[first:]):
        raise ComponentError(f"'{cell.text[:40]}' has words after .small, which ends an answer")
    return _strip(runs[:first]), _strip(runs[first:])


def _answer(cell: Item, name: str, color: str, cx: int, size: int) -> Answer:
    """A cell of one of the two large columns at *size*, or as large as its column allows."""
    large, small = _parts(cell)
    if not large:
        raise ComponentError(f"every row needs an answer under '{name}'")
    style = fit(large, Style(size, color, bold=True, pitch=1.2), cx, smallest=ANSWER_MIN)
    return Answer(large, small, style)


class Row(NamedTuple):
    """A question and the two answers to it."""

    question: tuple[Paragraph, ...]
    said: Answer
    right: Answer
    struck: bool

    def asked(self) -> int:
        """From the top of the question to the line that its answers stand on."""
        if not self.question:
            return 0
        # With a head it is the line under it.
        before = self.question[0].style.line if len(self.question) > 1 else 0
        return before + self.question[-1].style.ascent

    def lead(self) -> int:
        """From the top of the row to the baseline of its answers."""
        return max(self.said.style.ascent, self.right.style.ascent, self.asked())


def _small_style(tone: Tone) -> Style:
    return body_style(tone, TEXT_SIZE)


def _question(cell: Item, tone: Tone) -> tuple[Paragraph, ...]:
    """What was asked, under the name of the one who was asked."""
    head = Style(TEXT_SIZE, tone.strong, bold=True)
    parts = Paragraph(cell.head, head), Paragraph(cell.body, body_style(tone, TEXT_SIZE))
    return tuple(part for part in parts if plain(part.runs))


def _rows(table: Table, columns: Sequence[Box], tone: Tone, size: int) -> list[Row]:
    """Every row of the table with its answers at *size* or smaller."""
    rows = []
    for cells in table.rows:
        said, right = cells[-2:]
        # Only an answer has large and small words, and only what was said can be kept.
        for cell, inner in ((right, (".small",)), *((cell, ()) for cell in cells[:-2])):
            cell.check(inner=inner)
        kept = said.mark == "kept"
        said_name, right_name = (cell.text for cell in table.header[-2:])
        rows.append(
            Row(
                _question(cells[0], tone) if len(cells) > 2 else (),
                _answer(said, said_name, tone.strong if kept else tone.muted, columns[-2].cx, size),
                _answer(right, right_name, tone.figure, columns[-1].cx, size),
                not kept,
            )
        )
    return rows


def _depth(row: Row, columns: Sequence[Box], tone: Tone) -> int:
    """How far the texts of *row* reach below the baseline of its answers."""
    small, deepest = _small_style(tone), [0]
    if row.question:
        deepest.append(height_of(row.question, columns[0].cx) - row.asked())
    for answer, column in zip((row.said, row.right), columns[-2:], strict=True):
        deepest.append(em(answer.style.size, 0.22))
        if answer.small and not answer.small_beside(column.cx, small):
            cy = height_of([Paragraph(answer.small, small)], column.cx)
            deepest.append(em(answer.style.size, 0.12) + cy)
    return max(deepest)


def _answer_shapes(
    answer: Answer, column: Box, baseline: int, tone: Tone, struck: bool
) -> list[str]:
    """The large words, the line through them and the small words beside or under them."""
    name, small = plain(answer.large), _small_style(tone)
    shapes = [text_at(name, column.x, baseline, answer.large, answer.style)]
    if struck:
        pt = answer.style.size / 100
        y = baseline - em(answer.style.size, STRIKE_AT)
        ends = (column.x - STRIKE_OUT, y), (column.x + answer.width + STRIKE_OUT, y)
        gap = stroke(tone.background, pt * (STRIKE_WIDTH + 2 * STRIKE_GAP))
        ink = stroke(tone.key if tone.dark else tone.strong, pt * STRIKE_WIDTH)
        shapes += [line(f"Strike gap {name}", *ends, gap), line(f"Strike {name}", *ends, ink)]
    if answer.small_beside(column.cx, small):
        x = column.x + answer.width + SMALL_GAP
        shapes.append(text_at(f"Note {name}", x, baseline, answer.small, small))
    elif answer.small:
        y = baseline + em(answer.style.size, 0.12)
        text = [Paragraph(answer.small, small)]
        place = Box(column.x, y, column.cx, height_of(text, column.cx))
        shapes.append(text_box(f"Note {name}", place, text))
    return shapes


def _heads(table: Table, columns: Sequence[Box], tone: Tone) -> list[str]:
    """The names of the columns, one line each."""
    style, heads = Style(1200, tone.muted, pitch=1.2), []
    for cell, column in zip(table.header, columns, strict=True):
        if measure(cell.runs, style) > column.cx:
            raise ComponentError(f"the head '{cell.text}' is wider than its column; shorten it")
        if cell.text:
            at = column.x, column.y + style.ascent
            heads.append(text_at(f"Head {cell.text}", *at, cell.runs, style))
    return heads


def draw(spec: Spec, box: Box, context: Context) -> Drawn:
    """Two to four rows whose answers stand on one baseline each."""
    spec.holds(Table)
    spec.takes()
    table, tone = spec.table(".kept", inner=(".small",)), context.tone
    if len(table.header) not in WEIGHTS:
        raise ComponentError("has the columns 'asked', 'said' and 'right', or the last two")
    if not 1 <= len(table.rows) <= MAX_ROWS:
        raise ComponentError(f"holds 1 to {MAX_ROWS} rows, not {len(table.rows)}")
    for cell in table.header:
        cell.check()
    columns = box.columns(WEIGHTS[len(table.header)], COLUMN_GAP)
    room, gaps = box.cy - HEAD_CY, len(table.rows) - 1

    def heights(size: int) -> list[int]:
        rows = _rows(table, columns, tone, size)
        needed = [row.lead() + _depth(row, columns, tone) for row in rows]
        even = [max(needed)] * len(needed)
        # Rows of one height stand calmer, where there is room for it.
        return even if sum(even) + gaps * ROW_GAP <= room else needed

    def fits(size: int) -> bool:
        return sum(heights(size)) + gaps * ROW_GAP <= room

    size = largest(ANSWER_MAX, ANSWER_SHARED, fits)
    if size is None:
        raise ComponentError(
            f"{len(table.rows)} rows do not fit; shorten the texts or split the slide"
        )
    gap = min(ROW_GAP_MAX, (room - sum(heights(size))) // max(1, gaps))
    shapes, y = _heads(table, columns, tone), box.y + HEAD_CY
    rows = _rows(table, columns, tone, size)
    for number, (row, cy) in enumerate(zip(rows, heights(size), strict=True), 1):
        baseline = y + row.lead()
        if row.question:
            top = baseline - row.asked()
            place = columns[0]._replace(y=top, cy=y + cy - top)
            shapes.append(text_box(f"Question {number}", place, row.question))
        shapes += _answer_shapes(row.said, columns[-2], baseline, tone, row.struck)
        shapes += _answer_shapes(row.right, columns[-1], baseline, tone, False)
        y += cy + gap
    used = y - gap - box.y
    said = "; ".join(f"{row.said.spoken}: {row.right.spoken}" for row in rows)
    alt = f"Corrections. {sentence(said)}"
    return Drawn([group("Corrections", box._replace(cy=used), shapes, alt=alt)], used)
