"""``::: {.chart .stack}``: the parts of a sum as one bar of true length, the sum above it."""

from __future__ import annotations

import itertools
import math
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import NamedTuple

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.content import Run, Spec, Table  # noqa: E402
from md2pdfLib.presentation.pptx.context import Context  # noqa: E402
from md2pdfLib.presentation.pptx.drawing import (  # noqa: E402
    ComponentError,
    Drawn,
    group,
    line,
    rectangle,
    stroke,
)
from md2pdfLib.presentation.pptx.geometry import SLIDE_CY, Box, points  # noqa: E402
from md2pdfLib.presentation.pptx.headings import draw_heading  # noqa: E402
from md2pdfLib.presentation.pptx.paints import (  # noqa: E402
    bar_paint,
    quiet_paint,
    second_paint,
)
from md2pdfLib.presentation.pptx.tones import Tone  # noqa: E402
from md2pdfLib.presentation.pptx.typeset import (  # noqa: E402
    Paragraph,
    Style,
    body_style,
    measure,
    text_at,
    text_box,
    text_height,
)
from md2pdfLib.presentation.pptx.values import Value, amount, chosen, in_full  # noqa: E402

# The bar grows with its room.
BAR_SHARE, BAR_MIN, BAR_MAX = 0.22, points(26), points(48)
NUMBER, TOTAL, TOTAL_NOTE = 1800, 2800, 1600
# From the bar to the line that spans it, and to the words under it.
SPAN_GAP, LABEL_GAP = points(7), points(9)
LABEL_SPACE, TOTAL_GAP = points(14), points(10)
MAX_COLUMNS = 2


class Part(NamedTuple):
    """One row of the table: its name and a value in every unit."""

    name: str
    values: tuple[Value, ...]

    def runs(self, units: Sequence[str], tone: Tone) -> tuple[Run, ...]:
        """The values side by side, only the first one strong."""
        first, *others = (
            value.with_unit(unit) for value, unit in zip(self.values, units, strict=True)
        )
        rest = "".join(f"   {text}" for text in others)
        return Run(first, bold=True), *([Run(rest, color=tone.muted)] if rest else [])


def _decimals(value: Value) -> int:
    return len(value.text.partition(".")[2])


def _checked(parts: Sequence[Part], total: Part) -> tuple[str, ...]:
    """Refuse a total that its parts do not add up to; a rounded one gets a note."""
    notes = []
    for column, value in enumerate(total.values):
        numbers = [part.values[column] for part in parts]
        decimals = max(map(_decimals, [value, *numbers]))
        found = round(sum(each.number for each in numbers), decimals)
        difference = round(abs(found - value.number), decimals)
        said = f"'{total.name}' says {value.text}, but the parts add up to {in_full(found)}"
        # Only decimals are a sign of rounding; whole numbers have to add up.
        if difference > (len(parts) / 2 * 10**-decimals if decimals else 0):
            raise ComponentError(f"the last row of a stack is the sum: {said}")
        if difference:
            notes.append(f"{said}, which is right only for rounded numbers")
    return tuple(notes)


def _parse(spec: Spec) -> tuple[list[Part], Part, list[str]]:
    """The parts, their total from the last row, and a unit for every column."""
    header, *rows = spec.table().texts()
    if not 2 <= len(header) <= MAX_COLUMNS + 1 or len(rows) < 3:
        raise ComponentError("a stack takes two or more parts, their total and 1 or 2 columns")
    units = [unit.strip() for unit in spec.attrs.get("unit", "").split(",")]
    units = units * (len(header) - 1) if len(units) == 1 else units
    if len(units) != len(header) - 1:
        raise ComponentError(f"unit={spec.attrs['unit']} does not fit {len(header) - 1} columns")
    *parts, total = (Part(row[0], tuple(amount(cell, row[0]) for cell in row[1:])) for row in rows)
    return parts, total, units


class Label(NamedTuple):
    """The words of a part, starting or ending where the part does."""

    box: Box
    align: str
    paragraphs: list[Paragraph]


def _label(part: Part, bar: Box, area: Box, limit: int, units: Sequence[str], tone: Tone) -> Label:
    """The label of *part* under its *bar*, left of the x *limit*."""
    paragraphs = [
        Paragraph(part.runs(units, tone), Style(NUMBER, tone.strong, pitch=1.2)),
        Paragraph((Run(part.name),), body_style(tone)),
    ]
    # A little more than measured, so that a rounded width breaks no word.
    natural = max(measure(runs, style) for runs, style, _ in paragraphs) + points(1)
    for align, room in (("l", limit - bar.x), ("r", min(bar.right, limit) - area.x)):
        cx = min(natural, room)
        cy = text_height(paragraphs, cx)
        # The number stays on one line, the name may take two.
        if cy is not None and cy <= paragraphs[0].style.line + 2 * paragraphs[1].style.line:
            x = bar.x if align == "l" else min(bar.right, limit) - cx
            return Label(Box(x, area.y, cx, cy), align, paragraphs)
    raise ComponentError(f"no room for '{part.name}' under its part; shorten it or use a table")


