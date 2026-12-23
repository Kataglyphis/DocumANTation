"""Components side by side."""

from __future__ import annotations

import itertools
import sys
from collections.abc import Sequence
from pathlib import Path

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.content import Spec  # noqa: E402
from md2pdfLib.presentation.pptx.context import Context  # noqa: E402
from md2pdfLib.presentation.pptx.drawing import ComponentError, Drawn  # noqa: E402
from md2pdfLib.presentation.pptx.geometry import Box, across  # noqa: E402
from md2pdfLib.presentation.pptx.grounds import MARGIN, reach, text_box_on  # noqa: E402
from md2pdfLib.presentation.pptx.headings import heading_height  # noqa: E402

COLUMN_GAP = across(0.035)


def _off_grounds(boxes: Sequence[Box], drawn: Sequence[Drawn], top: int) -> list[Box]:
    """*boxes*, a margin off a neighbour's ground, their texts level with those on it at *top*."""
    grounds, side = [False, *(one.ground for one in drawn), False], MARGIN - COLUMN_GAP // 2
    if not any(grounds):
        return list(boxes)
    cells = []
    for box, left, own, right in zip(boxes, grounds, grounds[1:], grounds[2:], strict=False):
        x = box.x + (side if left else 0)
        inner = Box(x, top, box.right - (side if right else 0) - x, box.bottom - top)
        # What paints a ground keeps its own text off the edges.
        cells.append(box if own else inner)
    return cells


def draw(spec: Spec, box: Box, context: Context) -> Drawn:
    """Split *box* by each child's ``width``; the outer children may paint to the edges."""
    spec.holds(Spec)
    spec.takes()
    children = spec.all(Spec)
    if len(children) < 2:
        raise ComponentError("a row holds at least two components")
    boxes = box.columns([child.number("width") for child in children], COLUMN_GAP)
    area, added = context.bleed, dict(context.parts.added)
    edges = [area.x, *(each.x - COLUMN_GAP // 2 for each in boxes[1:]), area.right]
    areas = [area._replace(x=x, cx=end - x) for x, end in itertools.pairwise(edges)]

    def drawn_in(cells: Sequence[Box], context: Context) -> list[Drawn]:
        # A pass that is thrown away must not leave its charts in the deck.
        context.parts.added = dict(added)
        heading = max(
            heading_height(child.attrs.get("title", ""), cell.cx, context.tone)
            for child, cell in zip(children, cells, strict=True)
        )
        return [
            context.draw(child, cell, context.within(own).headed(heading))
            for child, cell, own in zip(children, cells, areas, strict=True)
        ]

    drawn = drawn_in(boxes, context)
    top = text_box_on(reach(boxes[0], context.within(areas[0])), boxes[0]).y
    cells = _off_grounds(boxes, drawn, top)
    if cells != boxes:
        drawn = drawn_in(cells, context)
    sizes = Drawn([], 0).around(drawn).sizes
    if any(one.sizes[kind] > sizes[kind] for one in drawn for kind in one.sizes):
        drawn = drawn_in(cells, context.sized(sizes))
    shapes = [shape for one in drawn for shape in one.shapes]
    used = max(cell.y + one.cy for cell, one in zip(cells, drawn, strict=True)) - box.y
    return Drawn(shapes, used).around(drawn)
