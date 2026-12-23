"""Many dots of one state as one shape, so that a hundred answers stay easy to edit."""

from __future__ import annotations

import math
import sys
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import NamedTuple

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.drawing import stroke  # noqa: E402
from md2pdfLib.presentation.pptx.geometry import EMU_PER_POINT, Box  # noqa: E402
from md2pdfLib.presentation.pptx.paths import freeform  # noqa: E402
from md2pdfLib.presentation.pptx.pptx_common import NO_LINE  # noqa: E402
from md2pdfLib.presentation.pptx.tones import MINT, STRONG, Tone, fill  # noqa: E402

# A dot against the distance to the next one.
FILLED = 0.76
RING_MIN, RING_MAX, RING_SHARE = 0.75, 2.0, 0.12
# How much of the key colour an open dot of that kind has on a light slide.
PALE = 0.45


class Look(NamedTuple):
    """The fill and the outline of a dot, the outline's width in points."""

    paint: str
    ink: str = ""
    width: float = 0


def _look(state: str, tone: Tone, diameter: float) -> Look:
    """How a dot of *state* looks: ``on``, ``near``, ``open``, ``idle``, ``key``, ``key-open``."""
    ring = min(RING_MAX, max(RING_MIN, diameter * RING_SHARE))
    # On a light slide only an outline gives a light dot enough contrast.
    edge = Look("", "", 0) if tone.dark else Look("", tone.outline, RING_MIN)
    match state:
        case "on":
            return Look(fill(tone.mark))
        case "near":
            return edge._replace(paint=fill(STRONG))
        case "open":
            return Look("", tone.muted, ring)
        case "idle":
            if tone.dark:
                return Look(fill(tone.idle), tone.muted, RING_MIN)
            return edge._replace(paint=fill(MINT))
        case "key":
            return edge._replace(paint=fill(tone.key))
        case _:
            if tone.dark:
                return Look("", tone.key, ring)
            return edge._replace(paint=fill(tone.key, PALE))


def _dot(x: float, y: float, radius: float, share: float) -> str:
    """Path data of a dot, or of its left part when *share* is below 1."""
    if share >= 1:
        arc = f"A{radius:.3f} {radius:.3f} 0 1 1"
        left, right = f"{x - radius:.3f} {y:.3f}", f"{x + radius:.3f} {y:.3f}"
        return f"M{left}{arc} {right}{arc} {left}Z"
    cut = radius * (2 * share - 1)
    half = math.sqrt(radius * radius - cut * cut)
    large = int(share > 0.5)
    return (
        f"M{x + cut:.3f} {y - half:.3f}"
        f"A{radius:.3f} {radius:.3f} 0 {large} 0 {x + cut:.3f} {y + half:.3f}Z"
    )


Center = tuple[int, int]


def dots(
    name: str, centers: Sequence[Center], diameter: int, state: str, tone: Tone, part: float = 1
) -> list[str]:
    """All dots of one *state* as one shape; of the last one only its left *part* is drawn."""
    if not centers:
        return []
    look = _look(state, tone, diameter / EMU_PER_POINT)
    half = diameter // 2
    left, top = min(x for x, _ in centers) - half, min(y for _, y in centers) - half
    right, bottom = max(x for x, _ in centers) + half, max(y for _, y in centers) + half
    box = Box(left, top, right - left, bottom - top)
    # The outline grows inwards, so that open and filled dots are equally large.
    radius = diameter / EMU_PER_POINT / 2 - look.width / 2
    data = "".join(
        _dot(
            (x - left) / EMU_PER_POINT,
            (y - top) / EMU_PER_POINT,
            radius,
            part if n == len(centers) - 1 else 1,
        )
        for n, (x, y) in enumerate(centers)
    )
    view = box.cx / EMU_PER_POINT, box.cy / EMU_PER_POINT
    ink = stroke(look.ink, look.width) if look.ink else NO_LINE
    return [freeform(name, box, data, view, look.paint, ink)]


class Field(NamedTuple):
    """Places for dots in lines of *across*, *pitch* apart."""

    x: int
    y: int
    pitch: int
    across: int

    @property
    def diameter(self) -> int:
        """The size of one dot."""
        return round(self.pitch * FILLED)

    def center(self, place: int) -> Center:
        """The middle of the dot at *place*, counted from the left and then down."""
        row, column = divmod(place, self.across)
        return (
            self.x + column * self.pitch + self.diameter // 2,
            self.y + row * self.pitch + self.diameter // 2,
        )

    def dots(self, name: str, places: Iterable[int], state: str, tone: Tone) -> list[str]:
        """The dots at *places* as one shape."""
        return dots(name, [self.center(place) for place in places], self.diameter, state, tone)

    def width(self) -> int:
        """From the first dot of a line to its last."""
        return (self.across - 1) * self.pitch + self.diameter

    def height(self, count: int) -> int:
        """The height of *count* dots."""
        return (math.ceil(count / self.across) - 1) * self.pitch + self.diameter
