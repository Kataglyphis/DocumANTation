"""The chip that chip.py explains: a board, a package and a die with two kinds of cores."""

from __future__ import annotations

import re
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import NamedTuple

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.drawing import ComponentError, stroke  # noqa: E402
from md2pdfLib.presentation.pptx.geometry import EMU_PER_POINT  # noqa: E402
from md2pdfLib.presentation.pptx.isometric import Block, Sides, View, solids  # noqa: E402
from md2pdfLib.presentation.pptx.paths import Point  # noqa: E402
from md2pdfLib.presentation.pptx.polygons import part_within, polygons  # noqa: E402
from md2pdfLib.presentation.pptx.pptx_common import NO_LINE  # noqa: E402
from md2pdfLib.presentation.pptx.tones import (  # noqa: E402
    ACCENT,
    DEEP,
    FOREST,
    MINT,
    MIST,
    MOSS,
    MUTED,
    NIGHT,
    PINE,
    SLATE,
    STRONG,
    WHITE,
    Tone,
    fill,
)

MOST_CORES = 8

# The model, in units of a tenth of the die's edge; heights count from the die's surface.
DIE = Block(0, 0, 10, 10)
PACKAGE, BOARD = DIE.inset(-0.6, -0.6), DIE.inset(-1.4, -1.4)
DIE_LOW, PACKAGE_LOW, BOARD_LOW = -0.45, -1.25, -1.7
CORE_ROWS = 2
CORE_AREA = 6.8
CORE_FROM, CORE_GAP = 0.4, 0.25
KIND_DEPTH, KIND_GAP = 3.2, 0.4
UNIT_FROM, UNIT_DEPTH, UNIT_HIGH = 7.7, 1.9, 0.2
_BESIDE = CORE_FROM + KIND_DEPTH + KIND_GAP
# The plates of the units, from the left corner round the front to the right one.
UNITS = (
    Block(CORE_FROM, UNIT_FROM, KIND_DEPTH, UNIT_DEPTH),
    Block(_BESIDE, UNIT_FROM, KIND_DEPTH, UNIT_DEPTH),
    Block(UNIT_FROM, _BESIDE, UNIT_DEPTH, KIND_DEPTH),
    Block(UNIT_FROM, CORE_FROM, UNIT_DEPTH, KIND_DEPTH),
)
CORE_FIELD = Block(CORE_FROM, CORE_FROM, CORE_AREA - CORE_GAP, 2 * KIND_DEPTH + KIND_GAP - CORE_GAP)
# The part of the die that a close-up shows.
CORES_ONLY = CORE_FIELD.inset(-CORE_FROM, -CORE_FROM)
DIE_COLORS = Sides(SLATE, MOSS, PINE)
PADS, PAD_WIDTH, WAITING_LINE = 16, 0.11, 0.13
# In points.
EDGE = 0.75


class Kind(NamedTuple):
    """How one kind of core looks: its height, its sides and the field on its top."""

    high: float
    sides: Sides
    field: str


PLAIN = Kind(0.5, Sides(WHITE, MIST, MUTED), MINT)
STRONGER = Kind(1.1, Sides(ACCENT, STRONG, PINE), STRONG)


def core_count(name: str) -> int:
    """How many cores a *name* such as "8 × X100" announces."""
    found = re.match(r"(\d+)\s*[×x]\s*\S", name)
    if found is None:
        raise ComponentError(f"'{name[:40]}' must start with its number of cores, as in 8 × X100")
    return int(found.group(1))


class Cores(NamedTuple):
    """One kind of core on the die."""

    name: str
    count: int = MOST_CORES
    waiting: bool = False


def core_layers(count: int, *, first: bool) -> list[list[Block]]:
    """*count* cores of the first or the second kind, back to front in layers that never overlap."""
    columns = count // CORE_ROWS
    along, deep = CORE_AREA / columns, KIND_DEPTH / CORE_ROWS
    v0 = CORE_FROM + (KIND_DEPTH + KIND_GAP if first else 0)
    layers: list[list[Block]] = [[] for _ in range(columns + CORE_ROWS - 1)]
    for u in range(columns):
        for v in range(CORE_ROWS):
            corner = CORE_FROM + u * along, v0 + v * deep
            layers[u + v].append(Block(*corner, along - CORE_GAP, deep - CORE_GAP))
    return layers


def core_top(view: View, cores: Cores, *, first: bool) -> Point:
    """The outer end of a kind's outermost core: the left end of the first kind, else the right."""
    each = [block for layer in core_layers(cores.count, first=first) for block in layer]
    side = 1 if first else -1
    outer = min(each, key=lambda block: side * (block.u - block.v))
    # A line to the middle of a long core would cross the one behind it.
    end = outer._replace(du=outer.dv, u=outer.u if first else outer.u + outer.du - outer.dv)
    return end.middle(view, 0 if cores.waiting else (PLAIN if first else STRONGER).high)


def unit_top(view: View, number: int) -> Point:
    """The middle of the plate of unit *number*, counted from 0."""
    return UNITS[number].middle(view, UNIT_HIGH)


