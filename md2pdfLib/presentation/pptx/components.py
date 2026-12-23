"""Draw the markers components.lua leaves in a deck; see docs/deck-components.md#how-it-works."""

from __future__ import annotations

import json
import re
import sys
from collections.abc import Sequence
from pathlib import Path
from xml.sax.saxutils import unescape

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.content import Spec, parse_spec  # noqa: E402
from md2pdfLib.presentation.pptx.context import Context  # noqa: E402
from md2pdfLib.presentation.pptx.drawing import ComponentError, Drawn  # noqa: E402
from md2pdfLib.presentation.pptx.geometry import GAP, Box, down  # noqa: E402
from md2pdfLib.presentation.pptx.pptx_common import SP_RE  # noqa: E402
from md2pdfLib.presentation.pptx.registry import component  # noqa: E402

MARKER_NAME = "Brand Component Marker"
_DESCR_RE = re.compile(r'\bdescr="([^"]*)"')
STACK_GAP = 2 * GAP


def marker_spec(sp: str) -> Spec:
    """The component a marker shape describes."""
    found = _DESCR_RE.search(sp)
    if found is None:
        raise ComponentError("a component marker carries no description")
    return parse_spec(json.loads(unescape(found.group(1), {"&quot;": '"'})))


def take_markers(xml: str) -> tuple[str, list[Spec]]:
    """A slide without its markers, and the components they describe."""
    markers = [sp for sp in SP_RE.findall(xml) if MARKER_NAME in sp]
    for marker in markers:
        xml = xml.replace(marker, "", 1)
    return xml, [marker_spec(marker) for marker in markers]


def draw(spec: Spec, box: Box, context: Context) -> Drawn:
    """Draw one component into *box*, naming it in an error."""
    try:
        return component(spec.kind)(spec, box, context)
    except ComponentError as exc:
        message = str(exc)
        if message.startswith(":::"):
            raise
        raise ComponentError(f"::: {spec.kind}: {message}") from exc


def heights(specs: Sequence[Spec], cy: int) -> list[int]:
    """How much of *cy* each component gets: ``height`` up to 1 is a share of the slide."""
    asked = [spec.number("height") for spec in specs]
    fixed = [down(value) if value < 1 else 0 for value in asked]
    weights = [0 if value < 1 else value for value in asked]
    free = cy - STACK_GAP * (len(specs) - 1) - sum(fixed)
    if free < 0 or (free == 0 and any(weights)):
        raise ComponentError("the components' heights add up to more than the slide has")
    return [
        share or int(free * weight / (sum(weights) or 1))
        for share, weight in zip(fixed, weights, strict=True)
    ]


def draw_stack(specs: Sequence[Spec], region: Box, context: Context) -> Drawn:
    """Stack components from the top, the space one leaves going to those after it."""
    drawn: list[Drawn] = []
    area, top = context.bleed, context.bleed.y
    start = region.y
    for index, spec in enumerate(specs):
        share = heights(specs[index:], region.cy)[0]
        last = index == len(specs) - 1
        floor = area.bottom if last else region.y + share + STACK_GAP // 2
        cell = context.within(area._replace(y=top, cy=floor - top))
        drawn.append(draw(spec, region._replace(cy=share), cell))
        # A component that only lies behind the others takes no room.
        step = drawn[-1].cy + STACK_GAP if drawn[-1].cy else 0
        top = region.y + step - STACK_GAP // 2 if step else top
        region = region._replace(y=region.y + step, cy=region.cy - step)
    shapes = [shape for one in drawn for shape in one.shapes]
    return Drawn(shapes, region.y - start - (STACK_GAP if shapes else 0)).around(drawn)
