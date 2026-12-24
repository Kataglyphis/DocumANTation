"""Draw the chip city from above, three times: its heights, its colours and its light."""

from __future__ import annotations

import base64
import random
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from itertools import pairwise, product
from pathlib import Path
from typing import NamedTuple

from md2pdfLib.film.artcraft import ArtCraftError
from md2pdfLib.film.plates import css, width
from md2pdfLib.presentation.pptx.tones import (
    ACCENT,
    DEEP,
    FOREST,
    GOLD,
    INK,
    MINT,
    MOSS,
    MUTED,
    NIGHT,
    PALE,
    PINE,
    STRONG,
)

# The board in its own units, the pixels of one unit, and the height that is drawn white.
WIDE, HIGH, UNIT, TOP = 160, 90, 48, 6.0
CAPITALS = 0.711
"""The height of a capital letter of the brand font, as a share of its size."""
Point = tuple[float, float]


def _between(a: str, b: str, share: float) -> str:
    """The colour that lies *share* of the way from *a* to *b*."""
    parts = zip(bytes.fromhex(a), bytes.fromhex(b), strict=True)
    return "".join(f"{round(x + (y - x) * share):02X}" for x, y in parts)


# Bare metal in the key light; the full gold would outshine the districts.
COPPER = _between(GOLD, INK, 0.5)


class Area(NamedTuple):
    """A box on the board."""

    x: float
    y: float
    wide: float
    high: float

    @property
    def middle(self) -> Point:
        """The point in its middle."""
        return self.x + self.wide / 2, self.y + self.high / 2


@dataclass(frozen=True)
class Lights:
    """The colours a lit district glows in, from the darkest to the brightest."""

    dark: str = DEEP
    low: str = STRONG
    high: str = ACCENT
    bright: str = GOLD
    label: str = PALE

    @property
    def ramp(self) -> tuple[str, str, str, str]:
        """The four colours of the parts, without the label's."""
        return self.dark, self.low, self.high, self.bright


