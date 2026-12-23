"""``::: scatter``: a trade-off as points in a plane, from where each item was to where it is."""

from __future__ import annotations

import itertools
import math
import sys
from collections import Counter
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
    circle,
    gradient,
    group,
    line,
    rectangle,
    stroke,
)
from md2pdfLib.presentation.pptx.geometry import EMU_PER_INCH, Box, points  # noqa: E402
from md2pdfLib.presentation.pptx.headings import draw_heading  # noqa: E402
from md2pdfLib.presentation.pptx.labels import Place, Words, along, find_places  # noqa: E402
from md2pdfLib.presentation.pptx.paints import near_paint  # noqa: E402
from md2pdfLib.presentation.pptx.pptx_common import NO_LINE  # noqa: E402
from md2pdfLib.presentation.pptx.tones import ACCENT, MIST, WHITE, Tone, fill  # noqa: E402
from md2pdfLib.presentation.pptx.typeset import (  # noqa: E402
    Paragraph,
    Style,
    as_runs,
    measure,
    middle_baseline,
    small_text,
    text_at,
    text_box,
)
from md2pdfLib.presentation.pptx.values import Value, in_full, parse_value  # noqa: E402

BOUNDS = "xmin", "xmax", "ymin", "ymax"
COLUMNS = 4
MAX_ITEMS, MAX_STATES = 5, 3
# The first state is small and hollow, the ones after it filled, the key one the largest.
SIZES, KEY = (points(11), points(16), points(16)), points(21)
# How much of the smaller one of two points the other may cover.
COVERED_MAX = 0.25
RING, LINK = 1.8, 2.2
AXIS, GOAL = 1200, 1600
POINT_GAP, TICK_GAP, GOAL_GAP = points(4), points(6), points(8)
# Words keep this far off the sides of the plane.
EDGE = points(5)
# An arrow shorter than its own head says nothing.
ARROW_MIN = points(9)
PLOT_MIN = (2.4 * EMU_PER_INCH, 1.5 * EMU_PER_INCH)
# The direction in which the tint of a goal corner fades.
CORNERS = {"top-left": 45, "top-right": 135, "bottom-right": 225, "bottom-left": 315}


class Sizes(NamedTuple):
    """How large the words beside the points are."""

    keyed: int
    """The name of the item with the ``.key`` state."""
    name: int
    value: int
    state: int


# A crowded figure gets the smaller ones.
WORDS = Sizes(2000, 1600, 1400, 1200), Sizes(1600, 1400, 1200, 1100)


class Point(NamedTuple):
    """One row of the table: a state of an item."""

    item: str
    state: str
    x: Value
    y: Value
    note: str
    key: bool


class Axis(NamedTuple):
    """The values that a side of the plane runs between, and its even steps."""

    low: float
    high: float
    step: float

    def ticks(self) -> list[float]:
        """The values that get a number."""
        count = round((self.high - self.low) / self.step)
        return [self.low + n * self.step for n in range(count + 1)]

    def share(self, value: float) -> float:
        """How far *value* lies between the two ends."""
        return (value - self.low) / (self.high - self.low)


def _round_up(value: float) -> float:
    """The next of 1, 2, 5, 10, 20, 50 … from *value* on."""
    size = 10 ** math.floor(math.log10(value))
    return next(part * size for part in (1, 2, 5, 10) if part * size >= value * (1 - 1e-9))


def _roughness(step: float) -> int:
    """How hard a scale in steps of *step* is to read, 0 for the easiest."""
    digits = f"{step:.5e}".partition("e")[0].replace(".", "").rstrip("0")
    return 0 if digits in ("1", "2", "5") else 1 if len(digits) == 1 else len(digits)


