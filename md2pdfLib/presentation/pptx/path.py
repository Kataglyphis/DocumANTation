"""Stations on a line: what is done solid, what is on now in gold, what comes later dotted."""

from __future__ import annotations

import itertools
import sys
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path
from typing import NamedTuple

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.columns import text_columns  # noqa: E402
from md2pdfLib.presentation.pptx.content import Bullets, Item, Spec, plain  # noqa: E402
from md2pdfLib.presentation.pptx.context import Context  # noqa: E402
from md2pdfLib.presentation.pptx.drawing import (  # noqa: E402
    ComponentError,
    Drawn,
    circle,
    group,
    line,
    stroke,
)
from md2pdfLib.presentation.pptx.geometry import (  # noqa: E402
    EMU_PER_POINT,
    Box,
    across,
    points,
)
from md2pdfLib.presentation.pptx.paths import freeform  # noqa: E402
from md2pdfLib.presentation.pptx.tones import Tone, fill  # noqa: E402
from md2pdfLib.presentation.pptx.typeset import (  # noqa: E402
    SIZE_STEP,
    Paragraph,
    Style,
    block,
    measure,
    small_text,
    text_at,
    text_box,
    text_height,
    wrap,
)

MAX_STEPS = 6
# Running text, and its sizes on a slide with room to spare.
SIZE, SIZES_LARGE = 1400, (1800, 1600)
# An old flow shrinks further, with a note in the build log.
FLOW_SIZE_MIN = 1100
WEIGHT = 2.7
# The stations beside text of that size; larger text has larger ones.
STATION, STATION_NOW = points(12.6), points(19)
TEXT_GAP = points(8)
COLUMN_GAP = across(0.026)
ARROW = points(13)
# The preset dash "dot" is one width on and three off.
DOT_PITCH = points(4 * WEIGHT)

MAX_BRANCHES = 4
BRANCH_PITCH = points(31)
# The room of the curves, and the air on both sides of the branches' names.
FAN, NAME_GAP = across(0.07), points(6)


class Step(NamedTuple):
    """One station and what the author said about it."""

    item: Item
    now: bool = False
    later: bool = False
    branches: tuple[str, ...] = ()

    @property
    def name(self) -> str:
        """The station's head as plain text."""
        return plain(self.item.head) or self.item.text

    def text(self, tone: Tone, size: int) -> list[Paragraph]:
        """Head and body, dark where the path stands now."""
        if self.item.mark == "muted":
            tone = replace(tone, strong=tone.muted, body=tone.muted)
        if self.now:
            tone = replace(tone, body=tone.strong)
        return block(self.item.head, self.item.body, tone, size)


def _branches(item: Item) -> tuple[str, ...]:
    """The names after ``split=``, or as many empty ones as its number says."""
    given = item.attrs.get("split", "")
    if not given:
        return ()
    names = ("",) * int(given) if given.isdecimal() else tuple(map(str.strip, given.split(",")))
    if not 2 <= len(names) <= MAX_BRANCHES:
        raise ComponentError(f"split={given} has 2 to {MAX_BRANCHES} branches, not {len(names)}")
    return names


def _steps(spec: Spec) -> list[Step]:
    """The stations, refused where they do not make one path."""
    items = spec.items(".accent", ".key", ".open", ".muted", "split")
    steps = [
        Step(item, item.mark in ("accent", "key"), item.mark == "open", _branches(item))
        for item in items
    ]
    if not 2 <= len(steps) <= MAX_STEPS:
        raise ComponentError(f"has 2 to {MAX_STEPS} steps, not {len(steps)}")
    if spec.kind == "path" and sum(step.now for step in steps) > 1:
        raise ComponentError("has one step in gold at most")
    if sum(bool(step.branches) for step in steps) > 1:
        raise ComponentError("splits once at most")
    for before, step in itertools.pairwise(steps):
        if before.later and not step.later:
            raise ComponentError(f"'{step.name}' follows '{before.name}', which is still .open")
    return steps


class Layout(NamedTuple):
    """Where the texts and the line of a path stand."""

    texts: list[list[Paragraph]]
    columns: list[Box]
    size: int
    fork: int
    """The step behind which the line splits; the last one when it never does."""
    fan: Box
    """The room of the branches' curves and names, from the highest branch to the lowest."""

    @property
    def now(self) -> int:
        """The diameter of the gold station."""
        return _grown(STATION_NOW, self.size)

    @property
    def bottom(self) -> int:
        """The lower end of the longest text."""
        return max(column.bottom for column in self.columns)

    @property
    def whole(self) -> bool:
        """Whether every head stands on one line."""
        heads = (
            (paragraph, column.cx)
            for text, column in zip(self.texts, self.columns, strict=True)
            for paragraph in text
            if paragraph.style.bold
        )
        return all(len(wrap(head.runs, head.style, cx) or ()) == 1 for head, cx in heads)

    def level(self, step: int) -> int:
        """The y of the line at a step: it splits from the middle and goes on at the bottom."""
        return self.fan.bottom if step > self.fork else self.fan.y + self.fan.cy // 2


