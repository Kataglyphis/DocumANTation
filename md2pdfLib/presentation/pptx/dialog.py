"""``::: dialog``: a short chat, the question on the right and the answer on the left."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path
from typing import NamedTuple

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.content import Bullets, Item, Spec  # noqa: E402
from md2pdfLib.presentation.pptx.context import Context  # noqa: E402
from md2pdfLib.presentation.pptx.drawing import (  # noqa: E402
    ComponentError,
    Drawn,
    group,
    line,
    stroke,
)
from md2pdfLib.presentation.pptx.geometry import Box, points  # noqa: E402
from md2pdfLib.presentation.pptx.headings import draw_heading  # noqa: E402
from md2pdfLib.presentation.pptx.paths import freeform  # noqa: E402
from md2pdfLib.presentation.pptx.tones import ACCENT, INK, Tone, fill  # noqa: E402
from md2pdfLib.presentation.pptx.typeset import (  # noqa: E402
    Paragraph,
    Style,
    largest,
    text_box,
    text_height,
    wrap,
)

MIN_LINES, MAX_LINES = 2, 6
SIZE_MAX, SIZE_MIN = 2000, 1400
# A bubble leaves this much of the width free, so that the sides stay apart.
BUBBLE_CX = 0.9
PADDING_X, PADDING_Y = points(12), points(8)
# In points, as the outline of a bubble is.
RADIUS, CORNER = 10, 2
GAP, GAP_MAX = points(8), points(18)
# The line of a tool stands under the bubble's text and has a stroke at its left.
TOOL_X = points(12)


class Bubble(NamedTuple):
    """One turn of the chat, set at one size."""

    item: Item
    text: Paragraph
    cx: int
    cy: int

    @property
    def tool(self) -> bool:
        """Whether it is what happens between question and answer."""
        return self.item.mark == "tool"


def _outline(cx: float, cy: float, mine: bool) -> str:
    """A rounded rectangle, in points, whose lower corner on the speaker's side is nearly square."""
    left, right = (RADIUS, CORNER) if mine else (CORNER, RADIUS)
    r = RADIUS
    return (
        f"M{r} 0 H{cx - r} A{r} {r} 0 0 1 {cx} {r} V{cy - right} "
        f"A{right} {right} 0 0 1 {cx - right} {cy} H{left} "
        f"A{left} {left} 0 0 1 0 {cy - left} V{r} A{r} {r} 0 0 1 {r} 0 Z"
    )


def _style(item: Item, tone: Tone, size: int) -> Style:
    if item.mark == "tool":
        return Style(SIZE_MIN, tone.body, pitch=1.2, strong=tone.figure, code=tone.figure)
    if item.mark == "me":
        return Style(size, tone.background if tone.name == "accent" else INK, pitch=1.2)
    return Style(size, tone.strong, pitch=1.2, code=tone.strong)


def _bubble(item: Item, tone: Tone, size: int, room: int) -> Bubble | None:
    """*item* in a bubble as wide as its longest line; None when a word would break."""
    text = Paragraph(item.runs, _style(item, tone, size))
    inside = room - 2 * PADDING_X
    lines = wrap(*text[:2], inside)
    if not lines:
        return None
    # The width of the longest line would break in a renderer that sets it wider by a hair.
    cx = min(inside, round(max(lines) * 1.02))
    cy = text_height([text], inside) or 0
    return Bubble(
        item, text, cx + 2 * PADDING_X, cy + (0 if item.mark == "tool" else 2 * PADDING_Y)
    )


def _tool(bubble: Bubble, box: Box, y: int, tone: Tone) -> list[str]:
    """What the answerer does before it answers, beside a thin line."""
    x = box.x + TOOL_X
    place = Box(x + TOOL_X, y, bubble.cx, bubble.cy)
    ink = stroke(tone.idle, 1.5)
    return [
        line("Tool line", (x, y), (x, y + bubble.cy), ink),
        text_box(f"Tool {bubble.item.text[:30]}", place, [bubble.text]),
    ]


def _shapes(bubble: Bubble, box: Box, y: int, tone: Tone) -> list[str]:
    """The bubble on its speaker's side, its words on it."""
    if bubble.tool:
        return _tool(bubble, box, y, tone)
    mine = bubble.item.mark == "me"
    place = Box(box.right - bubble.cx if mine else box.x, y, bubble.cx, bubble.cy)
    own = tone.mark if tone.name == "accent" else ACCENT
    name = f"{'Question' if mine else 'Answer'} {bubble.item.text[:30]}"
    size = place.cx / points(1), place.cy / points(1)
    paint = fill(own if mine else tone.panel)
    text = Box(place.x + PADDING_X, y + PADDING_Y, place.cx - 2 * PADDING_X, place.cy)
    return [
        freeform(f"Bubble {name}", place, _outline(*size, mine), size, paint),
        text_box(name, text._replace(cy=place.cy - 2 * PADDING_Y), [bubble.text]),
    ]


def _alt(items: Sequence[Item]) -> str:
    said = {"me": "Question", "tool": "Then", "": "Answer"}
    return "Chat. " + " ".join(f"{said[item.mark]}: {item.text}" for item in items)


def draw(spec: Spec, box: Box, context: Context) -> Drawn:
    """All turns in one size: the largest at which the chat fits."""
    spec.holds(Bullets)
    spec.takes("title")
    items, tone = spec.items(".me", ".tool"), context.tone
    if not MIN_LINES <= len(items) <= MAX_LINES:
        raise ComponentError(f"holds {MIN_LINES} to {MAX_LINES} turns, not {len(items)}")
    heading, rest = draw_heading(spec.attrs.get("title", ""), box, context)
    room, gaps = round(rest.cx * BUBBLE_CX), len(items) - 1

    def bubbles(size: int) -> list[Bubble]:
        turns = (_bubble(item, tone, size, room) for item in items)
        return [turn for turn in turns if turn]

    def fits(size: int) -> bool:
        turns = bubbles(size)
        high = sum(turn.cy for turn in turns) + gaps * GAP
        return len(turns) == len(items) and high <= rest.cy

    size = largest(SIZE_MAX, SIZE_MIN, fits)
    if size is None:
        raise ComponentError(f"the chat does not fit at {SIZE_MIN / 100:g} pt; shorten it")
    turns = bubbles(size)
    gap = min(GAP_MAX, (rest.cy - sum(turn.cy for turn in turns)) // gaps)
    shapes, y = [], rest.y
    for turn in turns:
        shapes += _shapes(turn, rest, y, tone)
        y += turn.cy + gap
    used = y - gap - box.y
    chat = group("Chat", rest._replace(cy=y - gap - rest.y), shapes, alt=_alt(items))
    return Drawn([*heading, chat], used)
