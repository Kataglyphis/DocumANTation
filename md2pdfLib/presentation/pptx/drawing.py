"""Native shapes in brand colours: rectangles, circles, lines, gradients and groups."""

from __future__ import annotations

import math
import sys
from collections.abc import Iterable, Mapping
from pathlib import Path
from types import MappingProxyType
from typing import NamedTuple
from xml.sax.saxutils import quoteattr

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.geometry import EMU_PER_POINT, Box  # noqa: E402
from md2pdfLib.presentation.pptx.pptx_common import (  # noqa: E402
    NO_FILL,
    NO_LINE,
    RECT_GEOMETRY,
    shape,
)
from md2pdfLib.presentation.pptx.tones import Tone, color_xml, fill  # noqa: E402

# dedupe_shape_ids() renumbers repeats, so every added shape may start from one id.
SHAPE_ID = 9700


class ComponentError(Exception):
    """Raised when a component is malformed or its text does not fit its box."""


class Framed(NamedTuple):
    """A frame on a picture, which no words of the slide may touch."""

    name: str
    box: Box
    tag: Box | None = None


_NO_SIZES: Mapping[str, int] = MappingProxyType({})


class Drawn(NamedTuple):
    """What a component drew, and what it wants from the slide around it."""

    shapes: list[str]
    cy: int
    """The height it took of its box."""
    behind: tuple[str, ...] = ()
    """Shapes that lie under the slide's title and all other components."""
    title: str = ""
    """The colour the slide's title needs on what lies behind it."""
    foot: Tone | None = None
    """The tone under the source line, when it is not the slide's."""
    page: Tone | None = None
    """The tone under the page number, when it is not the slide's."""
    notes: tuple[str, ...] = ()
    """What the build log tells the author, such as text that had to become small."""
    clear: Box | None = None
    """The part of the slide where its title and its source line stay readable, if not all of it."""
    ground: bool = False
    """Whether it paints its place up to the edges; the neighbours in a row keep off it."""
    frames: tuple[Framed, ...] = ()
    """The frames on its pictures; the slide keeps its title and the source line off them."""
    sizes: Mapping[str, int] = _NO_SIZES
    """The size of its large type by kind, which the components of a row share."""

    def around(self, others: Iterable[Drawn]) -> Drawn:
        """This drawing with the wishes of *others* that it holds; the last one wins."""
        out = self
        for other in others:
            out = out._replace(
                behind=(*out.behind, *other.behind),
                title=other.title or out.title,
                foot=other.foot or out.foot,
                page=other.page or out.page,
                notes=(*out.notes, *other.notes),
                clear=out.clear.common(other.clear)
                if out.clear and other.clear
                else other.clear or out.clear,
                frames=(*out.frames, *other.frames),
                sizes={
                    kind: min(one.sizes[kind] for one in (out, other) if kind in one.sizes)
                    for kind in (*out.sizes, *other.sizes)
                },
            )
        return out


def positive(attrs: Mapping[str, str], key: str, default: float = 1) -> float:
    """The number a div's attribute *key* holds, refusing one no layout can use."""
    raw = attrs.get(key) or default
    try:
        value = float(raw)
    except ValueError as exc:
        raise ComponentError(f"{key}={raw} is no number") from exc
    # Written this way round, "nan" and "inf" fail too.
    if not 0 < value < math.inf:
        raise ComponentError(f"{key}={raw} must be a number above zero")
    return value


def whole(attrs: Mapping[str, str], key: str, default: int = 1) -> int:
    """The whole number from 1 on that an attribute *key* holds, as a count of columns needs."""
    value = positive(attrs, key, default)
    if value != int(value):
        raise ComponentError(f"{key}={attrs[key]} must be a whole number")
    return int(value)


# Fills and lines


def stroke(
    color: str, width: float, *, dash: str = "", cap: str = "", alpha: float | None = None
) -> str:
    """An outline *width* points wide; *dash* is an OOXML preset, *cap* ``rnd`` or ``sq``."""
    attrs = f'w="{round(width * EMU_PER_POINT)}"' + (f' cap="{cap}"' if cap else "")
    dashes = f'<a:prstDash val="{dash}"/>' if dash else ""
    corner = "<a:round/>" if cap == "rnd" else '<a:miter lim="800000"/>'
    return f"<a:ln {attrs}>{fill(color, alpha)}{dashes}{corner}</a:ln>"


