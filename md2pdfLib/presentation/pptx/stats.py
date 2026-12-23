"""Big numbers with a few words under each; the one that matters stands out by its size."""

from __future__ import annotations

import re
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import NamedTuple

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.content import Bullets, Item, Run, Spec, plain  # noqa: E402
from md2pdfLib.presentation.pptx.context import Context  # noqa: E402
from md2pdfLib.presentation.pptx.drawing import ComponentError, Drawn, group  # noqa: E402
from md2pdfLib.presentation.pptx.geometry import Box, across, down, points  # noqa: E402
from md2pdfLib.presentation.pptx.points import (  # noqa: E402
    COLUMN_GAP,
    LINE_MAX,
    TEXT_MARKS,
    cell,
    default_columns,
)
from md2pdfLib.presentation.pptx.tones import Tone  # noqa: E402
from md2pdfLib.presentation.pptx.typeset import (  # noqa: E402
    CAP_HEIGHT,
    SIZE_STEP,
    Paragraph,
    Style,
    body_style,
    measure,
    small_text,
    text_at,
    text_box,
    text_height,
)

NUMBER_MAX, NUMBER_MIN = 4400, 2000
# The number that matters against the others, whose own limit keeps it off the title.
LEAD, LEAD_MAX = 1.6, 6000
# A unit against its number, and the room before it.
UNIT, UNIT_GAP = 0.5, 0.12
SIZE_MAX, SIZE_MIN = 1400, 1100
# A number alone on its line, and the text beside it.
ALONE_MAX, BESIDE_MAX = 12000, 2400
# How far a unit or the text beside a number reaches under the baseline, in em of the number.
UNIT_DROP = 0.1
# Narrower text than this breaks after every second word.
TEXT_CX = across(0.14)
TEXT_GAP = points(3)
ROW_GAP = down(0.05)
_UNIT_RE = re.compile(r"(.*\d\S*)\s+(\D+|of \d+)", re.S)


class Stat(NamedTuple):
    """One number, its unit and the words under it."""

    item: Item
    number: tuple[Run, ...]
    unit: tuple[Run, ...]
    lead: bool

    def style(self, size: int, tone: Tone) -> Style:
        """How the number is set when the others have *size*."""
        size = min(LEAD_MAX, round(size * LEAD)) if self.lead else size
        return Style(size, cell(self.item, tone).tone.strong, bold=True, pitch=1.1)

    def unit_at(self, style: Style) -> int:
        """Where the unit starts behind a number in *style*."""
        gap = points(style.size / 100 * UNIT_GAP) if self.unit else 0
        return measure(self.number, style) + gap

    def width(self, style: Style) -> int:
        """The width of number and unit on one line."""
        return self.unit_at(style) + measure(self.unit, style.at(round(style.size * UNIT)))


def _cut(runs: Sequence[Run], start: int, end: int) -> tuple[Run, ...]:
    """The characters of *runs* from *start* to *end*, in their styles."""
    out, at = [], 0
    for run in runs:
        out.append(run._replace(text=run.text[max(0, start - at) : max(0, end - at)]))
        at += len(run.text)
    return tuple(run for run in out if run.text)


def _stats(items: Sequence[Item]) -> list[Stat]:
    """*items* as numbers; a single ``.accent`` among them is the one that matters."""
    accents = [item for item in items if item.mark == "accent"]
    lead = accents[0] if len(accents) == 1 < len(items) else None
    out = []
    for item in items:
        text = plain(item.head)
        found = _UNIT_RE.fullmatch(text)
        ends = found.end(1) if found else len(text)
        starts = found.start(2) if found else len(text)
        number, unit = _cut(item.head, 0, ends), _cut(item.head, starts, len(text))
        out.append(Stat(item, number, unit, item is lead))
    return out


class Setting(NamedTuple):
    """The sizes at which all numbers and texts fit, and the columns they stand in."""

    number: int
    text: int
    columns: list[Box]


def _columns(rows: Sequence[Sequence[Stat]], tone: Tone, size: int, box: Box) -> list[Box] | None:
    """Columns that hold the numbers at *size*, their spare width shared; None when they cannot."""
    needs = [
        max(max(stat.width(stat.style(size, tone)) for stat in column), TEXT_CX)
        for column in _by_column(rows)
    ]
    spare = box.cx - sum(needs) - COLUMN_GAP * (len(needs) - 1)
    if spare < 0:
        return None
    return box.columns([need + spare / len(needs) for need in needs], COLUMN_GAP)


def _by_column(rows: Sequence[Sequence[Stat]]) -> list[list[Stat]]:
    return [[row[n] for row in rows if n < len(row)] for n in range(len(rows[0]))]


def _text(stat: Stat, tone: Tone, size: int) -> list[Paragraph]:
    return [Paragraph(stat.item.body, body_style(cell(stat.item, tone).tone, size))]


