"""``::: lanes``: how often everyone else finishes while the slowest finishes once."""

from __future__ import annotations

import math
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import NamedTuple

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.content import Spec, Table  # noqa: E402
from md2pdfLib.presentation.pptx.context import Context  # noqa: E402
from md2pdfLib.presentation.pptx.drawing import (  # noqa: E402
    ComponentError,
    Drawn,
    group,
    stroke,
)
from md2pdfLib.presentation.pptx.geometry import (  # noqa: E402
    EMU_PER_POINT,
    Box,
    points,
)
from md2pdfLib.presentation.pptx.headings import draw_heading  # noqa: E402
from md2pdfLib.presentation.pptx.paints import marked_rows  # noqa: E402
from md2pdfLib.presentation.pptx.paths import freeform  # noqa: E402
from md2pdfLib.presentation.pptx.pictures import focus_point  # noqa: E402
from md2pdfLib.presentation.pptx.tones import Tone  # noqa: E402
from md2pdfLib.presentation.pptx.typeset import Style, measure, middle_baseline, text_at  # noqa: E402
from md2pdfLib.presentation.pptx.values import Value, amount  # noqa: E402

MAX_LANES = 6
# With less between the slowest and the fastest, bars say it better.
SPREAD_MIN = 2
TEXT = 1400
# The share of the width that the names may take, with their values beside a film.
NAMES_MAX, NAME_SPACE = 0.4, points(14)
PITCH_MIN, PITCH_MAX = points(24), points(37)
FILM_PITCH_MAX = points(65)
THICK, FILM_THICK = 0.78, 0.86
GAP, RADIUS, PAD = points(3), points(3), points(6)
# The colour of the lane frames its pictures; a narrower picture shows nothing.
FRAME, PICTURE_MIN = points(1.5), points(20)
# Less of a block than this is no more than a dirty edge.
REST_MIN = points(9)


class Lane(NamedTuple):
    """One row of the table and how it is painted."""

    name: str
    value: Value
    paint: str
    ink: str
    """The colour of the words on the paint."""
    strong: bool


def _parse_lanes(spec: Spec, tone: Tone) -> list[Lane]:
    header, *rows = spec.table().texts()
    if len(header) != 2:
        raise ComponentError("needs two columns: the names and one value for each")
    if not 2 <= len(rows) <= MAX_LANES:
        raise ComponentError(f"draws 2 to {MAX_LANES} lanes, not {len(rows)}")
    values = [amount(cell, name) for name, cell in rows]
    slowest = max(value.number for value in values)
    if slowest < SPREAD_MIN * min(value.number for value in values):
        raise ComponentError("the slowest takes less than twice the fastest; use ::: chart")
    names = [name for name, _ in rows]
    looks = marked_rows(spec, {name: name for name in names}, tone)
    return [
        Lane(name, value, *looks.look(name), name in looks.marked)
        for name, value in zip(names, values, strict=True)
    ]


def _block(x: float, cx: float, cy: float, *, whole: bool = True) -> str:
    """Path data in points of one block; one that is not whole stays open at its right end."""
    r = RADIUS / EMU_PER_POINT
    corner = f"A{r} {r} 0 0 1"
    left = f"L{x + r} {cy}{corner} {x} {cy - r}L{x} {r}{corner} {x + r} 0"
    if not whole:
        return f"M{x + cx} {cy}{left}L{x + cx} 0"
    right = f"L{x + cx - r} 0{corner} {x + cx} {r}L{x + cx} {cy - r}{corner} {x + cx - r} {cy}"
    return f"M{x + cx - r} {cy}{left}{right}Z"


def _shape(name: str, bar: Box, data: str, paint: str, ink: str = "") -> str:
    view = bar.cx / EMU_PER_POINT, bar.cy / EMU_PER_POINT
    return freeform(name, bar, data, view, paint, ink)


def _blocks(lane: Lane, bar: Box, slowest: float, tone: Tone) -> tuple[list[str], list[Box]]:
    """The finished blocks as one shape, the one that is not done yet as another, and all boxes."""
    # The gap behind the last block lies outside the lane, so all lanes end at one time.
    each = (bar.cx + GAP) * lane.value.number / slowest
    done = math.floor(slowest / lane.value.number + 1e-9)
    boxes = [Box(bar.x + round(n * each), bar.y, round(each) - GAP, bar.cy) for n in range(done)]
    unit, high = each / EMU_PER_POINT, bar.cy / EMU_PER_POINT
    data = "".join(_block(n * unit, unit - GAP / EMU_PER_POINT, high) for n in range(done))
    finished = bar._replace(cx=boxes[-1].right - bar.x)
    shapes = [_shape(f"{lane.name}: {done} done", finished, data, lane.paint)]
    rest = bar._replace(x=bar.x + round(done * each), cx=bar.cx - round(done * each))
    if rest.cx >= REST_MIN:
        ink = stroke(tone.mark, 1, dash="dash")
        started = _block(0, rest.cx / EMU_PER_POINT, high, whole=False)
        shapes.append(_shape(f"{lane.name}: not done", rest, started, "", ink))
    return shapes, boxes


