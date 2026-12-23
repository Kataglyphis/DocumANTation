"""The small title over a chart or another figure, one height for a whole row."""

from __future__ import annotations

import sys
from pathlib import Path

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.context import Context  # noqa: E402
from md2pdfLib.presentation.pptx.drawing import ComponentError  # noqa: E402
from md2pdfLib.presentation.pptx.geometry import Box, points  # noqa: E402
from md2pdfLib.presentation.pptx.tones import Tone  # noqa: E402
from md2pdfLib.presentation.pptx.typeset import (  # noqa: E402
    NATURAL_PITCH,
    Paragraph,
    Style,
    as_runs,
    text_box,
    text_height,
)

SIZE = 1200
ROOM_BELOW = points(8)


def _paragraphs(title: str, tone: Tone) -> list[Paragraph]:
    return [Paragraph(as_runs(title), Style(SIZE, tone.muted, pitch=NATURAL_PITCH))]


def heading_height(title: str, cx: int, tone: Tone) -> int:
    """The room that *title* needs over a figure *cx* wide, 0 without a title."""
    if not title:
        return 0
    cy = text_height(_paragraphs(title, tone), cx)
    if cy is None:
        raise ComponentError(f"a word of title='{title}' is wider than its figure")
    return cy + ROOM_BELOW


def draw_heading(title: str, box: Box, context: Context) -> tuple[list[str], Box]:
    """*title* at the top of *box*, and the part of *box* that is left for the figure."""
    own = heading_height(title, box.cx, context.tone)
    # Neighbours in a row start their figures at one height, whoever has the longest title.
    room = max(own, context.heading)
    rest = box._replace(y=box.y + room, cy=box.cy - room)
    if rest.cy <= 0:
        raise ComponentError(f"title='{title}' leaves no room for the figure")
    if not title:
        return [], rest
    text = _paragraphs(title, context.tone)
    return [text_box("Heading", box._replace(cy=own - ROOM_BELOW), text)], rest
