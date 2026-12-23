"""One card that plugs into a base: its name, its chip or cores, its contacts and its slot."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path
from typing import NamedTuple

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.content import Run, plain  # noqa: E402
from md2pdfLib.presentation.pptx.drawing import (  # noqa: E402
    ComponentError,
    group,
    line,
    rounded,
    stroke,
)
from md2pdfLib.presentation.pptx.geometry import Box, points  # noqa: E402
from md2pdfLib.presentation.pptx.paths import freeform  # noqa: E402
from md2pdfLib.presentation.pptx.polygons import corners_of, polygons  # noqa: E402
from md2pdfLib.presentation.pptx.pptx_common import NO_LINE  # noqa: E402
from md2pdfLib.presentation.pptx.tones import (  # noqa: E402
    ACCENT,
    DEEP,
    INK,
    MINT,
    MIST,
    NIGHT,
    STRONG,
    WHITE,
    Tone,
    fill,
)
from md2pdfLib.presentation.pptx.typeset import Style, fit, largest, text_at  # noqa: E402

ARROW = points(14)
RADIUS, EDGE = points(4), 1.35
NAME, NEXT_NAME, NAME_MIN = 1600, 2400, 1200
PADDING, NAME_AIR = points(6), points(3)
CONTACT, CONTACT_PITCH = points(5), points(10)
CONTACT_HIGH = points(8)
SOCKET_HIGH, SOCKET_ABOVE = points(12), points(5)
# The distance of two core cells and the air between them, in cells.
CORE_PITCH, CORE_AIR = 1.25, 0.25
CORES_HIGH = points(11)
# The sign for a chip on a card without cores: its side, and how far its pins stand out.
CHIP, CHIP_MIN, PIN = points(28), points(20), 0.16
# The rim of the free slot.
RIM = 1.6


class Card(NamedTuple):
    """One module: its name, whether it is still above its slot, and its core cells."""

    runs: tuple[Run, ...]
    next: bool = False
    cores: int = 0

    @property
    def name(self) -> str:
        """Its name without styling."""
        return plain(self.runs)


def _contacts(box: Box, color: str, scale: float) -> str:
    """The contacts along the lower edge of a card."""
    wide, high, pitch = (round(scale * each) for each in (CONTACT, CONTACT_HIGH, CONTACT_PITCH))
    count = (box.cx - round(2 * scale * PADDING)) // pitch
    first = box.x + (box.cx - (count - 1) * pitch - wide) // 2
    each = [Box(first + n * pitch, box.bottom - high, wide, high) for n in range(count)]
    return polygons("Contacts", map(corners_of, each), fill(color))


def _cores(count: int, box: Box) -> str:
    """*count* square cells in the middle of *box*, on the rows that make them largest."""

    def side(rows: int) -> float:
        columns = -(-count // rows)
        return min(
            box.cx / (columns * CORE_PITCH - CORE_AIR), box.cy / (rows * CORE_PITCH - CORE_AIR)
        )

    rows = max((1, 2, 4), key=side)
    columns, size = -(-count // rows), side(rows)
    left = box.x + (box.cx - size * (columns * CORE_PITCH - CORE_AIR)) / 2
    top = box.y + (box.cy - size * (rows * CORE_PITCH - CORE_AIR)) / 2
    cells = (
        Box(
            round(left + n % columns * CORE_PITCH * size),
            round(top + n // columns * CORE_PITCH * size),
            round(size),
            round(size),
        )
        for n in range(count)
    )
    return polygons("Cores", map(corners_of, cells), fill(DEEP))


def _chip(box: Box, scale: float) -> list[str]:
    """The sign for a chip in the middle of *box*: a square with three pins on each side."""
    side = min(round(scale * CHIP), round(box.cy / (1 + 2 * PIN)))
    x, y, reach = box.x + box.cx // 2, box.y + box.cy // 2, round((0.5 + PIN) * side)
    ways = [round(n * side / 4) for n in (-1, 0, 1)]
    pins = [[(x - reach, y + way), (x + reach, y + way)] for way in ways]
    pins += [[(x + way, y - reach), (x + way, y + reach)] for way in ways]
    body = Box(x - side // 2, y - side // 2, side, side)
    return [
        polygons("Pins", pins, ink=stroke(DEEP, EDGE), closed=False),
        rounded("Chip", body, side // 8, fill(MINT), stroke(DEEP, EDGE)),
    ]


def draw_card(
    card: Card, box: Box, name: Style, tone: Tone, scale: float, *, cores: bool = False
) -> str:
    """A card with its name, its chip or cores, and the contacts at its lower edge.

    *scale* enlarges its details. *cores* says that a card of its row has some, so that all names
    stand on one line.
    """
    # On the accent the green card would only be an outline.
    green = STRONG if tone.background == ACCENT else ACCENT
    face, contacts = (green, DEEP) if card.next else (WHITE, MIST)
    shapes = [
        rounded(f"Card {card.name}", box, RADIUS, fill(face), stroke(DEEP, EDGE)),
        _contacts(box, contacts, scale),
    ]
    side, foot = (round(scale * each) for each in (PADDING, CONTACT_HIGH + PADDING))
    air = NAME_AIR if card.name else 2 * side
    named = name.line if card.name else 0
    room = Box(box.x + side, box.y + air, box.cx - 2 * side, box.cy - foot - 2 * air - named)
    if not (cores or card.cores):
        # The name and the chip stand in the middle of the card.
        high = min(room.cy, round(scale * CHIP * (1 + 2 * PIN)))
        high = high if high >= CHIP_MIN else 0
        room = room._replace(y=room.y + (room.cy - high) // 2, cy=high)
    if card.name:
        middle, baseline = box.x + box.cx // 2, room.y + name.ascent
        shapes.append(text_at(f"Name {card.name}", middle, baseline, card.runs, name, align="ctr"))
        room = room._replace(y=room.y + named + (NAME_AIR if room.cy else 0))
    if card.cores:
        shapes.append(_cores(card.cores, room))
    elif room.cy >= CHIP_MIN:
        shapes += _chip(room, scale)
    return group(f"Plug {card.name}", box, shapes, alt=card.name)


def name_style(cards: Sequence[Card], boxes: Sequence[Box], scale: float) -> Style:
    """One size for the names of all *cards*, whose boxes are *boxes*."""
    biggest = round((NEXT_NAME if cards[0].next else NAME) / 100 * scale) * 100
    style = Style(biggest, INK if cards[0].next else DEEP, bold=True, pitch=1.2)
    for card, box in zip(cards, boxes, strict=True):
        style = fit(card.runs, style, box.cx - PADDING, smallest=NAME_MIN)
    # Under the name there is room for the contacts, and for cores that can be counted.
    inside = round(scale * (CONTACT_HIGH + PADDING)) + 2 * NAME_AIR
    inside += CORES_HIGH if any(card.cores for card in cards) else 0
    size = largest(style.size, NAME_MIN, lambda size: style.at(size).line + inside <= boxes[0].cy)
    if size is None:
        raise ComponentError("has no room for its cards; give it more height=")
    return style.at(size)


def socket(card: Card, box: Box, floor: int, scale: float) -> str:
    """The slot under *card* at *box*, over its contacts; a free one has a rim in its colour."""
    side, above, high = (round(scale * n) for n in (PADDING, SOCKET_ABOVE, SOCKET_HIGH))
    place = Box(box.x + side, floor - above, box.cx - 2 * side, high)
    rim = stroke(ACCENT, RIM) if card.next else NO_LINE
    return rounded(f"Slot {card.name}", place, points(1.5), fill(NIGHT), rim)


def way_down(box: Box, floor: int, ink: str, scale: float) -> list[str]:
    """Two dashed lines and an arrow from the card at *box* to its slot."""
    top, bottom = box.bottom + points(3), floor - round(scale * SOCKET_ABOVE) - points(2)
    dashes, side = stroke(ink, 1.5 * scale, dash="sysDash"), round(2 * scale * PADDING)
    size = min(round(scale * ARROW), bottom - top)
    middle = Box(box.x + (box.cx - size) // 2, (top + bottom - size) // 2, size, size)
    return [
        *(
            line("Way into the slot", (x, top), (x, bottom), dashes)
            for x in (box.x + side, box.right - side)
        ),
        freeform("Arrow into the slot", middle, "M0 0L2 0L1 1.4Z", (2, 1.4), fill(ink)),
    ]