class Setting(NamedTuple):
    """Where the lanes stand."""

    bar: Box
    """The first lane."""
    pitch: int
    """From one lane to the next."""


def _measure(lanes: Sequence[Lane], box: Box, unit: str, *, film: bool) -> Setting:
    """The places of the lanes beside their names; a film has the values there too."""
    bold = Style(TEXT, "", bold=True)
    names = max(measure(lane.name, Style(TEXT, "", bold=lane.strong)) for lane in lanes)
    values = max(measure(lane.value.with_unit(unit), bold) for lane in lanes)
    side = names + NAME_SPACE + (values + NAME_SPACE if film else 0)
    if side > box.cx * NAMES_MAX:
        raise ComponentError("the names need too much of the width; shorten them")
    pitch = min(FILM_PITCH_MAX if film else PITCH_MAX, box.cy // len(lanes))
    if pitch < PITCH_MIN:
        raise ComponentError("the lanes need more height; give it a larger height=")
    thick = FILM_THICK if film else THICK
    bar = Box(box.x + side, box.y, box.cx - side, round(pitch * thick))
    fastest, slowest = (each(lanes, key=lambda lane: lane.value.number) for each in (min, max))
    shortest = round((bar.cx + GAP) * fastest.value.number / slowest.value.number) - GAP
    needed = PICTURE_MIN if film else measure(fastest.value.with_unit(unit), bold) + 2 * PAD
    if shortest < needed:
        raise ComponentError(
            f"the blocks of '{fastest.name}' are too narrow for "
            f"{'a picture' if film else 'their value'}; make the figure wider or use ::: chart"
        )
    return Setting(bar, pitch)


def draw(spec: Spec, box: Box, context: Context) -> Drawn:
    """One lane per row, as long as the slowest value and cut into blocks of its own."""
    spec.holds(Table)
    spec.takes("title", "unit", "highlight", "quiet", "film", "focus")
    tone, unit = context.tone, spec.attrs.get("unit", "")
    lanes = _parse_lanes(spec, tone)
    path = spec.attrs.get("film")
    if "focus" in spec.attrs and not path:
        raise ComponentError("focus= needs film=, the picture that it belongs to")
    if not spec.attrs.get("title"):
        raise ComponentError("needs title=, which says what a block is: 'One block is one picture'")
    heading, area = draw_heading(spec.attrs["title"], box, context)
    first, pitch = _measure(lanes, area, unit, film=bool(path))
    slowest = max(lane.value.number for lane in lanes)
    focus = focus_point(spec.attrs.get("focus"))
    shapes = []
    for number, lane in enumerate(lanes):
        bar = first._replace(y=first.y + number * pitch)
        baseline = middle_baseline(bar.y + bar.cy // 2, TEXT)
        style = Style(TEXT, tone.figure if lane.strong else tone.body, bold=lane.strong)
        shapes.append(text_at(f"Name {lane.name}", area.x, baseline, lane.name, style))
        blocks, boxes = _blocks(lane, bar, slowest, tone)
        shapes += blocks
        value = lane.value.with_unit(unit)
        if path:
            picture = context.picture(path)
            shapes += [
                picture.placed(each.inset(FRAME), focus).xml(decorative=True) for each in boxes
            ]
            style = Style(TEXT, tone.figure if lane.strong else tone.strong, bold=True)
            x = bar.x - NAME_SPACE
            shapes.append(text_at("Value", x, baseline, value, style, align="r"))
        else:
            style = Style(TEXT, lane.ink, bold=True)
            shapes.append(text_at("Value", bar.x + PAD, baseline, value, style))
    cy = (len(lanes) - 1) * pitch + first.cy
    alt = "; ".join(f"{lane.name}: {lane.value.with_unit(unit)}" for lane in lanes)
    figure = group("Lanes", area._replace(cy=cy), shapes, alt=f"Lanes. {alt}.")
    return Drawn([*heading, figure], area.y - box.y + cy)
