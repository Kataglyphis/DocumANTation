"""``cards``: the older name for text blocks, whose tones are a colour or a quiet fill."""

from __future__ import annotations

import sys
from pathlib import Path

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.content import Bullets, Spec  # noqa: E402
from md2pdfLib.presentation.pptx.context import Context  # noqa: E402
from md2pdfLib.presentation.pptx.drawing import Drawn  # noqa: E402
from md2pdfLib.presentation.pptx.geometry import Box  # noqa: E402
from md2pdfLib.presentation.pptx.points import (  # noqa: E402
    CARD_MARKS,
    cell,
    default_columns,
    draw_grid,
)

SIZE_MIN = 1100


def draw(spec: Spec, box: Box, context: Context) -> Drawn:
    """Cards on a grid of ``columns``."""
    spec.holds(Bullets)
    spec.takes("columns")
    cells = [cell(item, context.tone) for item in spec.items(*CARD_MARKS)]
    columns = spec.count("columns", default_columns(len(cells)))
    return draw_grid("Cards", cells, columns, box, smallest=SIZE_MIN, alone=context.full)
