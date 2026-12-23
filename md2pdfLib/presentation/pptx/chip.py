"""A chip seen from above at an angle, with a text for each kind of core and each other unit."""

from __future__ import annotations

import itertools
import math
import sys
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path
from typing import NamedTuple

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.chip_model import (  # noqa: E402
    CLOSE_UP,
    CORE_ROWS,
    MOST_CORES,
    OVER,
    WHOLE,
    Cores,
    Extent,
    core_count,
    core_top,
    draw_chip,
    draw_close_up,
    lost_part,
    unit_top,
)
from md2pdfLib.presentation.pptx.columns import text_columns  # noqa: E402
from md2pdfLib.presentation.pptx.content import Bullets, Item, Spec, plain  # noqa: E402
from md2pdfLib.presentation.pptx.context import Context  # noqa: E402
from md2pdfLib.presentation.pptx.drawing import (  # noqa: E402
    ComponentError,
    Drawn,
    circle,
    group,
    stroke,
)
from md2pdfLib.presentation.pptx.geometry import Box, across, points  # noqa: E402
from md2pdfLib.presentation.pptx.isometric import View  # noqa: E402
from md2pdfLib.presentation.pptx.paths import Point  # noqa: E402
from md2pdfLib.presentation.pptx.polygons import polygons  # noqa: E402
from md2pdfLib.presentation.pptx.tones import Tone, fill  # noqa: E402
from md2pdfLib.presentation.pptx.typeset import (  # noqa: E402
    NATURAL_PITCH,
    Paragraph,
    Style,
    block,
    body_style,
    fit,
    measure,
    text_box,
    text_height,
    wrap,
)

MAX_UNITS = 4
CORE_HEAD, CORE_HEAD_MIN = 2200, 1600
AIR = points(6)
COLUMN_GAP = across(0.035)
# The least room between the chip and the texts of its units.
LEADER_ROOM = points(18)
LEADER, VIA = 1.5, points(7)
UNIT_MAX, UNIT_MIN, UNIT_STEP = points(24), points(6), points(0.25)
# How far the layers of the section figure stand apart, in units.
LIFT = 5
# The widths that a text beside the chip may take, as shares of the figure.
SIDE_WIDTHS = tuple(share / 100 for share in range(16, 48, 2))


class Label(NamedTuple):
    """A text of the figure and where it stands."""

    name: str
    text: list[Paragraph]
    box: Box = Box(0, 0, 0, 0)

    @property
    def head(self) -> int:
        """The width of its first line."""
        return measure(self.text[0].runs, self.text[0].style)


# Finding room


def _lines(text: Sequence[Paragraph], cx: int) -> list[tuple[int, int]] | None:
    """The width of every line of *text* in a column *cx* wide, and how low it reaches.

    None means that a word would break, or the head would.
    """
    out, y = [], 0
    for number, (runs, style, before) in enumerate(text):
        widths = wrap(runs, style, cx)
        if widths is None or (style.bold and len(widths) > 1):
            return None
        y += before if number else 0
        for width in widths:
            y += style.line
            out.append((width, y))
    return out


def _beside(
    label: Label, box: Box, unit: float, extent: Extent, *, left: bool, leaders: bool
) -> tuple[float, Label] | None:
    """The label in an upper corner of *box*, as wide as lets a chip of this *unit* stand highest.

    With it comes the y of the chip's origin, below the top of *box*.
    """
    found: list[tuple[float, Label]] = []
    for share in SIDE_WIDTHS:
        lines = _lines(label.text, round(share * box.cx))
        if lines is None or lines[-1][1] > box.cy:
            continue
        # wrap() rounds, and a box half an EMU too narrow would break the line.
        cx = max(width for width, _ in lines) + 1
        origin = OVER * unit
        for width, y in lines:
            # On the left each line ends at its own x, on the right all of them start at one.
            inside = (width if left else cx) + AIR - (box.cx / 2 - extent.half * unit)
            if inside > 0:
                origin = max(origin, y + AIR - extent.edge(inside, unit))
            if leaders:
                # The outer leader of the units rises from its foot by half its way.
                origin = max(origin, y + AIR + width / 2 - extent.below * unit - LEADER_ROOM)
        x = box.x if left else box.right - cx
        found.append((origin, label._replace(box=Box(x, box.y, cx, lines[-1][1]))))
    return min(found, key=lambda one: (round(one[0]), one[1].box.cy), default=None)