def _pads(view: View) -> str:
    """The short contacts around the package."""
    low, high = BOARD.u + 0.3, PACKAGE.u - 0.1
    ends = (low, high), (-high + 10, -low + 10)
    step = 9.8 / (PADS - 1)
    places = [0.1 + n * step for n in range(PADS)]
    lines = [[view.at(p, end, PACKAGE_LOW) for end in pair] for pair in ends for p in places]
    lines += [[view.at(end, p, PACKAGE_LOW) for end in pair] for pair in ends for p in places]
    return polygons(
        "Pads", lines, ink=stroke(DEEP, PAD_WIDTH * view.unit / EMU_PER_POINT), closed=False
    )


def _cores(view: View, cores: Cores, *, first: bool, edge: str = NO_LINE) -> list[str]:
    """One kind of core; those that wait are dashed outlines on the die."""
    layers = core_layers(cores.count, first=first)
    kind, name = PLAIN if first else STRONGER, cores.name
    each = [block for layer in layers for block in layer]
    if cores.waiting:
        outlines = [block.inset(0.06, 0.06).outline(view, 0) for block in each]
        # As thin as the cores are small, or the dashes of two neighbours run together.
        ink = stroke(kind.sides.top, WAITING_LINE * view.unit / EMU_PER_POINT, dash="sysDash")
        return [polygons(f"{name} waiting", outlines, ink=ink)]
    fields = [block.inset(0.32, 0.32).outline(view, kind.high) for block in each]
    return [
        *solids(name, view, layers, 0, kind.high, kind.sides, edge),
        polygons(f"{name} fields", fields, fill(kind.field)),
    ]


def _posts(name: str, view: View, block: Block, low: float, high: float) -> str:
    """Dotted lines between two layers that are pulled apart, at the three corners in sight."""
    lines = [
        [a, b]
        for a, b in zip(block.outline(view, low)[1:], block.outline(view, high)[1:], strict=True)
    ]
    ink = stroke(MIST, PAD_WIDTH * view.unit / EMU_PER_POINT, dash="sysDash")
    return polygons(f"Posts {name}", lines, ink=ink, closed=False)


def _edge(tone: Tone) -> str:
    """The line round the dark layers, which a dark slide would swallow."""
    return stroke(MIST, EDGE) if tone.dark else NO_LINE


def draw_chip(
    view: View, kinds: Sequence[Cores], units: int, tone: Tone, lift: float = 0
) -> list[str]:
    """The board, the package, the die and what is on it; *lift* pulls the layers apart."""
    die, package, board = (view._replace(y=view.y + n * lift * view.unit) for n in (1, 2, 3))
    shapes = solids("Board", board, [[BOARD]], BOARD_LOW, PACKAGE_LOW, Sides(MINT, STRONG, PINE))
    shapes.append(_pads(board))
    layers = (
        ("Package", package, PACKAGE, PACKAGE_LOW, DIE_LOW, Sides(FOREST, PINE, MOSS)),
        ("Die", die, DIE, DIE_LOW, 0, DIE_COLORS),
    )
    for name, where, block, low, high, colors in layers:
        if lift:
            shapes.append(_posts(name, where, block, low - lift, low))
        shapes += solids(name, where, [[block]], low, high, colors, _edge(tone))
    if lift:
        shapes.append(_posts("Cores", view, CORE_FIELD, -lift, 0))
    shapes += _both_kinds(view, kinds, tone)
    if units:
        # Plates this flat never hide each other.
        shapes += solids("Units", view, [UNITS[:units]], 0, UNIT_HIGH, Sides(DEEP, PINE, NIGHT))
    return shapes


def draw_close_up(view: View, kinds: Sequence[Cores], tone: Tone) -> list[str]:
    """The cores on their part of the die and nothing else, so that they are as large as can be."""
    die = solids("Die", view, [[CORES_ONLY]], DIE_LOW, 0, DIE_COLORS, _edge(tone))
    return [*die, *_both_kinds(view, kinds, tone)]


def _both_kinds(view: View, kinds: Sequence[Cores], tone: Tone) -> list[str]:
    """All cores; the second kind stands behind the first."""
    # Without a line their tops would be holes in a slide of their own colour.
    edge = stroke(tone.outline, EDGE) if tone.background == STRONGER.sides.top else NO_LINE
    behind = _cores(view, kinds[1], first=False, edge=edge)
    return [*behind, *_cores(view, kinds[0], first=True)]


class Extent(NamedTuple):
    """How far a drawing reaches from its origin, in units: to both sides, and down."""

    half: float
    below: float

    def edge(self, inside: float, unit: float) -> float:
        """How far below the origin it starts, *inside* EMU from its left or right corner."""
        # The taller cores stand out over the edge behind them.
        return (self.half / 2 - OVER) * unit - inside / 2


# How far the tallest core rises over the origin, in units.
OVER = STRONGER.high - CORE_FROM
WHOLE = Extent(BOARD.du, BOARD.u + BOARD.du - BOARD_LOW)
CLOSE_UP = Extent(CORES_ONLY.du, CORES_ONLY.du - DIE_LOW)


def lost_part(view: View, extent: Extent, tone: Tone, way: Sequence[Point]) -> list[Point]:
    """The part of a line from the chip's top, *way*, that runs over the colours it is drawn in."""
    if extent is CLOSE_UP:
        under = CORES_ONLY.silhouette(view, DIE_LOW, 0)
    elif tone.dark:
        # A light line is lost on the light board.
        under = BOARD.silhouette(view, BOARD_LOW, PACKAGE_LOW)
    else:
        under = PACKAGE.silhouette(view, PACKAGE_LOW, DIE_LOW)
    return part_within(way, under)