class Pen:
    """Draws every shape three times: how high it is, its colour, and how it glows when lit."""

    def __init__(self, lights: Lights, seed: int = 7) -> None:
        self.lights = lights
        self.chance = random.Random(seed)
        self.shapes: dict[str, list[str]] = {"height": [], "colour": [], "light": []}

    def _add(self, shape: str, z: float, color: str, light: str) -> None:
        if not 0 <= z <= TOP:
            raise ArtCraftError(f"nothing on the board is {z:g} high; it ends at {TOP:g}")
        gray = f"{round(z / TOP * 255):02x}"
        self.shapes["height"].append(shape.format(f'fill="#{gray * 3}"'))
        self.shapes["colour"].append(shape.format(f'fill="{css(color)}"'))
        # An unlit part still covers the light of what lies under it.
        self.shapes["light"].append(shape.format(f'fill="{css(light) if light else "#000000"}"'))

    def box(self, area: Area, z: float, color: str = FOREST, light: str = "", r: float = 0) -> None:
        """A block with corners of radius *r*."""
        x, y, wide, high = (value * UNIT for value in area)
        shape = f'<rect x="{x:.1f}" y="{y:.1f}" width="{wide:.1f}" height="{high:.1f}"'
        self._add(f'{shape} rx="{r * UNIT:.1f}" {{}}/>', z, color, light)

    def round(self, at: Point, r: float, z: float, color: str = FOREST, light: str = "") -> None:
        """A round tower."""
        x, y = at[0] * UNIT, at[1] * UNIT
        self._add(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r * UNIT:.1f}" {{}}/>', z, color, light)

    def path(self, data: str, z: float, color: str = FOREST, light: str = "") -> None:
        """An outline in SVG's own words, in pixels."""
        self._add(f'<path d="{data}" {{}}/>', z, color, light)

    def outline(self, points: Sequence[Point], z: float, color: str, light: str) -> None:
        """A straight-edged shape."""
        corners = "L".join(f"{x * UNIT:.1f} {y * UNIT:.1f}" for x, y in points)
        self.path(f"M{corners}Z", z, color, light)

    def wire(self, a: Point, b: Point, wide: float, z: float, color: str, light: str) -> None:
        """A straight wire from *a* to *b*."""
        dx, dy = b[0] - a[0], b[1] - a[1]
        share = wide / 2 / ((dx * dx + dy * dy) ** 0.5 or 1)
        nx, ny = -dy * share, dx * share
        ends = [(a[0] + nx, a[1] + ny), (b[0] + nx, b[1] + ny)]
        ends += [(b[0] - nx, b[1] - ny), (a[0] - nx, a[1] - ny)]
        self.outline(ends, z, color, light)

    def label(self, words: str, at: Point, high: float, wide: float) -> None:
        """*words* from *at* on, their capitals *high*, smaller when *wide* is too narrow."""
        size = high / CAPITALS
        size *= min(1.0, wide * UNIT / width(words, size * UNIT))
        x, y = at[0] * UNIT, at[1] * UNIT
        text = words.replace("&", "&amp;").replace("<", "&lt;")
        shape = f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size * UNIT:.1f}" {{}}>{text}</text>'
        self._add(shape, 1.75, MUTED, self.lights.label)

    def light(self) -> str:
        """A light by chance, mostly from the middle of the ramp."""
        dark, low, high, bright = self.lights.ramp
        return self.chance.choice((bright, high, high, low, low, dark, dark))

    def body(self) -> str:
        """The colour of an unlit part by chance."""
        return self.chance.choice((FOREST, FOREST, MUTED, PINE))

    def sheets(self, font: Path) -> dict[str, str]:
        """The three drawings as SVG, with the TTF file *font* inside."""
        data = base64.b64encode(font.read_bytes()).decode("ascii")
        face = (
            f"@font-face{{font-family:B;src:url(data:font/ttf;base64,{data})}}text{{font-family:B}}"
        )
        cx, cy = WIDE * UNIT, HIGH * UNIT
        ground = {"height": "#040404", "colour": css(NIGHT), "light": "#000000"}
        head = f'<svg xmlns="http://www.w3.org/2000/svg" width="{cx}" height="{cy}">'
        return {
            name: f'{head}<style>{face}</style><rect width="{cx}" height="{cy}" '
            f'fill="{ground[name]}"/>{"".join(shapes)}</svg>'
            for name, shapes in self.shapes.items()
        }


def _grid(area: Area, across: int, down: int, gap: float) -> list[Area]:
    """The cells of *area*, column by column, each *gap* smaller on every side."""
    wide, high = area.wide / across, area.high / down
    return [
        Area(area.x + i * wide + gap, area.y + j * high + gap, wide - 2 * gap, high - 2 * gap)
        for i, j in product(range(across), range(down))
    ]


def _inset(area: Area, share: float) -> Area:
    """The middle of *area*, *share* of its size."""
    wide, high = area.wide * share, area.high * share
    return Area(area.middle[0] - wide / 2, area.middle[1] - high / 2, wide, high)


def blocks(pen: Pen, area: Area) -> None:
    """Many towers side by side: hardware, a data centre, memory."""
    # More of them would be a pattern and no longer towers.
    across, down = min(16, round(area.wide / 2.2)), min(6, round(area.high / 2.6))
    for cell in _grid(area, max(3, across), max(2, down), 0.14):
        pen.box(cell, pen.chance.uniform(1.4, 4.6), pen.body(), pen.light(), r=0.1)


