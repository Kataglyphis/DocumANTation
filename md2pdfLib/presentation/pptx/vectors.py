"""Kinds of cores to scale: one bar for each core, as long as its vectors."""

from __future__ import annotations

import math
import sys
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path
from typing import NamedTuple

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.chip_model import core_count  # noqa: E402
from md2pdfLib.presentation.pptx.content import Item, Run, Spec, Table, plain  # noqa: E402
from md2pdfLib.presentation.pptx.context import Context  # noqa: E402
from md2pdfLib.presentation.pptx.drawing import (  # noqa: E402
    ComponentError,
    Drawn,
    group,
    positive,
    rectangle,
)
from md2pdfLib.presentation.pptx.geometry import Box, points  # noqa: E402
from md2pdfLib.presentation.pptx.headings import draw_heading  # noqa: E402
from md2pdfLib.presentation.pptx.paints import bar_paint, second_paint  # noqa: E402
from md2pdfLib.presentation.pptx.polygons import corners_of, polygons  # noqa: E402
from md2pdfLib.presentation.pptx.tones import TONES, Tone, fill  # noqa: E402
from md2pdfLib.presentation.pptx.typeset import (  # noqa: E402
    Paragraph,
    Style,
    body_style,
    fit,
    largest,
    measure,
    text_at,
    text_box,
    text_height,
)

MAX_ROWS, MAX_CORES = 3, 16
# The longest vectors stand on a dark band, whatever the slide's tone.
BAND = TONES["night"]
TEXT_WIDE, BARS_FROM = 0.31, 0.34
NAME, NAME_MIN = 4400, 1800
VALUE = Style(1800, BAND.figure, bold=True, pitch=1.2)
# Half the height of a capital, in em: it centres a line of figures.
HALF_CAPITAL = 0.355
VALUE_GAP, PADDING = points(9), points(6)
PITCH, PITCH_MIN, BAR = points(11), points(4), 0.7
# What the longest bar takes at least of its room, and the shortest one at all.
LONGEST_SHARE, SHORTEST = 1 / 3, points(4)
LABEL, LABEL_GAP = 1400, points(4)


class Kind(NamedTuple):
    """One row: so many cores of a name, with vectors of a length."""

    name: tuple[Run, ...]
    cores: int
    length: float
    value: tuple[Run, ...]
    text: tuple[Run, ...] = ()


def _kinds(table: Table, unit: str) -> list[Kind]:
    """The rows of the table."""
    columns = len(table.header)
    if columns not in (2, 3):
        raise ComponentError("has the columns cores, length and, if you like, a text")
    if not 2 <= len(table.rows) <= MAX_ROWS:
        raise ComponentError(f"compares 2 or {MAX_ROWS} kinds of cores, not {len(table.rows)}")
    kinds = []
    for name, length, *text in table.rows:
        cores = core_count(name.text)
        if cores > MAX_CORES:
            raise ComponentError(f"draws {MAX_CORES} cores of a kind at most, not {cores}")
        number = positive({"length": length.text.replace(",", "")}, "length")
        value = (*length.runs, Run(f" {unit}")) if unit else length.runs
        kinds.append(Kind(name.runs, cores, number, value, _described(table.header, text)))
    return kinds


def _described(header: Sequence[Item], text: Sequence[Item]) -> tuple[Run, ...]:
    """The words of a row's third cell after the name of their column."""
    if not text or not text[0].runs:
        return ()
    label = (Run(f"{header[2].text}: "),) if header[2].text else ()
    return (*label, *text[0].runs)


def _texts(kind: Kind, name: Style, tone: Tone) -> list[Paragraph]:
    """The large name and the text under it."""
    texts = Paragraph(kind.name, name), Paragraph(kind.text, body_style(tone))
    return [text for text in texts if text.runs]


def _labels(header: Sequence[Item], box: Box, tone: Tone) -> tuple[list[str], int]:
    """The names of the first two columns over the cores and the bars, and the height they take."""
    if not any(cell.text for cell in header[:2]):
        return [], 0
    style = body_style(tone, LABEL)
    places = (0, BARS_FROM - 0.02), (BARS_FROM, 1 - BARS_FROM)
    shapes = []
    for cell, (x, cx) in zip(header, places, strict=False):
        if measure(cell.runs, style) > cx * box.cx:
            raise ComponentError(f"the column name '{cell.text}' is too long; shorten it")
        if cell.runs:
            left = box.x + round(x * box.cx)
            shapes.append(
                text_at(f"Label {cell.text}", left, box.y + style.ascent, cell.runs, style)
            )
    return shapes, style.line + LABEL_GAP


class Scale(NamedTuple):
    """What all rows share: the name's style, a bar's pitch, the lengths' scale and the height."""

    name: Style
    pitch: int
    unit: float
    row: int