def _paints(parts: Sequence[Part], spec: Spec, tone: Tone) -> list[str]:
    """One fill for every part, the highlighted ones strong or all in turns."""
    highlight = chosen(spec.attrs.get("highlight", ""), [part.name for part in parts])
    if highlight:
        return [bar_paint(tone) if part.name in highlight else quiet_paint(tone) for part in parts]
    turns = itertools.cycle((bar_paint(tone), second_paint(tone), quiet_paint(tone)))
    return [paint for _, paint in zip(parts, turns, strict=False)]


def _total(total: Part, units: Sequence[str], bar: Box, tone: Tone) -> list[str]:
    """The sum at the right over a line as long as the bar."""
    first, *others = (v.with_unit(unit) for v, unit in zip(total.values, units, strict=True))
    note = Style(TOTAL_NOTE, tone.body)
    texts = [(total.name, note), (first, Style(TOTAL, tone.figure, bold=True))]
    texts += [(text, note) for text in others]
    if sum(measure(*each) for each in texts) + TOTAL_GAP * (len(texts) - 1) > bar.cx:
        raise ComponentError(f"'{total.name}' is too long to stand over the bar; shorten it")
    baseline, x, shapes = bar.y - SPAN_GAP - points(8), bar.right, []
    for text, style in reversed(texts):
        shapes.append(text_at(f"Total {text}", x, baseline, text, style, align="r"))
        x -= measure(text, style) + TOTAL_GAP
    ink, y, tick = stroke(tone.muted, 1), bar.y - SPAN_GAP, SPAN_GAP // 2
    return [
        *shapes,
        line("Span", (bar.x, y), (bar.right, y), ink),
        *(line("Span end", (x, y - tick), (x, y + tick), ink) for x in (bar.x, bar.right)),
    ]


def _pieces(parts: Sequence[Part], bar: Box) -> list[Box]:
    """The *bar* cut at the true lengths of its *parts*."""
    # Neighbours share their rounded edge, so the parts end exactly where the bar does.
    whole = sum(part.values[0].number for part in parts)
    ends = itertools.accumulate((part.values[0].number / whole for part in parts), initial=0.0)
    edges = [bar.x + round(end * bar.cx) for end in ends]
    return [bar._replace(x=a, cx=b - a) for a, b in itertools.pairwise(edges)]


def _alt(parts: Sequence[Part], units: Sequence[str]) -> str:
    """Every part with its values, for a reader who does not see the bar."""
    said = [
        ", ".join(v.with_unit(unit) for v, unit in zip(part.values, units, strict=True))
        for part in parts
    ]
    names = [part.name for part in parts]
    return "One bar. " + "; ".join(f"{a}: {b}" for a, b in zip(names, said, strict=True))


def draw_stack_bar(spec: Spec, box: Box, context: Context) -> Drawn:
    """The parts side by side at their true lengths, each named under it."""
    spec.holds(Table)
    spec.takes("title", "unit", "highlight", ".stack")
    tone, (parts, total, units) = context.tone, _parse(spec)
    notes = _checked(parts, total)
    heading, area = draw_heading(spec.attrs.get("title", ""), box, context)
    top = Style(TOTAL, "", pitch=1.1).line + SPAN_GAP
    thick = max(BAR_MIN, min(BAR_MAX, round(area.cy * BAR_SHARE)))
    bar = Box(area.x, area.y + top, area.cx, thick)
    under = area._replace(y=bar.bottom + LABEL_GAP)
    pieces = _pieces(parts, bar)
    labels: list[Label] = []
    limit = area.right
    for part, piece in reversed(list(zip(parts, pieces, strict=True))):
        labels.insert(0, _label(part, piece, under, limit, units, tone))
        limit = labels[0].box.x - LABEL_SPACE
    shapes = _total(total, units, bar, tone)
    for part, piece, paint, label in zip(
        parts, pieces, _paints(parts, spec, tone), labels, strict=True
    ):
        shapes.append(rectangle(part.name, piece, paint, line=""))
        if label.align == "r":
            x = piece.x + piece.cx // 2
            ends_at = (x, bar.bottom + LABEL_GAP)
            shapes.append(line("Leader", (x, bar.bottom), ends_at, stroke(tone.muted, 1)))
        shapes.append(
            text_box(f"Label {part.name}", label.box, label.paragraphs, align=label.align)
        )
    used = max(label.box.bottom for label in labels) - area.y
    if used > area.cy:
        needed = math.ceil((area.y + used - box.y) / SLIDE_CY * 100) / 100
        raise ComponentError(f"the bar and its labels need more room; set height={needed}")
    alt = _alt([*parts, total], units)
    figure = group("Stack", area._replace(cy=used), shapes, alt=alt)
    return Drawn([*heading, figure], area.y + used - box.y, notes=notes)