def gradient(stops: Iterable[tuple[float, str, float]], angle: float = 0) -> str:
    """A linear gradient of (position, colour, alpha) stops; 0 degrees runs right, 90 down."""
    colors = "".join(
        f'<a:gs pos="{round(at * 100000)}">{color_xml(color, alpha)}</a:gs>'
        for at, color, alpha in stops
    )
    direction = f'<a:lin ang="{round(angle * 60000)}" scaled="0"/>'
    return f'<a:gradFill rotWithShape="1"><a:gsLst>{colors}</a:gsLst>{direction}</a:gradFill>'


# Shapes


def rectangle(name: str, box: Box, paint: str = NO_FILL, line: str = NO_LINE) -> str:
    """A rectangle with square corners; *paint* and *line* come from fill() and stroke()."""
    return _figure(name, box, RECT_GEOMETRY, paint, line)


def rounded(name: str, box: Box, radius: int, paint: str = NO_FILL, line: str = NO_LINE) -> str:
    """A rectangle whose corners have *radius* EMU, whatever its size."""
    # roundRect measures its radius against the shorter side.
    adjust = min(50000, round(radius / min(box.cx, box.cy) * 100000))
    geometry = (
        f'<a:prstGeom prst="roundRect"><a:avLst><a:gd name="adj" fmla="val {adjust}"/>'
        "</a:avLst></a:prstGeom>"
    )
    return _figure(name, box, geometry, paint, line)


def circle(
    name: str, x: int, y: int, diameter: int, paint: str = NO_FILL, line: str = NO_LINE
) -> str:
    """A circle around the point *x*, *y*."""
    box = Box(x - diameter // 2, y - diameter // 2, diameter, diameter)
    geometry = '<a:prstGeom prst="ellipse"><a:avLst/></a:prstGeom>'
    return _figure(name, box, geometry, paint, line)


def _figure(name: str, box: Box, geometry: str, paint: str, line: str) -> str:
    return shape(
        shape_id=SHAPE_ID,
        name=name,
        x=box.x,
        y=box.y,
        cx=box.cx,
        cy=box.cy,
        geometry=geometry,
        fill=paint,
        line=line,
    )


def line(name: str, start: tuple[int, int], end: tuple[int, int], ink: str) -> str:
    """A straight connector between two points, drawn with a stroke()."""
    (x1, y1), (x2, y2) = start, end
    flips = (' flipH="1"' if x2 < x1 else "") + (' flipV="1"' if y2 < y1 else "")
    return (
        f'<p:cxnSp><p:nvCxnSpPr><p:cNvPr id="{SHAPE_ID}" name={quoteattr(name)}/>'
        f"<p:cNvCxnSpPr/><p:nvPr/></p:nvCxnSpPr><p:spPr><a:xfrm{flips}>"
        f'<a:off x="{min(x1, x2)}" y="{min(y1, y2)}"/>'
        f'<a:ext cx="{abs(x2 - x1)}" cy="{abs(y2 - y1)}"/></a:xfrm>'
        f'<a:prstGeom prst="line"><a:avLst/></a:prstGeom>{ink}</p:spPr></p:cxnSp>'
    )


def group(name: str, box: Box, shapes: Iterable[str], alt: str = "") -> str:
    """Wrap *shapes* so they move as one object in PowerPoint, with *alt* for screen readers."""
    frame = f'x="{box.x}" y="{box.y}"', f'cx="{box.cx}" cy="{box.cy}"'
    described = f" descr={quoteattr(alt)}" if alt else ""
    return (
        f'<p:grpSp><p:nvGrpSpPr><p:cNvPr id="{SHAPE_ID}" name={quoteattr(name)}{described}/>'
        "<p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr><a:xfrm>"
        f"<a:off {frame[0]}/><a:ext {frame[1]}/><a:chOff {frame[0]}/><a:chExt {frame[1]}/>"
        f"</a:xfrm></p:grpSpPr>{''.join(shapes)}</p:grpSp>"
    )


def graphic_frame(name: str, alt: str, box: Box, uri: str, content: str) -> str:
    """A ``<p:graphicFrame>`` holding a chart or a table, with *alt* for screen readers."""
    return (
        f'<p:graphicFrame><p:nvGraphicFramePr><p:cNvPr id="{SHAPE_ID}" name={quoteattr(name)} '
        f"descr={quoteattr(alt)}/><p:cNvGraphicFramePr>"
        '<a:graphicFrameLocks noGrp="1"/></p:cNvGraphicFramePr><p:nvPr/></p:nvGraphicFramePr>'
        f'<p:xfrm><a:off x="{box.x}" y="{box.y}"/><a:ext cx="{box.cx}" cy="{box.cy}"/></p:xfrm>'
        f'<a:graphic><a:graphicData uri="{uri}">{content}</a:graphicData></a:graphic>'
        "</p:graphicFrame>"
    )
