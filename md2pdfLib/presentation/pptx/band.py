"""``::: band``: a floor, a strip or a half of the slide in another tone, with components on it."""

from __future__ import annotations

import sys
from pathlib import Path

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.components import draw_stack  # noqa: E402
from md2pdfLib.presentation.pptx.content import Spec  # noqa: E402
from md2pdfLib.presentation.pptx.context import Context  # noqa: E402
from md2pdfLib.presentation.pptx.drawing import (  # noqa: E402
    ComponentError,
    Drawn,
    rectangle,
)
from md2pdfLib.presentation.pptx.geometry import SLIDE, Box  # noqa: E402
from md2pdfLib.presentation.pptx.grounds import reach, text_box_on, wishes  # noqa: E402
from md2pdfLib.presentation.pptx.tones import TONES, fill  # noqa: E402

# The first one is the default.
BAND_TONES = ("accent", "soft", "deep", "night", "white")


def draw(spec: Spec, box: Box, context: Context) -> Drawn:
    """Everything the band may paint in its tone, and its components on top."""
    spec.holds(Spec)
    spec.takes("tone")
    tone, children = TONES[spec.choice("tone", BAND_TONES)], spec.all(Spec)
    if not children:
        raise ComponentError("holds at least one component")
    area = reach(box, context)
    room = text_box_on(area, box)
    inside = draw_stack(children, room, context.on(tone).within(area))
    # On its own colour a band only keeps its texts level with those of the bands beside it.
    seen = tone != context.tone
    behind = (rectangle(f"Band {tone.name}", area, fill(tone.background)),) if seen else ()
    # Over other components a band is as high as its room, at the foot as its content.
    used = room.y - box.y + inside.cy if area.bottom >= SLIDE.bottom else box.cy
    wish = wishes(area, tone, context)
    return wish._replace(shapes=inside.shapes, cy=used, behind=behind).around([inside])