def _scale(kinds: Sequence[Kind], box: Box) -> Scale:
    """The largest names and bars that *box* has room for, on the true scale of the lengths."""
    wide, room = round(TEXT_WIDE * box.cx), box.cy // len(kinds) - 2 * PADDING
    name = Style(NAME, BAND.figure, bold=True, pitch=1.12)
    for kind in kinds:
        name = fit(kind.name, name, wide, smallest=NAME_MIN)

    def high(size: int) -> int | None:
        heights = [text_height(_texts(kind, name.at(size), BAND), wide) for kind in kinds]
        return None if None in heights else max(height or 0 for height in heights)

    size = largest(name.size, NAME_MIN, lambda size: (high(size) or room + 1) <= room)
    # The last bar of a row has no gap after it.
    most = max(kind.cores for kind in kinds) - 1 + BAR
    pitch = min(PITCH, int(room / most))
    if size is None or pitch < PITCH_MIN:
        raise ComponentError("has no room for its rows; shorten the texts or give it more height=")
    bars = round((1 - BARS_FROM) * box.cx) - VALUE_GAP
    unit = min((bars - measure(kind.value, VALUE)) / kind.length for kind in kinds)
    lengths = [unit * kind.length for kind in kinds]
    if max(lengths) < LONGEST_SHARE * bars:
        raise ComponentError(
            f"'{plain(kinds[0].value)}' leaves no room for the bars; "
            "shorten unit= or give the figure more width="
        )
    if min(lengths) < SHORTEST:
        raise ComponentError("has lengths too far apart: the shortest bar would be a dot")
    row = max(high(size) or 0, math.ceil(most * pitch)) + 2 * PADDING
    return Scale(name.at(size), pitch, unit, row)


def _row(kind: Kind, row: Box, scale: Scale, tone: Tone, *, longest: bool) -> list[str]:
    """One kind of core: its texts, its bars and their length in numbers."""
    color, middle = tone.figure if longest else tone.strong, row.y + row.cy // 2
    texts, cx = _texts(kind, replace(scale.name, color=color), tone), round(TEXT_WIDE * row.cx)
    cy = text_height(texts, cx) or 0
    high = round((kind.cores - 1 + BAR) * scale.pitch)
    bar = Box(
        row.x + round(BARS_FROM * row.cx),
        middle - high // 2,
        round(scale.unit * kind.length),
        round(BAR * scale.pitch),
    )
    bars = [corners_of(bar._replace(y=bar.y + n * scale.pitch)) for n in range(kind.cores)]
    paint, value = bar_paint(tone) if longest else second_paint(tone), replace(VALUE, color=color)
    baseline = middle + round(HALF_CAPITAL * points(value.size / 100))
    return [
        text_box(plain(kind.name), Box(row.x, middle - cy // 2, cx, cy), texts),
        polygons(f"Bars {plain(kind.name)}", bars, paint, ""),
        text_at(f"Length {plain(kind.name)}", bar.right + VALUE_GAP, baseline, kind.value, value),
    ]


def draw(spec: Spec, box: Box, context: Context) -> Drawn:
    """The rows under each other; the kinds with the longest vectors are green."""
    spec.holds(Table)
    spec.takes("unit")
    table, tone = spec.table(), context.tone
    kinds = _kinds(table, spec.attrs.get("unit", ""))
    # In a row the figure starts beside its neighbour's, under the neighbour's title.
    _, rest = draw_heading("", box, context)
    labels, taken = _labels(table.header, rest, tone)
    rest = rest._replace(y=rest.y + taken, cy=rest.cy - taken)
    scale, top = _scale(kinds, rest), max(kind.length for kind in kinds)
    shapes, behind, y = labels, [], rest.y
    for kind in kinds:
        row, longest = Box(box.x, y, box.cx, scale.row), kind.length == top
        on = BAND if longest and not tone.dark else tone
        if on is not tone:
            band = row._replace(x=context.bleed.x, cx=context.bleed.cx)
            behind.append(rectangle("Band", band, fill(on.background)))
        shapes += _row(kind, row, scale, on, longest=longest)
        y += scale.row
    figure = group("Vectors", box._replace(cy=y - box.y), shapes, alt=_alt(table.header, kinds))
    return Drawn([figure], y - box.y, behind=tuple(behind))


def _alt(header: Sequence[Item], kinds: Sequence[Kind]) -> str:
    """The figure in words, for a screen reader."""
    length = header[1].text or "Length"
    rows = (
        f"{plain(kind.name)}: {plain(kind.value)}" + (f", {plain(kind.text)}" if kind.text else "")
        for kind in kinds
    )
    return f"{length} of the kinds of cores: {'; '.join(rows)}"
