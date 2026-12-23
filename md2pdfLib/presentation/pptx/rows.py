"""Components side by side."""

from __future__ import annotations

import itertools
import sys
from pathlib import Path

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.content import Spec  # noqa: E402
from md2pdfLib.presentation.pptx.context import Context  # noqa: E402
from md2pdfLib.presentation.pptx.drawing import ComponentError, Drawn  # noqa: E402
from md2pdfLib.presentation.pptx.geometry import Box, across  # noqa: E402
from md2pdfLib.presentation.pptx.headings import heading_height  # noqa: E402

COLUMN_GAP = across(0.035)


def draw(spec: Spec, box: Box, context: Context) -> Drawn:
    """Split *box* by each child's ``width``; the outer children may paint to the edges."""
    spec.holds(Spec)
    spec.takes()
    children = spec.all(Spec)
    if len(children) < 2:
        raise ComponentError("a row holds at least two components")
    boxes = box.columns([child.number("width") for child in children], COLUMN_GAP)
    heading = max(
        heading_height(child.attrs.get("title", ""), cell.cx, context.tone)
        for child, cell in zip(children, boxes, strict=True)
    )
    area = context.bleed
    edges = [area.x, *(each.x - COLUMN_GAP // 2 for each in boxes[1:]), area.right]
    areas = [area._replace(x=x, cx=end - x) for x, end in itertools.pairwise(edges)]
    drawn = [
        context.draw(child, cell, context.within(own).headed(heading))
        for child, cell, own in zip(children, boxes, areas, strict=True)
    ]
    shapes = [shape for one in drawn for shape in one.shapes]
    return Drawn(shapes, max(one.cy for one in drawn)).around(drawn)
