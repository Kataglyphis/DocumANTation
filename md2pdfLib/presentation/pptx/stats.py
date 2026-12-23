"""Big numbers with a few words under each."""

from __future__ import annotations

import sys
from pathlib import Path

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.content import Bullets, Item, Spec, plain  # noqa: E402
from md2pdfLib.presentation.pptx.context import Context  # noqa: E402
from md2pdfLib.presentation.pptx.drawing import ComponentError, Drawn, group  # noqa: E402
from md2pdfLib.presentation.pptx.geometry import Box, down  # noqa: E402
from md2pdfLib.presentation.pptx.points import (  # noqa: E402
    COLUMN_GAP,
    TEXT_MARKS,
    cell,
    default_columns,
)
from md2pdfLib.presentation.pptx.tones import Tone  # noqa: E402
from md2pdfLib.presentation.pptx.typeset import (  # noqa: E402
    Paragraph,
    Style,
    body_style,
    largest,
    small_text,
    text_box,
    text_height,
    wrap,
)

NUMBER_MAX, NUMBER_MIN = 4400, 2000
SIZE_MAX, SIZE_MIN = 1400, 1100
ROW_GAP = down(0.05)


def _paragraphs(item: Item, tone: Tone, number: int, size: int) -> list[Paragraph]:
    color = cell(item, tone).tone.strong
    head = Style(number, color, bold=True, pitch=1.1)
    return [Paragraph(item.head, head), Paragraph(item.body, body_style(tone, size))]


def draw(spec: Spec, box: Box, context: Context) -> Drawn:
    """One number per column, all at the size at which the longest fits on one line."""
    spec.holds(Bullets)
    spec.takes("columns")
    items = spec.items(*TEXT_MARKS)
    columns = spec.count("columns", default_columns(len(items)))
    rows = [items[at : at + columns] for at in range(0, len(items), columns)]
    boxes = box.columns([1] * columns, COLUMN_GAP)
    cx = boxes[0].cx

    def on_one_line(size: int) -> bool:
        heads = (wrap(item.head, Style(size, "", bold=True), cx) for item in items)
        return all(lines is not None and len(lines) <= 1 for lines in heads)

    number = largest(NUMBER_MAX, NUMBER_MIN, on_one_line) or 0
    if not number:
        longest = max(items, key=lambda item: len(plain(item.head)))
        raise ComponentError(f"the number '{plain(longest.head)}' is too long")

    def taken(size: int) -> list[int] | None:
        out = []
        for row in rows:
            cells = [text_height(_paragraphs(i, context.tone, number, size), cx) for i in row]
            if None in cells:
                return None
            out.append(max(cy for cy in cells if cy is not None))
        return out

    def fits(size: int) -> bool:
        needed = taken(size)
        return needed is not None and sum(needed) + (len(rows) - 1) * ROW_GAP <= box.cy

    size = largest(SIZE_MAX, SIZE_MIN, fits)
    if size is None:
        raise ComponentError(f"the text does not fit at {SIZE_MIN / 100:g} pt; shorten it")
    shapes, y = [], box.y
    for row, cy in zip(rows, taken(size) or [], strict=True):
        shapes += [
            text_box(f"Number {plain(item.head)}", column._replace(y=y, cy=cy), paragraphs)
            for item, column in zip(row, boxes, strict=False)
            for paragraphs in [_paragraphs(item, context.tone, number, size)]
        ]
        y += cy + ROW_GAP
    used = y - ROW_GAP - box.y
    numbers = group("Numbers", box._replace(cy=used), shapes)
    return Drawn([numbers], used, notes=small_text(size))