def make_axis(values: Sequence[float], low: float | None, high: float | None, name: str) -> Axis:
    """An axis around *values* with two to six even steps; *name* is ``x`` or ``y``."""
    least, most = min(values), max(values)
    if (low is not None and least < low) or (high is not None and most > high):
        raise ComponentError(f"a point lies outside {name}min and {name}max")
    if low is None:
        # Zero is part of the picture unless all values are far from it.
        step = _round_up((most - least) / 4 or most or 1)
        near_zero = least <= most / 2 or least == most
        low = 0.0 if near_zero else math.floor(least / step) * step
    if high is None:
        step = _round_up((most - low) / 5 or 1)
        high = low + max(1, math.ceil((most - low) / step - 1e-9)) * step
    if low >= high:
        raise ComponentError(f"{name}max must be larger than {name}min")
    step = min(((high - low) / count for count in (4, 5, 3, 6, 2)), key=_roughness)
    if _roughness(step) > 2:
        raise ComponentError(f"{name}min and {name}max leave no round steps between them")
    return Axis(low, high, step)


def _bound(spec: Spec, key: str) -> float | None:
    """The number that ``xmin=`` and its like hold; it may be zero."""
    raw = spec.attrs.get(key)
    try:
        return float(raw) if raw else None
    except ValueError as exc:
        raise ComponentError(f"{key}={raw} is no number") from exc


def _coordinate(cell: str, item: str) -> Value:
    value = parse_value(cell)
    if value is None:
        raise ComponentError(f"'{item}' needs a number for both axes")
    return value


def parse_points(table: Table) -> list[Point]:
    """The table's rows; an empty first cell continues the item above."""
    if len(table.header) not in (COLUMNS, COLUMNS + 1):
        raise ComponentError("needs the columns name, state, x, y and perhaps a note")
    out: list[Point] = []
    for row in table.rows:
        name, state, x, y, *note = (cell.text for cell in row)
        item = name or (out[-1].item if out else "")
        key = any(cell.mark == "key" for cell in row)
        place = _coordinate(x, item), _coordinate(y, item)
        out.append(Point(item, state, *place, "".join(note), key))
    counts = Counter(point.item for point in out)
    if len(counts) != len(list(itertools.groupby(point.item for point in out))):
        raise ComponentError("the rows of one item stand below each other")
    if len(counts) > MAX_ITEMS or max(counts.values()) > MAX_STATES:
        raise ComponentError(f"holds at most {MAX_ITEMS} items with {MAX_STATES} states each")
    if sum(point.key for point in out) > 1:
        raise ComponentError("marks one .key at most")
    return out


# On the slide