def lines(pen: Pen, area: Area) -> None:
    """Indented lines of code: software, a script, a log."""
    indents = (0, 2, 2, 4, 4, 2, 0)
    high = area.high / len(indents)
    for row, indent in enumerate(indents):
        x, right = area.x + indent, area.x + area.wide
        while x < right - 1:
            wide = min(pen.chance.uniform(1.4, 5.2), right - x)
            part = Area(x, area.y + row * high + 0.2, wide, high * 0.72)
            pen.box(part, pen.chance.uniform(1.5, 2.9), pen.body(), pen.light(), r=0.25)
            x += wide + 0.6
            if pen.chance.random() < 0.08:
                break


def bars(pen: Pen, area: Area) -> None:
    """Rising bars under a line that they cannot pass: limits, a benchmark."""
    count = 9
    wide = area.wide / count
    for bar in range(count):
        high = (area.high - 1.6) * (0.12 + 0.88 * (bar / (count - 1)) ** 1.2)
        light = pen.lights.ramp[1 + (bar > 4) + (bar > 6)]
        part = Area(area.x + bar * wide + 0.18, area.y + area.high - high, wide - 0.36, high)
        pen.box(part, 1.4 + 0.42 * bar, FOREST, light)
    pen.box(Area(area.x, area.y + 0.4, area.wide, 0.45), 2.4, GOLD, pen.lights.bright)


def arrows(pen: Pen, area: Area) -> None:
    """Four arrows that grow: acceleration, a pipeline."""
    for step, light in enumerate(pen.lights.ramp):
        x, wide = area.x + step * area.wide / 4 + 0.4, area.wide / 4 - 1.4
        thick, bottom, middle = wide * 0.42, area.y + area.high, area.middle[1]
        arrow = [(x, area.y), (x + thick, area.y), (x + wide, middle), (x + thick, bottom)]
        arrow += [(x, bottom), (x + wide - thick, middle)]
        pen.outline(arrow, 1.8 + step * 0.9, FOREST, light)


def chips(pen: Pen, area: Area) -> None:
    """Eight chips with pins: chips, boards, parts."""
    for number, cell in enumerate(_grid(area, 4, 2, 0)):
        (x, y), half = cell.middle, min(cell.wide, cell.high) / 2 - 0.75
        for pin in range(5):
            along = -half + 0.35 + pin * (2 * half - 0.7) / 4
            for off in (-half - 0.4, half + 0.05):
                pen.box(Area(x + along - 0.12, y + off, 0.24, 0.36), 1.35, COPPER, pen.lights.high)
                pen.box(Area(x + off, y + along - 0.12, 0.36, 0.24), 1.35, COPPER, pen.lights.high)
        body, z = Area(x - half, y - half, 2 * half, 2 * half), 2.2 + 0.5 * (number * 3 % 4)
        pen.box(body, z, PINE, pen.light(), r=0.15)
        pen.box(_inset(body, 0.45), z + 0.5, MUTED, pen.lights.bright)


def network(pen: Pen, area: Area) -> None:
    """A neural network of four layers: an NPU, a model."""
    layers = [
        [
            (area.x + 1.2 + at * (area.wide - 2.4) / 3, area.y + area.high * (node + 0.5) / nodes)
            for node in range(nodes)
        ]
        for at, nodes in enumerate((3, 5, 5, 2))
    ]
    for left, right in pairwise(layers):
        for a, b in product(left, right):
            pen.wire(a, b, 0.13, 1.35, MUTED, pen.lights.low)
    for at, layer in enumerate(layers):
        for node in layer:
            pen.round(node, 0.82, 2.4 + at * 0.6, FOREST, pen.lights.ramp[max(1, at)])
            pen.round(node, 0.4, 2.7 + at * 0.6, MUTED, pen.lights.bright)


def cores(pen: Pen, area: Area) -> None:
    """Sixteen equal cores, one row higher than the other: a many-core processor."""
    for number, cell in enumerate(_grid(area, 8, 2, 0.16)):
        z, light = (2.2, pen.lights.low) if number % 2 else (3.6, pen.lights.high)
        pen.box(cell, z, FOREST, light, r=0.12)
        pen.box(_inset(cell, 0.5), z + 0.7, MUTED, pen.lights.bright)