def _under(labels: Sequence[Label], box: Box) -> list[Label]:
    """The labels of the units side by side at the top of *box*."""
    if not labels:
        return []
    texts = [label.text for label in labels]
    widths = text_columns(texts, box.cx - (len(labels) - 1) * COLUMN_GAP)
    if widths is None:
        raise ComponentError("the texts of its units do not fit; shorten them")
    out, x = [], box.x
    for label, cx in zip(labels, widths, strict=True):
        out.append(label._replace(box=Box(x, box.y, cx, text_height(label.text, cx) or 0)))
        x += cx + COLUMN_GAP
    return out


class Plan(NamedTuple):
    """Where the chip lies, how much of it is shown, and the labels in their places."""

    view: View
    extent: Extent
    labels: list[Label]


def _plan(cores: Sequence[Label], units: Sequence[Label], box: Box) -> Plan:
    """The largest chip that leaves room for its labels, and the labels in their places."""
    under = _under(units, box)
    high = max((label.box.cy for label in under), default=-LEADER_ROOM) + LEADER_ROOM
    # In a narrow column a whole chip would leave its cores too small to tell apart.
    extent = CLOSE_UP if not units and box.cx < box.cy else WHOLE
    unit = min(UNIT_MAX, box.cx / 2 / extent.half)
    while unit >= UNIT_MIN:
        beside = [
            _beside(label, box, unit, extent, left=n == 0, leaders=bool(units))
            for n, label in enumerate(cores)
        ]
        placed = [each for each in beside if each]
        origin = max((each[0] for each in placed), default=0)
        spare = box.cy - (origin + extent.below * unit + high)
        if len(placed) == len(cores) and spare >= 0:
            top = math.ceil(box.y + origin + extent.below * unit) + LEADER_ROOM
            row = [label._replace(box=label.box._replace(y=top)) for label in under]
            # A close-up is lower than its column, so it stands in the middle of what is left.
            drop = spare / 2 if extent is CLOSE_UP else 0
            view = View(box.x + box.cx / 2, box.y + origin + drop, unit)
            return Plan(view, extent, [*(label for _, label in placed), *row])
        unit -= UNIT_STEP
    raise ComponentError("has no room for the chip; shorten its texts or give it more height=")


# Leaders


def _leader(name: str, corners: Sequence[Point], tone: Tone) -> list[str]:
    """A line from a text to the part it names, with a ring at its end."""
    x, y = map(round, corners[-1])
    ink = stroke(tone.outline, LEADER)
    return [
        polygons(f"Leader {name}", [corners], ink=ink, closed=False),
        circle(f"End {name}", x, y, VIA, fill(tone.background), ink),
    ]


def _halo(name: str, corners: Sequence[Point], plan: Plan, tone: Tone) -> str:
    """What keeps a leader readable where the chip has the leader's own colours."""
    lost = lost_part(plan.view, plan.extent, tone, corners[::-1])
    ink = stroke(tone.background, 3 * LEADER)
    return polygons(f"Halo {name}", [lost], ink=ink, closed=False)