class Placed(NamedTuple):
    """A point where its values put it."""

    point: Point
    x: int
    y: int
    rank: int
    """The place of its state among the states of an item, 0 for the first."""

    @property
    def size(self) -> int:
        """The diameter of the point's mark."""
        return KEY if self.point.key else SIZES[self.rank]

    @property
    def box(self) -> Box:
        """The square around the point's mark."""
        return Box(self.x - self.size // 2, self.y - self.size // 2, self.size, self.size)


def _tracks(rows: Sequence[Point]) -> list[list[Point]]:
    """The points of each item, in the order of its rows."""
    return [list(each) for _, each in itertools.groupby(rows, lambda point: point.item)]


def _ranks(rows: Sequence[Point]) -> list[int]:
    """The rank of every point; a state has the one of its first use, whatever item it is in."""
    known: dict[str, int] = {}
    several = [track for track in _tracks(rows) if len(track) > 1]
    for number, point in (each for track in several for each in enumerate(track)):
        if point.state and not point.key and point.state not in known:
            # Two states must not share a look while another one is free.
            free = [n for n in (number, *range(len(SIZES))) if n not in known.values()]
            known[point.state] = next(iter(free), number)
    return [
        known.get(point.state, number + (len(track) == 1))
        for track in _tracks(rows)
        for number, point in enumerate(track)
    ]


def _place(rows: Sequence[Point], plot: Box, x: Axis, y: Axis) -> list[Placed]:
    """Every point on *plot*, refusing two that could not be told apart."""
    out = [
        Placed(
            point,
            plot.x + round(x.share(point.x.number) * plot.cx),
            plot.bottom - round(y.share(point.y.number) * plot.cy),
            rank,
        )
        for point, rank in zip(rows, _ranks(rows), strict=True)
    ]
    for one, other in itertools.combinations(out, 2):
        covered = (one.size + other.size) / 2 - math.dist((one.x, one.y), (other.x, other.y))
        if covered > COVERED_MAX * min(one.size, other.size):
            names = (" ".join(filter(None, each.point[:2])) for each in (one, other))
            raise ComponentError(
                f"the points {' and '.join(f"'{name}'" for name in names)} cover each other; "
                f"leave one out, {_HINT}"
            )
    return out


def _pairs(placed: Sequence[Placed]) -> list[tuple[Placed, Placed]]:
    """Every state of an item with the next one."""
    return [pair for pair in itertools.pairwise(placed) if pair[0].point.item == pair[1].point.item]


def _words(placed: Sequence[Placed], unit: str, sizes: Sizes, tone: Tone) -> list[list[Paragraph]]:
    """What stands beside every point: the item's name at its last one, each state's name once."""
    named: set[str] = set()
    keyed = {one.point.item for one in placed if one.point.key}
    last = {one.point.item: one for one in placed}
    out = []
    for one in placed:
        point, main = one.point, last[one.point.item] is one
        size = sizes.keyed if point.item in keyed else sizes.name
        value = point.x.with_unit(unit) + (f", {point.note}" if point.note else "")
        lines = [
            (point.item if main else "", Style(size, tone.strong, bold=True, pitch=1.15)),
            (value, Style(sizes.value, tone.strong, bold=main, pitch=1.2)),
            (
                "" if point.state in named else point.state,
                Style(sizes.state, tone.muted, pitch=1.2),
            ),
        ]
        named.add(point.state)
        out.append([Paragraph(as_runs(text), style) for text, style in lines if text])
    return out


def _labels(
    placed: Sequence[Placed],
    texts: Sequence[list[Paragraph]],
    plot: Box,
    goal: Sequence[Box],
    *,
    far: bool,
) -> list[Place] | None:
    """A place for the words of every point, off all points, links and other words."""
    links = [box for a, b in _pairs(placed) for box in along((a.x, a.y), (b.x, b.y))]
    every = [
        Words(
            one.box,
            max(measure(runs, style) for runs, style, _ in lines) + points(1),
            sum(style.line for _, style, _ in lines),
            lines[0].style.line,
            one.point.item,
            # The words with an item's name matter most.
            weight=2 if len(lines) > 1 and lines[0].style.bold else 1,
        )
        for one, lines in zip(placed, texts, strict=True)
    ]
    return find_places(every, plot.inset(EDGE), [*goal, *links], far=far)


_HINT = "give the figure more width or height, or change its xmin, xmax, ymin or ymax"


# Drawing


def _axis_shapes(plot: Box, x: Axis, y: Axis, names: tuple[str, str], tone: Tone) -> list[str]:
    """The numbers of both axes and their names."""
    style = Style(AXIS, tone.muted, pitch=1.2)
    shapes = [
        text_at(
            "Tick y", plot.x - TICK_GAP, middle_baseline(at, AXIS), in_full(value), style, align="r"
        )
        for value in y.ticks()
        for at in (plot.bottom - round(y.share(value) * plot.cy),)
    ]
    under = plot.bottom + TICK_GAP + style.ascent
    shapes += [
        text_at(
            "Tick x",
            plot.x + round(x.share(value) * plot.cx),
            under,
            in_full(value),
            style,
            align="ctr",
        )
        for value in x.ticks()
    ]
    over = plot.y - TICK_GAP - (style.line - style.ascent)
    shapes.append(text_at("Name y", plot.x, over, names[1], style))
    shapes.append(text_at("Name x", plot.right, under + style.line, names[0], style, align="r"))
    return shapes


def _grid(plot: Box, y: Axis, words: Sequence[Box], tone: Tone) -> list[str]:
    """A hairline at every step of y, with a gap wherever it would run through words."""
    ink, shapes = stroke(tone.line, 1), []
    for value in y.ticks():
        at = plot.bottom - round(y.share(value) * plot.cy)
        gaps = sorted((box.x, box.right) for box in words if box.y < at < box.bottom)
        start = plot.x
        for left, right in [*gaps, (plot.right, plot.right)]:
            if left - start > points(2):
                shapes.append(line("Grid", (start, at), (min(left, plot.right), at), ink))
            start = max(start, right)
    return shapes


def _goal(spec: Spec, plot: Box, tone: Tone) -> tuple[list[str], list[Box]]:
    """The tint in the corner where a point should be, with its name, and the room that takes."""
    name = spec.attrs.get("goal", "")
    corner = spec.choice("corner", CORNERS)
    if not name:
        if "corner" in spec.attrs:
            raise ComponentError("corner= needs goal=, the name of that corner")
        return [], []
    # Faded out before the nearer side ends, so that no edge looks like a limit.
    reach = min(plot.cx, plot.cy) / (plot.cx + plot.cy)
    alpha = 0.3 if tone.dark else 0.55
    stops = [(0, ACCENT, alpha), (reach, ACCENT, 0), (1, ACCENT, 0)]
    color = ACCENT if tone.name != "accent" else WHITE
    tint = gradient([(at, color, each) for at, _, each in stops], CORNERS[corner])
    style = Style(GOAL, tone.figure, bold=True, pitch=1.2)
    cx = measure(name, style)
    if cx + 2 * GOAL_GAP > plot.cx:
        raise ComponentError(f"goal='{name}' is wider than the figure; shorten it")
    box = Box(
        plot.x + GOAL_GAP if corner.endswith("left") else plot.right - GOAL_GAP - cx,
        plot.y + GOAL_GAP if corner.startswith("top") else plot.bottom - GOAL_GAP - style.line,
        cx,
        style.line,
    )
    text = text_at("Goal", box.x, box.y + style.ascent, name, style)
    return [rectangle("Goal corner", plot, tint), text], [box]


def _link(start: Placed, end: Placed, tone: Tone) -> str:
    """An arrow to the next state, or a dotted line to one that was measured apart."""
    ink = stroke(tone.outline, LINK, dash="sysDot", cap="rnd") if end.point.key else None
    distance = math.dist((start.x, start.y), (end.x, end.y))
    clear = start.size // 2 + end.size // 2 + 2 * POINT_GAP
    if distance - clear < ARROW_MIN:
        # No room for a head: a line from middle to middle, which both points cover.
        return line(
            "Link", (start.x, start.y), (end.x, end.y), ink or stroke(tone.mark, LINK, cap="flat")
        )

    def at(share: float) -> tuple[int, int]:
        return (
            start.x + round((end.x - start.x) * share),
            start.y + round((end.y - start.y) * share),
        )

    ends = (
        at((start.size // 2 + POINT_GAP) / distance),
        at(1 - (end.size // 2 + POINT_GAP) / distance),
    )
    if ink:
        return line("Link", *ends, ink)
    arrow = '<a:tailEnd type="triangle" w="med" len="med"/></a:ln>'
    return line("Arrow", *ends, stroke(tone.mark, LINK).replace("</a:ln>", arrow))


def _mark(one: Placed, tone: Tone) -> str:
    """The point itself."""
    name = f"Point {one.point.item} {one.point.state}".strip()
    ring = stroke(tone.outline, RING)
    if one.point.key:
        return circle(name, one.x, one.y, KEY, fill(tone.key), ring)
    if one.rank == 1:
        return circle(name, one.x, one.y, one.size, fill(tone.mark))
    if one.rank:
        return circle(name, one.x, one.y, one.size, near_paint(tone), "")
    paint, ring = (fill(MIST), NO_LINE) if tone.dark else (fill(WHITE), ring)
    return circle(name, one.x, one.y, one.size, paint, ring)


def _alt(rows: Sequence[Point], names: tuple[str, str], unit: str) -> str:
    """Every point in words."""
    out = []
    for point in rows:
        who = ", ".join(filter(None, (point.item, point.state)))
        note = f", {point.note}" if point.note else ""
        out.append(f"{who}: {point.x.with_unit(unit)}, {point.y.text}{note}")
    return f"Points. {names[0]} against {names[1]}. {'; '.join(out)}."


def _axes(spec: Spec, rows: Sequence[Point]) -> tuple[Axis, Axis]:
    """Both axes, from the points and the bounds of the author."""
    low_x, high_x, low_y, high_y = (_bound(spec, key) for key in BOUNDS)
    return (
        make_axis([point.x.number for point in rows], low_x, high_x, "x"),
        make_axis([point.y.number for point in rows], low_y, high_y, "y"),
    )


def _plot(area: Box, x: Axis, y: Axis, names: tuple[str, str]) -> Box:
    """The room of the points inside *area*, beside and between the words of the axes."""
    small = Style(AXIS, "", pitch=1.2)
    side = max(measure(in_full(value), small) for value in y.ticks()) + TICK_GAP
    widths = [measure(in_full(value), small) for value in x.ticks()]
    top, foot = small.line + TICK_GAP, 2 * small.line + TICK_GAP
    # The last number stands half beyond the end of its axis.
    plot = Box(area.x + side, area.y + top, area.cx - side - widths[-1] // 2, area.cy - top - foot)
    if plot.cx < PLOT_MIN[0] or plot.cy < PLOT_MIN[1]:
        raise ComponentError("needs more room; give it a larger width or height")
    if max(widths) + TICK_GAP > plot.cx // (len(widths) - 1):
        raise ComponentError(f"the numbers under '{names[0]}' touch each other; use a larger unit")
    for name, room in zip(names, (plot.right - area.x, area.right - plot.x), strict=True):
        if measure(name, small) > room:
            raise ComponentError(f"the axis name '{name}' is wider than the figure; shorten it")
    return plot


def draw(spec: Spec, box: Box, context: Context) -> Drawn:
    """The points of every item in the order of its rows, each with its words beside it."""
    spec.holds(Table)
    spec.takes("title", "x", "y", "unit", "goal", "corner", *BOUNDS)
    table, tone = spec.table(".key"), context.tone
    rows = parse_points(table)
    x, y = _axes(spec, rows)
    names = (
        spec.attrs.get("x") or table.header[2].text,
        spec.attrs.get("y") or table.header[3].text,
    )
    heading, area = draw_heading(spec.attrs.get("title", ""), box, context)
    plot = _plot(area, x, y, names)
    placed, unit = _place(rows, plot, x, y), spec.attrs.get("unit", "")
    tint, goal = _goal(spec, plot, tone)
    # Smaller words beside their points are easier to read than large ones that need a leader.
    for far, sizes in itertools.product((False, True), WORDS):
        words = _words(placed, unit, sizes, tone)
        labels = _labels(placed, words, plot, goal, far=far)
        if labels:
            break
    else:
        raise ComponentError(
            f"no free place for all words beside the points; shorten them, {_HINT}"
        )
    texts = [
        text_box(
            f"Label {one.point.item} {one.point.state}".strip(),
            label.box,
            lines,
            align=label.align,
            wrapped=False,
        )
        for one, label, lines in zip(placed, labels, words, strict=True)
    ]
    leaders = [
        line("Leader", *each.leader, stroke(tone.muted, 1)) for each in labels if each.leader
    ]
    shapes = [
        *tint[:1],
        *_grid(plot, y, [*goal, *(label.box for label in labels)], tone),
        *_axis_shapes(plot, x, y, names, tone),
        *leaders,
        *(_link(*pair, tone) for pair in _pairs(placed)),
        *(_mark(one, tone) for one in placed),
        *tint[1:],
        *texts,
    ]
    figure = group("Scatter", area, shapes, alt=_alt(rows, names, unit))
    return Drawn([*heading, figure], box.cy, notes=small_text(sizes.value))
