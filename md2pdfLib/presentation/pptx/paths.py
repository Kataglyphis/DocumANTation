"""Turn SVG path data into freeform PowerPoint shapes, so a figure stays editable."""

from __future__ import annotations

import math
import re
import sys
from collections.abc import Iterable, Iterator, Sequence
from pathlib import Path
from typing import NamedTuple

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.drawing import SHAPE_ID, Box, ComponentError  # noqa: E402
from md2pdfLib.presentation.pptx.pptx_common import NO_LINE, shape  # noqa: E402

# Units of one viewBox unit in the path grid; OOXML paths take whole numbers only.
SCALE = 1000

_TOKEN_RE = re.compile(r"([MLHVCSQTAZmlhvcsqtaz])|(-?(?:\d+\.?\d*|\.\d+)(?:e-?\d+)?)")
_ARGUMENTS = {"M": 2, "L": 2, "H": 1, "V": 1, "C": 6, "S": 4, "Q": 4, "T": 2, "A": 7, "Z": 0}

Point = tuple[float, float]


class Segment(NamedTuple):
    """One absolute drawing step: ``M``, ``L``, ``C`` or ``Z`` with its points."""

    kind: str
    points: tuple[Point, ...] = ()


def _commands(data: str) -> Iterator[tuple[str, list[float]]]:
    """(command, arguments) pairs, a repeated argument set repeating its command."""
    if rest := _TOKEN_RE.sub("", data).replace(",", "").strip():
        raise ComponentError(f"path data holds '{rest[:12]}'")
    command, numbers = "", []
    for letter, number in _TOKEN_RE.findall(data):
        if letter:
            if numbers:
                raise ComponentError(f"path command {command} lacks a number")
            command = letter
            if letter in "Zz":
                yield "Z", []
            continue
        if not command or command in "Zz":
            raise ComponentError("path data has a number without a command")
        numbers.append(float(number))
        if len(numbers) == _ARGUMENTS[command.upper()]:
            yield command, numbers
            numbers = []
            # A second pair after a move is a line.
            command = {"M": "L", "m": "l"}.get(command, command)
    if numbers:
        raise ComponentError(f"path command {command} lacks a number")


def _arc(start: Point, args: list[float], end: Point) -> list[Segment]:
    """An SVG arc as cubic curves of at most a quarter turn each."""
    rx, ry, turn, large, sweep = abs(args[0]), abs(args[1]), math.radians(args[2]), args[3], args[4]
    if not rx or not ry or start == end:
        return [Segment("L", (end,))]
    cos, sin = math.cos(turn), math.sin(turn)
    dx, dy = (start[0] - end[0]) / 2, (start[1] - end[1]) / 2
    px, py = cos * dx + sin * dy, cos * dy - sin * dx
    grow = math.sqrt(max(1.0, (px / rx) ** 2 + (py / ry) ** 2))
    rx, ry = rx * grow, ry * grow
    divisor = (rx * py) ** 2 + (ry * px) ** 2
    factor = math.sqrt(max(0.0, (rx * ry) ** 2 - divisor) / divisor)
    factor = -factor if bool(large) == bool(sweep) else factor
    qx, qy = factor * rx * py / ry, -factor * ry * px / rx
    cx = cos * qx - sin * qy + (start[0] + end[0]) / 2
    cy = sin * qx + cos * qy + (start[1] + end[1]) / 2
    first = math.atan2((py - qy) / ry, (px - qx) / rx)
    span = math.atan2((-py - qy) / ry, (-px - qx) / rx) - first
    if sweep and span < 0:
        span += 2 * math.pi
    elif not sweep and span > 0:
        span -= 2 * math.pi
    count = max(1, math.ceil(abs(span) / (math.pi / 2) - 1e-9))
    step = span / count
    reach = 4 / 3 * math.tan(step / 4)

    def at(angle: float, tangent: float) -> Point:
        x = rx * (math.cos(angle) - tangent * math.sin(angle))
        y = ry * (math.sin(angle) + tangent * math.cos(angle))
        return cx + cos * x - sin * y, cy + sin * x + cos * y

    angles = [first + step * i for i in range(count + 1)]
    return [
        Segment("C", (at(a, reach), at(b, -reach), at(b, 0)))
        for a, b in zip(angles, angles[1:], strict=False)
    ]


