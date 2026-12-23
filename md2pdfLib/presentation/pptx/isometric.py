"""Solids seen from above at an angle: blocks on a plane as one freeform for each visible side."""

from __future__ import annotations

import sys
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import NamedTuple

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.paths import Point  # noqa: E402
from md2pdfLib.presentation.pptx.polygons import polygons  # noqa: E402
from md2pdfLib.presentation.pptx.pptx_common import NO_LINE  # noqa: E402
from md2pdfLib.presentation.pptx.tones import fill  # noqa: E402


class View(NamedTuple):
    """Where the plane's origin lies on the slide, and how long one unit is there, in EMU."""

    x: float
    y: float
    unit: float

    def at(self, u: float, v: float, h: float = 0) -> Point:
        """The point *u* to the right front, *v* to the left front and *h* above the plane."""
        return self.x + (u - v) * self.unit, self.y + ((u + v) / 2 - h) * self.unit


class Block(NamedTuple):
    """A rectangle on the plane, in units."""

    u: float
    v: float
    du: float
    dv: float

    def outline(self, view: View, h: float) -> list[Point]:
        """Its four corners at height *h*, from the back clockwise."""
        ends = self.u + self.du, self.v + self.dv
        plane = (self.u, self.v), (ends[0], self.v), ends, (self.u, ends[1])
        return [view.at(u, v, h) for u, v in plane]

    def silhouette(self, view: View, low: float, high: float) -> list[Point]:
        """The outer corners of the solid on it from *low* to *high*, from the back clockwise."""
        (back, right, _, left), (_, *floor) = self.outline(view, high), self.outline(view, low)
        return [back, right, *floor, left]

    def inset(self, du: float, dv: float) -> Block:
        """This block, smaller by *du* and *dv* on both of its sides."""
        return Block(self.u + du, self.v + dv, self.du - 2 * du, self.dv - 2 * dv)

    def middle(self, view: View, h: float) -> Point:
        """The middle of its top at height *h*."""
        return view.at(self.u + self.du / 2, self.v + self.dv / 2, h)


class Sides(NamedTuple):
    """The colours of a solid's three visible sides."""

    top: str
    left: str
    right: str


def solids(
    name: str,
    view: View,
    layers: Iterable[Sequence[Block]],
    low: float,
    high: float,
    colors: Sides,
    edge: str = NO_LINE,
) -> list[str]:
    """Blocks from *low* to *high*; no two blocks of a layer overlap on the slide, back first.

    *edge* is a stroke() round their tops.
    """
    layers, shapes = list(layers), []
    for layer in layers:
        tops, floors = ([block.outline(view, h) for block in layer] for h in (high, low))
        for side, color, a, b in (("left", colors.left, 3, 2), ("right", colors.right, 2, 1)):
            faces = [
                (top[a], top[b], floor[b], floor[a])
                for top, floor in zip(tops, floors, strict=True)
            ]
            shapes.append(polygons(f"{name} {side}", faces, fill(color)))
    # From above, nothing of one height hides another top.
    tops = [block.outline(view, high) for layer in layers for block in layer]
    return [*shapes, polygons(f"{name} top", tops, fill(colors.top), edge)]
