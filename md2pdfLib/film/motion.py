"""How things come, go and move in a film: key frames in film seconds, eased."""

from __future__ import annotations

from collections.abc import Sequence
from itertools import pairwise
from typing import NamedTuple

FPS = 30
SIZE = (1920, 1080)
MIDDLE = (SIZE[0] / 2, SIZE[1] / 2)
POP_IN, POP_OUT = 0.3, 0.27
# How much larger a frame starts before it snaps on what it marks.
SNAP = 1.14
SWAY_STEP = 0.22
# A camera move is written as a key on every second frame, which looks like a curve.
SAMPLE = 2 / FPS

Point = tuple[float, float]
Box = tuple[float, float, float, float]


class Key(NamedTuple):
    """The *value* of one parameter of an effect at film second *at*."""

    effect: str
    param: str
    at: float
    value: float | Point


class View(NamedTuple):
    """What the camera shows at second *at*: the centre in the picture's pixels, and the zoom."""

    at: float
    x: float
    y: float
    zoom: float


def on_frame(seconds: float) -> float:
    """*seconds* moved to the nearest frame."""
    return round(seconds * FPS) / FPS


def glide(share: float) -> float:
    """The share of a move done after *share* of its time, gentle at both ends."""
    share = min(1.0, max(0.0, share))
    return share**3 * (share * (6 * share - 15) + 10)


def view_at(views: Sequence[View], at: float) -> View:
    """The camera at second *at*: it eases between *views* and rests outside them."""
    if at <= views[0].at:
        return views[0]._replace(at=at)
    for one, other in pairwise(views):
        if at < other.at:
            done = glide((at - one.at) / (other.at - one.at))
            x, y = (a + (b - a) * done for a, b in ((one.x, other.x), (one.y, other.y)))
            # A zoom looks even when it grows by factors, not by sums.
            return View(at, x, y, one.zoom * (other.zoom / one.zoom) ** done)
    return views[-1]._replace(at=at)


def on_screen(box: Box, view: View) -> Box:
    """Where a *box* of the picture (left, top, right, bottom) stands while *view* is shown."""
    left, top, right, bottom = box
    x, y = MIDDLE
    return (
        (left - view.x) * view.zoom + x,
        (top - view.y) * view.zoom + y,
        (right - view.x) * view.zoom + x,
        (bottom - view.y) * view.zoom + y,
    )


def camera(views: Sequence[View], start: float, end: float) -> list[Key]:
    """The keys of a picture that the camera moves over between *start* and *end*."""
    times = {start}
    for one, other in pairwise(views):
        if one[1:] == other[1:]:
            continue
        steps = max(1, round((other.at - one.at) / SAMPLE))
        times |= {on_frame(one.at + (other.at - one.at) * n / steps) for n in range(steps + 1)}
    keys = []
    for at in sorted(time for time in times if start <= time <= end):
        _, x, y, zoom = view_at(views, at)
        # The anchor is the point of the picture that stands in the middle of the film.
        keys += [Key("motion", "anchor", at, (x, y)), Key("motion", "scale", at, zoom * 100)]
    return keys


def fade(start: float, end: float, up: float = POP_IN, down: float = POP_OUT) -> list[Key]:
    """The opacity of something shown from *start* to *end*; 0 leaves out a fade."""
    points = [(start, 0.0), (start + up, 100.0)] if up else []
    if down:
        points += [(end - down, 100.0), (end - 1 / FPS, 0.0)]
    return [Key("opacity", "opacity", on_frame(at), value) for at, value in points]


def drift(start: float, middle: Point) -> list[Key]:
    """A text comes up from a little below its place."""
    steps = ((0, 38), (3, 18), (6, 6), (11, 0))
    x, y = middle
    return [Key("motion", "position", start + n / FPS, (x, y + below)) for n, below in steps]


def snap(start: float) -> list[Key]:
    """A frame closes in on what it marks; the clip's anchor is the middle of that."""
    keys = []
    for number in range(0, 13, 2):
        grown = (1 - number / 12) ** 3
        keys.append(Key("motion", "scale", start + number / FPS, 100 * (1 + (SNAP - 1) * grown)))
    return keys


def wobble(start: float, end: float, middle: Point) -> list[Key]:
    """A mark pops up from below and sways until *end*."""
    x, y = middle
    points = [(0.0, 0, 50), (0.13, 0, -16), (0.24, 0, 6)]
    sways = int((end - start - 0.5) / SWAY_STEP)
    points += [(0.24 + SWAY_STEP * n, -7 if n % 2 else 7, 0) for n in range(1, sways + 1)]
    return [
        Key("motion", "position", on_frame(start + at), (x + aside, y + below))
        for at, aside, below in points
    ]