def _points(kind: str, numbers: Sequence[float], here: Point, origin: Point) -> list[Point]:
    """The absolute points of one command, whose numbers count from *origin*."""
    ox, oy = origin
    if kind == "H":
        return [(ox + numbers[0], here[1])]
    if kind == "V":
        return [(here[0], oy + numbers[0])]
    tail = numbers[5:] if kind == "A" else numbers
    return [(ox + x, oy + y) for x, y in zip(tail[::2], tail[1::2], strict=True)]


def parse_path(data: str) -> list[Segment]:
    """The absolute segments of SVG path *data*."""
    segments: list[Segment] = []
    here = begin = (0.0, 0.0)
    handle: Point | None = None
    for command, numbers in _commands(data):
        kind, relative = command.upper(), command.islower()
        if kind == "Z":
            segments.append(Segment("Z"))
            here, handle = begin, None
            continue
        points = _points(kind, numbers, here, here if relative else (0.0, 0.0))
        mirrored = here if handle is None else (2 * here[0] - handle[0], 2 * here[1] - handle[1])
        handle = None
        if kind == "A":
            segments += _arc(here, numbers, points[0])
        elif kind in "CS":
            curve = points if kind == "C" else [mirrored, *points]
            segments.append(Segment("C", tuple(curve)))
            handle = curve[1]
        elif kind in "QT":
            control = points[0] if kind == "Q" else mirrored
            segments.append(Segment("C", _raise(here, control, points[-1])))
            handle = control
        else:
            segments.append(Segment("M" if kind == "M" else "L", (points[0],)))
            begin = points[0] if kind == "M" else begin
        here = points[-1]
    if not segments or segments[0].kind != "M":
        raise ComponentError("a path starts with M")
    return segments


def _raise(start: Point, control: Point, end: Point) -> tuple[Point, Point, Point]:
    """A quadratic curve's cubic points."""
    first = (start[0] + 2 / 3 * (control[0] - start[0]), start[1] + 2 / 3 * (control[1] - start[1]))
    second = (end[0] + 2 / 3 * (control[0] - end[0]), end[1] + 2 / 3 * (control[1] - end[1]))
    return first, second, end


def geometry(data: str, width: float, height: float, *, filled: bool = True) -> str:
    """The ``<a:custGeom>`` of path *data* drawn on a *width* x *height* viewBox."""

    def points(segment: Segment) -> str:
        return "".join(
            f'<a:pt x="{round(x * SCALE)}" y="{round(y * SCALE)}"/>' for x, y in segment.points
        )

    tags = {"M": "moveTo", "L": "lnTo", "C": "cubicBezTo"}
    steps = "".join(
        "<a:close/>" if s.kind == "Z" else f"<a:{tags[s.kind]}>{points(s)}</a:{tags[s.kind]}>"
        for s in parse_path(data)
    )
    fill = "" if filled else ' fill="none"'
    return (
        "<a:custGeom><a:avLst/><a:gdLst/><a:ahLst/><a:cxnLst/>"
        '<a:rect l="0" t="0" r="r" b="b"/><a:pathLst>'
        f'<a:path w="{round(width * SCALE)}" h="{round(height * SCALE)}"{fill}>{steps}</a:path>'
        "</a:pathLst></a:custGeom>"
    )


def freeform(
    name: str, box: Box, data: str, view: tuple[float, float], fill: str, line: str = NO_LINE
) -> str:
    """Path *data* on a *view* sized grid, stretched over *box*."""
    return shape(
        shape_id=SHAPE_ID,
        name=name,
        x=box.x,
        y=box.y,
        cx=box.cx,
        cy=box.cy,
        geometry=geometry(data, *view, filled=bool(fill)),
        fill=fill or "<a:noFill/>",
        line=line,
    )


def polyline(points: Iterable[Point]) -> str:
    """Path data for an open line through *points*."""
    return "M" + "L".join(f"{x:g} {y:g}" for x, y in points)