def _grown(length: int, size: int) -> int:
    """*length* beside text of *size*, never less than beside the usual one."""
    return length * max(size, SIZE) // SIZE


def _name_style(tone: Tone) -> Style:
    return Style(SIZE, tone.strong, bold=True, pitch=1.2)


def _fan_box(names: Sequence[str], box: Box, tone: Tone, size: int) -> Box:
    """The size of the branches; its x is still to be found."""
    y = box.y + _grown(STATION_NOW, size) // 2
    if not names:
        return Box(box.x, y, 0, 0)
    named = max(measure(name, _name_style(tone)) for name in names)
    return Box(box.x, y, FAN + named + 2 * NAME_GAP, (len(names) - 1) * BRANCH_PITCH)


def _laid(steps: Sequence[Step], box: Box, tone: Tone, size: int) -> Layout | None:
    """The columns of the texts at *size*, None when they are higher than *box*."""
    fork = next((n for n, step in enumerate(steps) if step.branches), len(steps) - 1)
    fan = _fan_box(steps[fork].branches, box, tone, size)
    texts = [step.text(tone, size) for step in steps]
    widths = text_columns(texts, box.cx - (len(steps) - 1) * COLUMN_GAP - fan.cx)
    if widths is None:
        return None
    fan = fan._replace(x=box.x + sum(widths[: fork + 1]) + fork * COLUMN_GAP)
    laid, x = Layout(texts, [], size, fork, fan), box.x
    for n, (text, cx) in enumerate(zip(texts, widths, strict=True)):
        y = laid.level(n) + laid.now // 2 + TEXT_GAP
        laid.columns.append(Box(x, y, cx, text_height(text, cx) or 0))
        x += cx + COLUMN_GAP + (fan.cx if n == fork else 0)
    return laid if laid.bottom <= box.bottom else None


def _lay_out(steps: Sequence[Step], box: Box, tone: Tone, smallest: int) -> Layout:
    """The columns of the texts at the largest size that fits, if possible with whole heads."""
    sizes = *SIZES_LARGE, *range(SIZE, smallest - 1, -SIZE_STEP)
    fitting = [laid for size in sizes if (laid := _laid(steps, box, tone, size))]
    if fitting:
        # No head is worth running text below its usual size.
        whole = (laid for laid in fitting if laid.size >= SIZE and laid.whole)
        return next(whole, fitting[0])
    if _laid([step._replace(branches=()) for step in steps], box, tone, smallest):
        branches = max(len(step.branches) for step in steps)
        raise ComponentError(
            f"its {branches} branches leave too little room for the texts; "
            "give the path more height= or split it into fewer"
        )
    longest = max(steps, key=lambda step: len(step.item.text))
    raise ComponentError(
        f"the text of '{longest.name}' does not fit at {smallest / 100:g} pt; "
        "shorten it, use fewer steps or give the path more height="
    )