def _heights(rows: Sequence[Sequence[Stat]], tone: Tone, setting: Setting) -> list[int] | None:
    """The height of every row, None when a word would break."""
    out = []
    for row in rows:
        texts = [
            text_height(_text(stat, tone, setting.text), min(column.cx, LINE_MAX))
            for stat, column in zip(row, setting.columns, strict=False)
        ]
        if None in texts:
            return None
        tallest = max(stat.style(setting.number, tone).line for stat in row)
        out.append(tallest + TEXT_GAP + max(cy for cy in texts if cy is not None))
    return out


def _setting(rows: Sequence[Sequence[Stat]], tone: Tone, box: Box) -> tuple[Setting, list[int]]:
    """The largest text, and with it the largest numbers, that fit *box*, and the row heights."""
    on_one_line = False
    for text in range(SIZE_MAX, SIZE_MIN - 1, -SIZE_STEP):
        for number in range(NUMBER_MAX, NUMBER_MIN - 1, -SIZE_STEP):
            columns = _columns(rows, tone, number, box)
            if columns is None:
                continue
            on_one_line = True
            setting = Setting(number, text, columns)
            taken = _heights(rows, tone, setting)
            if taken is not None and sum(taken) + (len(rows) - 1) * ROW_GAP <= box.cy:
                return setting, taken
    if not on_one_line:
        longest = max((stat for row in rows for stat in row), key=lambda s: len(plain(s.item.head)))
        raise ComponentError(f"the number '{plain(longest.item.head)}' is too long")
    raise ComponentError(f"the text does not fit at {SIZE_MIN / 100:g} pt; shorten it")


def _number(stat: Stat, x: int, baseline: int, style: Style) -> list[str]:
    """The number and its smaller unit on *baseline*."""
    name = plain(stat.item.head)
    shapes = [text_at(f"Number {name}", x, baseline, stat.number, style)]
    if stat.unit:
        small = style.at(round(style.size * UNIT))
        shapes.append(text_at(f"Unit {name}", x + stat.unit_at(style), baseline, stat.unit, small))
    return shapes


def _alone(stat: Stat, box: Box, tone: Tone) -> Drawn | None:
    """One number as high as its box with its text beside it, None when that needs more width."""
    # The number has no descenders, so only its capitals and the drop of its text take room.
    size = min(ALONE_MAX, int(box.cy / points(CAP_HEIGHT + UNIT_DROP) * 100))
    style = stat.style(size, tone)
    small = Style(max(SIZE_MAX, min(BESIDE_MAX, size // 2)), tone.strong, bold=True)
    x = box.x + stat.width(style) + COLUMN_GAP
    if size < NUMBER_MAX or x + measure(stat.item.body, small) > box.right:
        return None
    baseline = box.y + round(points(size / 100) * CAP_HEIGHT)
    used = baseline + round(points(size / 100) * UNIT_DROP) - box.y
    shapes = _number(stat, box.x, baseline, style)
    if stat.item.body:
        shapes.append(text_at("Text", x, baseline, stat.item.body, small))
    return Drawn([group("Numbers", box._replace(cy=used), shapes, alt=stat.item.text)], used)


def _shapes(stat: Stat, column: Box, baseline: int, setting: Setting, tone: Tone) -> list[str]:
    """A number on *baseline* and its text under it."""
    name = plain(stat.item.head)
    shapes = _number(stat, column.x, baseline, stat.style(setting.number, tone))
    paragraphs, cx = _text(stat, tone, setting.text), min(column.cx, LINE_MAX)
    cy = text_height(paragraphs, cx) or 0
    if cy:
        shapes.append(text_box(f"Text {name}", Box(column.x, column.y, cx, cy), paragraphs))
    return shapes


def draw(spec: Spec, box: Box, context: Context) -> Drawn:
    """The numbers of a row on one baseline, in columns as wide as they need."""
    spec.holds(Bullets)
    spec.takes("columns")
    items, tone = _stats(spec.items(*TEXT_MARKS)), context.tone
    if len(items) == 1 and (drawn := _alone(items[0], box, tone)):
        return drawn
    count = min(len(items), spec.count("columns", default_columns(len(items))))
    rows = [items[at : at + count] for at in range(0, len(items), count)]
    setting, heights = _setting(rows, tone, box)
    shapes, y = [], box.y
    for row, cy in zip(rows, heights, strict=True):
        tallest = max((stat.style(setting.number, tone) for stat in row), key=lambda s: s.size)
        top = y + tallest.line + TEXT_GAP
        for stat, column in zip(row, setting.columns, strict=False):
            place = column._replace(y=top)
            shapes += _shapes(stat, place, y + tallest.ascent, setting, tone)
        y += cy + ROW_GAP
    used = y - ROW_GAP - box.y
    alt = "; ".join(stat.item.text for row in rows for stat in row)
    numbers = group("Numbers", box._replace(cy=used), shapes, alt=alt)
    return Drawn([numbers], used, notes=small_text(setting.text))
