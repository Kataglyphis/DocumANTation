"""Steps from left to right along one line."""

from __future__ import annotations

import sys
from pathlib import Path

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.cards import SIZE_MIN  # noqa: E402
from md2pdfLib.presentation.pptx.content import Bullets, Spec  # noqa: E402
from md2pdfLib.presentation.pptx.context import Context  # noqa: E402
from md2pdfLib.presentation.pptx.drawing import (  # noqa: E402
    ComponentError,
    Drawn,
    circle,
    line,
    stroke,
)
from md2pdfLib.presentation.pptx.geometry import Box, points  # noqa: E402
from md2pdfLib.presentation.pptx.points import (  # noqa: E402
    CARD_MARKS,
    COLUMN_GAP,
    cell,
    draw_grid,
)
from md2pdfLib.presentation.pptx.tones import fill  # noqa: E402

MAX_STEPS = 6
STATION = points(10)
STATION_NOW = points(14)
TEXT_GAP = points(10)


def draw(spec: Spec, box: Box, context: Context) -> Drawn:
    """A line with one station per step and the step's text under it."""
    spec.holds(Bullets)
    spec.takes()
    steps = [cell(item, context.tone, *CARD_MARKS) for item in spec.items()]
    cells = [step._replace(span=1, panel="") for step in steps]
    if not 2 <= len(cells) <= MAX_STEPS:
        raise ComponentError(f"has 2 to {MAX_STEPS} steps, not {len(cells)}")
    tone = context.tone
    y = box.y + STATION_NOW // 2
    text = box._replace(y=box.y + STATION_NOW + TEXT_GAP, cy=box.cy - STATION_NOW - TEXT_GAP)
    grid = draw_grid("Steps", cells, len(cells), text, smallest=SIZE_MIN, equal=True)
    starts = [column.x for column in text.columns([1] * len(cells), COLUMN_GAP)]
    track = line("Line", (box.x, y), (box.right, y), stroke(tone.outline, 2))
    stations = []
    for step, x in zip(cells, starts, strict=True):
        now = "accent" in step.item.marks
        size = STATION_NOW if now else STATION
        paint = tone.key if now else tone.mark
        ring = stroke(tone.background if tone.dark else tone.outline, 1.5)
        stations.append(circle("Station", x + size // 2, y, size, fill(paint), ring))
    return Drawn([track, *stations, *grid.shapes], grid.cy + STATION_NOW + TEXT_GAP)
