"""The detector's square frame with its name tag, the one signature of the deck."""

from __future__ import annotations

import sys
from pathlib import Path

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.drawing import group, rectangle, stroke  # noqa: E402
from md2pdfLib.presentation.pptx.geometry import SLIDE, Box, points  # noqa: E402
from md2pdfLib.presentation.pptx.tones import ACCENT, INK, fill  # noqa: E402
from md2pdfLib.presentation.pptx.typeset import (  # noqa: E402
    Paragraph,
    Style,
    as_runs,
    measure,
    text_box,
)

LINE_WIDTH = 2.7
TAG_SIZE = 1300
TAG_PADDING = points(6)
TAG_HEIGHT = 1.35


def tag_box(frame: Box, tag: str, size: int = TAG_SIZE, bounds: Box = SLIDE) -> Box:
    """Where the name tag of *frame* sits: on its top edge, inside it when *bounds* end there."""
    cx = measure(tag, Style(size, INK, bold=True)) + 2 * TAG_PADDING
    cy = points(size / 100 * TAG_HEIGHT)
    y = frame.y - cy if frame.y - cy >= bounds.y else frame.y
    return Box(max(bounds.x, min(frame.x, bounds.right - cx)), y, cx, cy)


def detector_frame(frame: Box, tag: str = "", *, size: int = TAG_SIZE, bounds: Box = SLIDE) -> str:
    """The frame, whose outer edge is *frame*, and its tag as one group."""
    name = f"Frame {tag}".strip()
    shapes = [rectangle(name, frame.inset(points(LINE_WIDTH / 2)), line=stroke(ACCENT, LINE_WIDTH))]
    if not tag:
        return shapes[0]
    box = tag_box(frame, tag, size, bounds)
    # The tag reaches into the line, or a hairline shows between the two.
    plate = box._replace(cy=box.cy + points(1))
    label = Paragraph(as_runs(tag), Style(size, INK, bold=True, pitch=1.2))
    shapes += [
        rectangle(f"Tag {tag}", plate, fill(ACCENT)),
        text_box(f"Name {tag}", box, [label], align="ctr", anchor="ctr", wrapped=False),
    ]
    top = min(frame.y, box.y)
    left = min(frame.x, box.x)
    outer = Box(left, top, max(frame.right, box.right) - left, frame.bottom - top)
    return group(name, outer, shapes, alt=f"Frame around {tag}")