class Rail(NamedTuple):
    """What draws the line: its tone, and the stations on it."""

    tone: Tone
    stops: list[Box]
    """The circle of every station, from left to right."""
    turn: int
    """The x up to which the path has been travelled."""

    def solid(self) -> str:
        """The stroke of a part that is done."""
        return stroke(self.tone.mark, WEIGHT)

    def dotted(self) -> str:
        """The stroke of a part that is still to come."""
        return stroke(self.tone.mark, WEIGHT, dash="dot", cap="rnd")

    def straight(self, name: str, start: int, end: int, y: int) -> list[str]:
        """The line at height *y*, solid up to the turn and dotted between the later stations."""
        turn = min(max(self.turn, start), end)
        shapes = [line(name, (start, y), (turn, y), self.solid())] if start < turn else []
        if turn == end:
            return shapes
        ahead = [stop for stop in self.stops if stop.y < y < stop.bottom and turn <= stop.x < end]
        here = [s.right for s in self.stops if s.y < y < s.bottom and s.x <= turn < s.right]
        lefts = [*(stop.x for stop in ahead if stop.x > turn), end]
        rights = [*(here or [turn]), *(stop.right for stop in ahead if stop.x > turn)]
        gaps = zip(rights, lefts, strict=True)
        return shapes + [self._dots(f"{name} to come", a, b, y) for a, b in gaps]

    def _dots(self, name: str, start: int, end: int, y: int) -> str:
        """A dotted line with as much air before its first dot as behind its last."""
        length = ((end - start) // DOT_PITCH - 1) * DOT_PITCH + points(WEIGHT)
        first = (start + end - length) // 2
        return line(name, (first, y), (first + length, y), self.dotted())

    def arrow(self, x: int, y: int) -> str:
        """The closed head at a line's end, its point at *x*."""
        box = Box(x - ARROW, y - ARROW // 2, ARROW, ARROW)
        return freeform("Arrow", box, "M0 0L2 1L0 2Z", (2, 2), fill(self.tone.mark))

    def curve(self, name: str, fan: Box, y: int) -> str:
        """A branch from the middle of *fan*'s left side to the height *y*."""
        middle = fan.y + fan.cy // 2
        ink = self.dotted() if self.turn <= fan.x else self.solid()
        if y == middle:
            return line(name, (fan.x, y), (fan.x + FAN, y), ink)
        box = Box(fan.x, min(y, middle), FAN, abs(y - middle))
        cx, cy = box.cx / EMU_PER_POINT, box.cy / EMU_PER_POINT
        a, b = (cy, 0) if y < middle else (0, cy)
        data = f"M0 {a:g}C{cx / 2:g} {a:g} {cx / 2:g} {b:g} {cx:g} {b:g}"
        return freeform(name, box, data, (cx, cy), "", ink)

    def fan(self, names: Sequence[str], fan: Box, right: int) -> list[str]:
        """A curve for each branch, its name over its line; the lowest one is the path itself."""
        # The stations lie on the path, so nothing on another branch is still to come.
        others = self._replace(turn=right) if self.turn > fan.x else self
        shapes = []
        for number, name in enumerate(names):
            y, label = fan.y + number * BRANCH_PITCH, name or str(number + 1)
            shapes.append(self.curve(f"Curve {label}", fan, y))
            # The line reaches into the curve, or a hairline shows between the two.
            start = fan.x + FAN - points(1)
            rail = self if number == len(names) - 1 else others
            shapes += rail.straight(f"Branch {label}", start, right - ARROW, y)
            shapes.append(self.arrow(right, y))
            if name:
                x = fan.x + FAN + NAME_GAP
                shapes.append(
                    text_at(f"Name {name}", x, y - NAME_GAP, name, _name_style(self.tone))
                )
        return shapes


def _circle(step: Step, x: int, y: int, text: int) -> Box:
    """The room of the station of *step* beside text of size *text*, its left edge at *x*."""
    size = _grown(STATION_NOW if step.now else STATION, text)
    return Box(x, y - size // 2, size, size)


def _station(step: Step, stop: Box, tone: Tone) -> str:
    """The circle of *step*: filled, gold when it is on now, hollow when it is still to come."""
    paint = tone.key if step.now else tone.background if step.later else tone.mark
    ring = stroke(tone.outline if step.now else tone.mark, WEIGHT)
    middle = stop.x + stop.cx // 2, stop.y + stop.cy // 2
    return circle(f"Station {step.name}", *middle, stop.cx, fill(paint), ring)


def _branched(names: Sequence[str]) -> str:
    """The branches by their names, or only their number."""
    return ", ".join(names) if all(names) else f"{len(names)} branches"


def _alt(steps: Sequence[Step]) -> str:
    """The path in words, for a screen reader."""
    # Without a later step the marked one is not where things stand, only what matters.
    now = " (now)" if any(step.later for step in steps) else " (key step)"
    names = [
        step.name
        + (now if step.now else " (later)" if step.later else "")
        + (f", which splits into {_branched(step.branches)}" if step.branches else "")
        for step in steps
    ]
    return f"Path with {len(steps)} steps: {'; '.join(names)}"


def draw(spec: Spec, box: Box, context: Context) -> Drawn:
    """The line with one station for each step, and the step's text under it."""
    spec.holds(Bullets)
    spec.takes()
    steps, tone = _steps(spec), context.tone
    laid = _lay_out(steps, box, tone, FLOW_SIZE_MIN if spec.kind == "flow" else SIZE)
    stops = [
        _circle(step, c.x, laid.level(n), laid.size)
        for n, (step, c) in enumerate(zip(steps, laid.columns, strict=True))
    ]
    done = [stop.x for step, stop in zip(steps, stops, strict=True) if not step.later]
    turn = box.right if len(done) == len(steps) else max(done, default=box.x)
    rail, names = Rail(tone, stops, turn), steps[laid.fork].branches
    if names:
        shapes = rail.straight("Line", box.x, laid.fan.x, laid.level(0))
        shapes += rail.fan(names, laid.fan, box.right)
    else:
        shapes = rail.straight("Line", box.x, box.right - ARROW, laid.level(0))
        shapes.append(rail.arrow(box.right, laid.level(0)))
    shapes += [_station(step, stop, tone) for step, stop in zip(steps, stops, strict=True)]
    frame = Box(box.x, box.y, box.cx, laid.fan.cy + laid.now)
    texts = [
        text_box(step.name, column, text)
        for step, column, text in zip(steps, laid.columns, laid.texts, strict=True)
    ]
    path = group("Path", frame, shapes, alt=_alt(steps))
    return Drawn([path, *texts], laid.bottom - box.y, notes=small_text(laid.size))
