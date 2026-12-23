"""Many polygons or lines as one freeform, given where they stand on the slide."""

from __future__ import annotations

import itertools
import sys
from collections.abc import Iterable, Sequence
from pathlib import Path

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.geometry import EMU_PER_POINT, Box  # noqa: E402
from md2pdfLib.presentation.pptx.paths import Point, freeform, polyline  # noqa: E402
from md2pdfLib.presentation.pptx.pptx_common import NO_LINE  # noqa: E402


def polygons(
    name: str,
    corners: Iterable[Sequence[Point]],
    paint: str = "",
    ink: str = NO_LINE,
    *,
    closed: bool = True,
) -> str:
    """One shape for all polygons whose *corners* are given in EMU; not *closed*, they are lines."""
    each = list(corners)
    xs, ys = zip(*(point for one in each for point in one), strict=True)
    x, y = round(min(xs)), round(min(ys))
    box = Box(x, y, round(max(xs)) - x, round(max(ys)) - y)
    # Points and not EMU, which leave the range of a path's numbers.
    data = [
        polyline([((px - x) / EMU_PER_POINT, (py - y) / EMU_PER_POINT) for px, py in one])
        for one in each
    ]
    view = box.cx / EMU_PER_POINT, box.cy / EMU_PER_POINT
    return freeform(name, box, ("Z" if closed else "").join([*data, ""]), view, paint, ink)


def corners_of(box: Box) -> list[Point]:
    """The corners of *box*, clockwise from the upper left."""
    return [(box.x, box.y), (box.right, box.y), (box.right, box.bottom), (box.x, box.bottom)]


def part_within(way: Sequence[Point], corners: Sequence[Point]) -> list[Point]:
    """What a line has run, from its first point on, when it leaves the polygon at *corners*.

    The polygon is convex, its corners stand clockwise, and the first point lies in it.
    """
    out = [way[0]]
    for a, b in itertools.pairwise(way):
        share = 1.0
        for p, q in zip(corners, (*corners[1:], corners[0]), strict=True):
            before, behind = (
                (q[0] - p[0]) * (y - p[1]) - (q[1] - p[1]) * (x - p[0]) for x, y in (a, b)
            )
            if behind < 0:
                share = min(share, max(before, 0) / (max(before, 0) - behind))
        out.append((a[0] + share * (b[0] - a[0]), a[1] + share * (b[1] - a[1])))
        if share < 1:
            break
    return out