def _from_corner(label: Label, end: Point, *, left: bool) -> list[Point]:
    """From a head in an upper corner level towards a core, then down to it past the text.

    Where the text leaves no room for that, straight from its lower edge.
    """
    style, box, side = label.text[0].style, label.box, 1 if left else -1
    level = box.y + style.ascent - points(0.35 * style.size / 100)
    start = box.x + label.head + AIR if left else box.x - AIR
    lines = _lines(label.text, box.cx) or []
    # Where each line of the text ends, on the side of the leader, and where the line starts.
    ends = [
        (box.x + width + AIR if left else box.x - AIR, box.y + top)
        for (_, top), (width, _) in itertools.pairwise(lines)
    ]
    for bend in (end[0] - side * abs(end[1] - level), end[0]):
        slope = (end[0] - bend) / ((end[1] - level) or 1)
        passed = all(
            side * (bend + slope * (y - level) - x) >= 0 for x, y in ends if level < y < end[1]
        )
        if passed and side * (bend - start) > 0:
            return [(start, level), (bend, level), end]
    return [(min(max(end[0], box.x), box.right), box.bottom + AIR // 2), end]


def _from_below(label: Label, end: Point) -> list[Point]:
    """From a unit's text parallel to the board's edge, then straight up to its plate."""
    foot = label.box.x + VIA // 2, label.box.y - AIR // 2
    bend = foot[1] - abs(end[0] - foot[0]) / 2
    return [foot, (end[0], bend), end] if bend > end[1] else [foot, end]


# The component


def _cores(item: Item, waiting: str) -> Cores:
    """The cores that an item names; its head starts with their number."""
    name = plain(item.head) or item.text
    count = core_count(name)
    if not 0 < count <= MOST_CORES or count % CORE_ROWS:
        raise ComponentError(f"draws 2, 4, 6 or {MOST_CORES} cores of a kind, not {count}")
    return Cores(name, count, waiting=bool(waiting) and waiting.lower() in name.lower())


def _core_labels(items: Sequence[Item], tone: Tone, cx: int) -> list[Label]:
    """A text for each kind of core, under large heads that stand side by side in *cx*."""
    heads = [item.head or item.runs for item in items]
    style = Style(CORE_HEAD, tone.strong, bold=True, pitch=NATURAL_PITCH)
    for head in heads:
        if measure(head, style.at(CORE_HEAD_MIN)) > SIDE_WIDTHS[-1] * cx:
            raise ComponentError(
                f"'{plain(head)[:40]}' is too long a head: it may take {SIDE_WIDTHS[-1]:.0%} of "
                "the chip's width; shorten it or give the chip more width="
            )
        style = fit(head, style, int(SIDE_WIDTHS[-1] * cx), smallest=CORE_HEAD_MIN)
    labels = []
    for item, head, color in zip(items, heads, (tone.strong, tone.figure), strict=True):
        text = [Paragraph(head, replace(style, color=color))]
        if item.head and item.body:
            text.append(Paragraph(item.body, body_style(tone)))
        labels.append(Label(plain(head), text))
    return labels


def _alt(kinds: Sequence[Cores], units: Sequence[Label]) -> str:
    """The drawing in words, for a screen reader."""
    cores = " and ".join(kind.name + (" (waiting)" if kind.waiting else "") for kind in kinds)
    others = ", ".join(unit.name for unit in units)
    return f"Chip with {cores}{f', beside them {others}' if others else ''}"


def draw(spec: Spec, box: Box, context: Context) -> Drawn:
    """The chip; its first two items are the cores, the others are units on its front edge."""
    spec.holds(Bullets)
    spec.takes("waiting")
    items, tone, waiting = spec.items(), context.tone, spec.attrs.get("waiting", "")
    if not 2 <= len(items) <= 2 + MAX_UNITS:
        raise ComponentError(f"holds two kinds of cores and up to {MAX_UNITS} units")
    kinds = [_cores(item, waiting) for item in items[:2]]
    if waiting and not any(kind.waiting for kind in kinds):
        raise ComponentError(f"waiting={waiting} names none of its cores")
    cores = _core_labels(items[:2], tone, box.cx)
    units = [
        Label(plain(item.head) or item.text, block(item.head, item.body, tone))
        for item in items[2:]
    ]
    plan = _plan(cores, units, box)
    view, extent, labels = plan
    if extent is CLOSE_UP:
        shapes = draw_close_up(view, kinds, tone)
    else:
        shapes = draw_chip(view, kinds, len(units), tone)
    for n, label in enumerate(labels):
        if n < len(kinds):
            corners = _from_corner(label, core_top(view, kinds[n], first=n == 0), left=n == 0)
        else:
            corners = _from_below(label, unit_top(view, n - len(kinds)))
        # Cores are bright on every tone; plates and the die under waiting cores are dark.
        if n >= len(kinds) or (kinds[n].waiting and not tone.dark):
            shapes.append(_halo(label.name, corners, plan, tone))
        shapes += _leader(label.name, corners, tone)
    lowest = max(view.y + extent.below * view.unit, *(label.box.bottom for label in labels))
    used = box.cy if extent is CLOSE_UP else math.ceil(lowest) - box.y
    chip = group("Chip", box._replace(cy=used), shapes, alt=_alt(kinds, units))
    return Drawn([chip, *(text_box(name, place, text) for name, text, place in labels)], used)


def draw_section(spec: Spec, box: Box, context: Context) -> Drawn:
    """The chip pulled apart into its layers, for the half beside a section's title."""
    spec.takes()
    high = OVER + WHOLE.below + 3 * LIFT
    unit = min(box.cx / 2 / WHOLE.half, box.cy / high)
    top = box.y + (box.cy - high * unit) / 2
    view = View(box.x + box.cx / 2, top + OVER * unit, unit)
    shapes = draw_chip(view, [Cores("X100"), Cores("A100")], 0, context.tone, LIFT)
    alt = "A chip in layers: board, package, die, and its two kinds of cores"
    return Drawn([group("Chip", box, shapes, alt=alt)], box.cy)
