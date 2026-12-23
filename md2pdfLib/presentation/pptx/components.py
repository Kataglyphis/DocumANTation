"""Draw the markers components.lua leaves in a deck.

See docs/deck-components.md#adding-a-component.
"""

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
from md2pdfLib.presentation.pptx.geometry import Box, down  # noqa: E402
from md2pdfLib.presentation.pptx.pptx_common import SP_RE  # noqa: E402
from md2pdfLib.presentation.pptx.registry import component  # noqa: E402

MARKER_NAME = "Brand Component Marker"
_DESCR_RE = re.compile(r'\bdescr="([^"]*)"')
# The room between two components: the usual one, the most that a half-empty slide gives, and
# what a full one is left with. The usual one is no smaller than the gap inside a grid.
STACK_GAP, STACK_GAP_MAX, STACK_GAP_MIN = down(0.085), down(0.12), down(0.043)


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


def heights(specs: Sequence[Spec], cy: int, gap: int = STACK_GAP) -> list[int]:
    """How much of *cy* each component gets: ``height`` up to 1 is a share of the slide."""
    asked = [spec.number("height") for spec in specs]
    fixed = [down(value) if value < 1 else 0 for value in asked]
    weights = [0 if value < 1 else value for value in asked]
    free = cy - gap * (len(specs) - 1) - sum(fixed)
    if free < 0 or (free == 0 and any(weights)):
        raise ComponentError("the components' heights add up to more than the slide has")
    return [
        share or int(free * weight / (sum(weights) or 1))
        for share, weight in zip(fixed, weights, strict=True)
    ]


def _stacked(
    specs: Sequence[Spec], region: Box, context: Context, gap: int, before: Sequence[Drawn] = ()
) -> list[Drawn]:
    """Components from the top, *gap* apart, the space one leaves going to those after it.

    With the result of a pass *before*, each gets just the height that it used there.
    """
    drawn: list[Drawn] = []
    area, top = context.bleed, context.bleed.y
    for index, spec in enumerate(specs):
        used = before[index].cy if before else 0
        share = used or heights(specs[index:], region.cy, gap)[0]
        last = index == len(specs) - 1
        floor = area.bottom if last else region.y + share + gap // 2
        cell = context.within(area._replace(y=top, cy=floor - top))
        drawn.append(draw(spec, region._replace(cy=share), cell))
        # A component that only lies behind the others takes no room.
        step = drawn[-1].cy + gap if drawn[-1].cy else 0
        top = region.y + step - gap // 2 if step else top
        region = region._replace(y=region.y + step, cy=region.cy - step)
    return drawn


def _used(drawn: Sequence[Drawn], gap: int) -> int:
    """The height of a stack with *gap* between its components."""
    each = [one.cy for one in drawn if one.cy]
    return sum(each) + gap * max(0, len(each) - 1)


def draw_stack(specs: Sequence[Spec], region: Box, context: Context) -> Drawn:
    """Components below each other, the height that none of them needs shared by the gaps."""
    added, gap = dict(context.parts.added), STACK_GAP

    def stacked(gap: int, before: Sequence[Drawn] = ()) -> list[Drawn]:
        # A pass that is thrown away must not leave its charts in the deck.
        context.parts.added = dict(added)
        return _stacked(specs, region, context, gap, before)

    try:
        drawn = stacked(gap)
    except ComponentError:
        if len(specs) == 1:
            raise
        drawn = []
    # Large text matters more than wide gaps.
    if len(specs) > 1 and (not drawn or any(one.notes for one in drawn)):
        gap = STACK_GAP_MIN
        drawn = stacked(gap)
    gaps = sum(1 for one in drawn if one.cy) - 1
    spare = region.cy - _used(drawn, gap)
    # A few EMU come from rounding and are not worth a second pass.
    if gaps > 0 and spare // gaps > down(0.005) and gap < STACK_GAP_MAX:
        gap = min(STACK_GAP_MAX, gap + spare // gaps)
        drawn = stacked(gap, drawn)
    shapes = [shape for one in drawn for shape in one.shapes]
    return Drawn(shapes, _used(drawn, gap)).around(drawn)
