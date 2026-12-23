"""What a component does to the slide when it paints a whole part of it, up to the edges."""

from __future__ import annotations

import sys
from pathlib import Path

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.context import Context  # noqa: E402
from md2pdfLib.presentation.pptx.drawing import Drawn  # noqa: E402
from md2pdfLib.presentation.pptx.geometry import (  # noqa: E402
    LEFT,
    RIGHT,
    SLIDE,
    Box,
    across,
    down,
)
from md2pdfLib.presentation.pptx.tones import Tone  # noqa: E402

# Between the edge of a painted part and the text beside it.
MARGIN, MARGIN_Y = across(0.035), down(0.035)


def reach(box: Box, context: Context) -> Box:
    """The area a component paints: all it may, but no part of a row ends under the title."""
    area = context.bleed
    halved = area.cx < SLIDE.cx
    if halved and area.y <= 0 and area.bottom < SLIDE.bottom:
        return area._replace(y=box.y, cy=area.bottom - box.y)
    return area


def text_box_on(area: Box, box: Box) -> Box:
    """The part of *box* that keeps its text off the edges of *area* inside the slide."""
    x = box.x if area.x <= 0 else area.x + MARGIN
    right = box.right if area.right >= SLIDE.right else area.right - MARGIN
    y = max(box.y, area.y + MARGIN_Y) if area.y > 0 else box.y
    bottom = box.bottom if area.bottom >= SLIDE.bottom else min(box.bottom, area.bottom - MARGIN_Y)
    return Box(x, y, right - x, bottom - y)


def _beside(area: Box) -> Box:
    """The part of the slide next to *area*, as high as it is."""
    if area.x <= 0:
        x = area.right + MARGIN
        return area._replace(x=x, cx=RIGHT - x)
    return area._replace(x=LEFT, cx=area.x - MARGIN - LEFT)


def wishes(area: Box, tone: Tone, context: Context, *, titled: bool = True) -> Drawn:
    """What the title, the source line and the page number do when *area* is painted in *tone*.

    A text that is not *titled* to stand on the area keeps off it.
    """
    left, right = area.x <= 0, area.right >= SLIDE.right
    over, under = area.y <= 0, area.bottom >= SLIDE.bottom
    drawn = Drawn([], 0, ground=True)
    if left and right:
        drawn = drawn._replace(title=tone.title if over else "")
    elif (over or under) and not (titled and tone.title == context.tone.title):
        # The slide's lines would run across the edge, and one colour does not suit both sides.
        drawn = drawn._replace(clear=_beside(area))
    if under:
        foot = tone if left and drawn.clear is None else None
        drawn = drawn._replace(foot=foot, page=tone if right else None)
    return drawn