def mixed(pen: Pen, area: Area) -> None:
    """Two large cores beside eight small ones: a phone's processor."""
    large, small = area._replace(wide=area.wide / 2), area._replace(wide=area.wide / 2)
    for cell in _grid(large, 2, 1, 0.3):
        pen.box(cell, 3.4, FOREST, pen.lights.low, r=0.15)
        pen.box(_inset(cell, 0.6), 4.2, MUTED, pen.lights.bright)
    for cell in _grid(small._replace(x=area.x + area.wide / 2), 4, 2, 0.22):
        pen.box(cell, 1.9, FOREST, pen.lights.dark)
        pen.box(_inset(cell, 0.5), 2.3, MUTED, pen.lights.high)


def words(pen: Pen, area: Area) -> None:
    """Rows of words up to a cursor: a language model, a chat, a text."""
    rows, high = 5, area.high / 5
    for row in range(rows):
        x, right = area.x, area.x + area.wide - (9 if row == rows - 1 else 0)
        while x < right - 1:
            wide = min(pen.chance.choice((1.2, 2, 2.8, 3.6)), right - x)
            part = Area(x, area.y + row * high + 0.16, wide, high * 0.8)
            z = 1.5 + 0.45 * pen.chance.randint(0, 4)
            pen.box(part, z, pen.body(), pen.light(), r=0.3)
            x += wide + 0.3
    cursor = Area(area.x + area.wide - 8.4, area.y + (rows - 1) * high, 0.9, high)
    pen.box(cursor, 4.5, MINT, pen.lights.label)


# One half of the sitting cat and its tail, in heads of its own size from the middle of its feet.
_CAT = (
    "M-2.9,0C-3.4,3 -2.2,4.6 -1.5,5.6C-2.5,6.4 -2.6,7.6 -2.4,8.4L-2.5,10.2L-1.1,9.2C-.4,9.4 .4,9.4 "
    "1.1,9.2L2.5,10.2L2.4,8.4C2.6,7.6 2.5,6.4 1.5,5.6C2.2,4.6 3.4,3 2.9,0Z"
)
_TAIL = "M2.6,.1C5.6,-.2 6.2,2.6 4.8,4.2C4.4,4.6 3.8,4.2 4.1,3.7C5,2.4 4.4,1.3 2.6,1.5Z"


def _moved(data: str, at: Point, size: float) -> str:
    """The outline *data*, whose y grows upwards, with its origin moved to *at*."""
    out = []
    for word in data.replace("C", " C ").replace("L", " L ").replace("M", "M ").split():
        if "," not in word:
            out.append(word)
            continue
        x, y = (float(value) for value in word.rstrip("Z").split(","))
        out.append(f"{(at[0] + x * size) * UNIT:.1f} {(at[1] - y * size) * UNIT:.1f}")
    return " ".join(out) + "Z"


def cat(pen: Pen, area: Area) -> None:
    """A sitting cat in the corners of a detector: computer vision."""
    size, feet = area.high / 10.6, (area.middle[0], area.y + area.high - 0.1)
    pen.path(_moved(_CAT, feet, size), 3.4, MUTED, pen.lights.high)
    pen.path(_moved(_TAIL, feet, size), 2.6, MUTED, pen.lights.high)
    for side in (-1, 1):
        eye = (feet[0] + side * 1.05 * size, feet[1] - 7.6 * size)
        pen.round(eye, 0.42 * size, 3.9, NIGHT, pen.lights.label)
        edge = feet[0] + side * 8 * size
        for end, y in ((1, area.y), (-1, area.y + area.high)):
            arm, across = 2.6, 0.42
            flat = Area(min(edge, edge - side * arm), min(y, y + end * across), arm, across)
            tall = Area(min(edge, edge - side * across), min(y, y + end * arm), across, arm)
            for part in (flat, tall):
                pen.box(part, 4.6, ACCENT, ACCENT)
        for row, column in product(range(6), range(4)):
            x = feet[0] + side * (9.4 * size + column * 1.5) - 0.55
            if area.x <= x <= area.x + area.wide - 1.1:
                high = area.high / 6
                part = Area(x, area.y + row * high + 0.15, 1.1, high - 0.4)
                pen.box(part, pen.chance.uniform(1.3, 2.9), pen.body(), pen.light())


def graph(pen: Pen, area: Area) -> None:
    """Five stations on one line that returns to its start: agents, a workflow."""
    step, low, high = (area.wide - 10) / 4, area.y + area.high * 0.72, area.y + area.high * 0.28
    stops = [(area.x + 5 + at * step, high if at % 2 else low) for at in range(5)]
    for a, b in pairwise(stops):
        pen.wire(a, b, 0.55, 1.5, COPPER, pen.lights.high)
    (left, _), (right, _) = stops[0], stops[-1]
    for a, b in pairwise([(left, low), (left, area.y + 0.2), (right, area.y + 0.2), (right, low)]):
        pen.wire(a, b, 0.4, 1.5, COPPER, pen.lights.low)
    for at, stop in enumerate(stops):
        rise = 0.35 * at
        pen.round(stop, 2.7, 2.2 + rise, FOREST, pen.lights.low)
        pen.round(stop, 1.9, 2.8 + rise, MUTED, pen.lights.high)
        pen.round(stop, 0.9, 3.3 + rise, MINT, pen.lights.bright)


KINDS: dict[str, Callable[[Pen, Area], None]] = {
    draw.__name__: draw
    for draw in (blocks, lines, bars, arrows, chips, network, cores, mixed, words, cat, graph)
}


def ground(pen: Pen, across: Sequence[Area], down: Sequence[Area]) -> None:
    """The board itself: its contacts, and wires and small parts in the streets."""
    pen.box(Area(0, 0, WIDE, HIGH), 0.25, NIGHT)
    pen.box(Area(4, 4, WIDE - 8, HIGH - 8), 0.6, PINE)
    for at in range(74):
        for y in (1.2, HIGH - 3):
            pen.box(Area(5 + at * 2.04, y, 1.1, 1.8), 0.95, COPPER)
    for at in range(39):
        for x in (1.2, WIDE - 3):
            pen.box(Area(x, 5 + at * 2.07, 1.8, 1.1), 0.95, COPPER)
    for street in across:
        for wire in range(5):
            y = street.middle[1] - 0.84 + wire * 0.42
            pen.box(street._replace(y=y, high=0.16), 0.68, COPPER)
        for _ in range(65):
            x = pen.chance.uniform(street.x, street.x + street.wide - 1)
            y = pen.chance.uniform(street.y + 0.3, street.y + street.high - 0.8)
            size = pen.chance.uniform(0.3, 0.9), pen.chance.uniform(0.25, 0.5)
            pen.box(Area(x, y, *size), pen.chance.uniform(0.9, 1.5), pen.body())
    for street in down:
        for wire in range(4):
            x = street.middle[0] - 0.7 + wire * 0.42
            pen.box(street._replace(x=x, wide=0.16), 0.68, COPPER)


def district(pen: Pen, area: Area, kind: str, words: str) -> None:
    """A plate with a frame, its drawing, and its name in front."""
    pen.box(area, 1.25, MUTED, pen.lights.low, r=0.5)
    plate = Area(area.x + 0.22, area.y + 0.22, area.wide - 0.44, area.high - 0.44)
    pen.box(plate, 1.0, MOSS, PINE, r=0.4)
    capitals = min(4.6, area.high * 0.2)
    pen.label(words, (area.x + 1.4, area.y + area.high - 1.7), capitals, area.wide - 2.8)
    inner = Area(area.x + 1.4, area.y + 1.4, area.wide - 2.8, area.high - capitals - 4.6)
    KINDS[kind](pen, inner)
