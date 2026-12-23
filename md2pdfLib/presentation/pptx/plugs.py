"""Cards in the slots of one base, and one card that is about to go in."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from dataclasses import replace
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
    rectangle,
    rounded,
    stroke,
    whole,
)
from md2pdfLib.presentation.pptx.geometry import (  # noqa: E402
    SLIDE,
    Box,
    across,
    points,
)
from md2pdfLib.presentation.pptx.paths import freeform  # noqa: E402
from md2pdfLib.presentation.pptx.polygons import corners_of, polygons  # noqa: E402
from md2pdfLib.presentation.pptx.tones import (  # noqa: E402
    ACCENT,
    DEEP,
    INK,
    MINT,
    MIST,
    NIGHT,
    STRONG,
    TONES,
    WHITE,
    Tone,
    fill,
)
from md2pdfLib.presentation.pptx.typeset import (  # noqa: E402
    Style,
    body_style,
    fit,
    largest,
    measure,
    text_at,
)

MAX_CARDS = 6
# The base is a dark floor on every tone, so its texts use the dark tone's colours.
GROUND = replace(TONES["night"], background=INK, panel=NIGHT)

BASE_NAME, BASE_NAME_MIN = 2500, 1600
FLOOR_PADDING = points(10)
TEXT_FROM = 0.33

CARD_GAP = across(0.012)
# Above the first height the details of a card grow with it, up to the second.
CARD_HIGH, CARD_MAX = points(118), points(165)
# The next card is larger than the ones that sit, and hangs this far above its slot.
NEXT_WIDTH, SEATED = 1.6, 0.88
LIFT, LIFT_MIN, LIFT_MAX = 0.2, points(20), points(34)
RADIUS, EDGE = points(4), 1.35
NAME, NEXT_NAME, NAME_MIN = 1600, 2400, 1200
PADDING, NAME_AIR = points(6), points(3)
CONTACT, CONTACT_PITCH = points(5), points(10)
CONTACT_HIGH = points(8)
SOCKET_HIGH, SOCKET_ABOVE = points(12), points(5)
LABEL = 1400
# The distance of two core cells and the air between them, in cells.
CORE_PITCH, CORE_AIR = 1.25, 0.25
CORES_HIGH = points(11)


class Card(NamedTuple):
    """One module: its name, whether it is still above its slot, and its core cells."""

    name: str
    next: bool = False
    cores: int = 0


def _card(item: Item) -> Card:
    """The card an item names; a text after the name would have no place on it."""
    if item.head and item.body:
        raise ComponentError(f"'{item.text[:40]}' is a name only; put its text into ::: points")
    cores = whole(item.attrs, "cores") if "cores" in item.attrs else 0
    if cores > 16:
        raise ComponentError(f"cores={cores} are too many to count; draw 16 at most")
    return Card(item.text, item.mark == "next", cores)


def _cards(spec: Spec) -> list[Card]:
    """The cards from left to right."""
    cards = [_card(item) for item in spec.items(".next", "cores")]
    if not 2 <= len(cards) <= MAX_CARDS:
        raise ComponentError(f"has 2 to {MAX_CARDS} cards, not {len(cards)}")
    if sum(card.next for card in cards) > 1:
        raise ComponentError("one card at most is .next, the others sit in their slots")
    return cards


# One card


def _grown(box: Box) -> float:
    """How much larger the details of a card are than on a slide with text."""
    return max(1.0, box.cy / CARD_HIGH)


def _contacts(box: Box, color: str) -> str:
    """The contacts along the lower edge of a card."""
    scale = _grown(box)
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


def draw_card(card: Card, box: Box, name: Style, tone: Tone) -> str:
    """A card with its name, its chip or cores, and the contacts at its lower edge."""
    # On the accent the green card would only be an outline.
    green = STRONG if tone.background == ACCENT else ACCENT
    face, contacts = (green, DEEP) if card.next else (WHITE, MIST)
    shapes = [
        rounded(f"Card {card.name}", box, RADIUS, fill(face), stroke(DEEP, EDGE)),
        _contacts(box, contacts),
    ]
    y = box.y + (NAME_AIR if card.name else round(2 * _grown(box) * PADDING))
    if card.name:
        baseline = y + name.ascent
        shapes.append(
            text_at(
                f"Name {card.name}", box.x + box.cx // 2, baseline, card.name, name, align="ctr"
            )
        )
        y += name.line + NAME_AIR
    side, foot = (round(_grown(box) * each) for each in (PADDING, CONTACT_HIGH + PADDING))
    room = Box(box.x + side, y, box.cx - 2 * side, box.bottom - foot - y)
    if card.cores:
        shapes.append(_cores(card.cores, room))
    elif room.cy > points(6):
        chip = room.share(0.22, 0, 0.56, 1)
        shapes.append(rectangle("Chip", chip, fill(MINT)))
    return group(f"Plug {card.name}", box, shapes, alt=card.name)


# The row of cards


def _name_style(cards: Sequence[Card], boxes: Sequence[Box], biggest: int) -> Style:
    """One size for the names of all *cards*, whose boxes are *boxes*."""
    biggest = round(biggest / 100 * _grown(boxes[0])) * 100
    style = Style(biggest, INK if cards[0].next else DEEP, bold=True, pitch=1.2)
    for card, box in zip(cards, boxes, strict=True):
        style = fit(card.name, style, box.cx - PADDING, smallest=NAME_MIN)
    # Under the name there is room for the contacts, and for cores that can be counted.
    inside = CONTACT_HIGH + PADDING + 2 * NAME_AIR + (CORES_HIGH if cards[0].cores else 0)
    size = largest(style.size, NAME_MIN, lambda size: style.at(size).line + inside <= boxes[0].cy)
    if size is None:
        raise ComponentError("has no room for its cards; give it more height=")
    return style.at(size)


def _boxes(cards: Sequence[Card], zone: Box) -> list[Box]:
    """Where the cards stand in *zone*, whose lower edge is the floor."""
    columns = zone.columns([NEXT_WIDTH if card.next else 1 for card in cards], CARD_GAP)
    lift = min(max(round(LIFT * zone.cy), LIFT_MIN), LIFT_MAX)
    high = min(CARD_MAX, zone.cy - lift)
    seated = round(SEATED * high)
    return [
        Box(c.x, zone.bottom - lift - high, c.cx, high)
        if card.next
        else Box(c.x, zone.bottom - seated, c.cx, seated)
        for card, c in zip(cards, columns, strict=True)
    ]


def _socket(name: str, box: Box, floor: int) -> str:
    """The slot under the card at *box*, over the card's contacts."""
    side, above, high = (round(_grown(box) * n) for n in (PADDING, SOCKET_ABOVE, SOCKET_HIGH))
    place = Box(box.x + side, floor - above, box.cx - 2 * side, high)
    return rounded(f"Slot {name}", place, points(1.5), fill(NIGHT))


def _way_down(box: Box, floor: int, ink: str) -> list[str]:
    """Two dotted lines and an arrow from the card at *box* to its slot."""
    scale = _grown(box)
    top, bottom = box.bottom + points(3), floor - round(scale * SOCKET_ABOVE) - points(2)
    dots, side = stroke(ink, 1.8 * scale, dash="dot", cap="rnd"), round(2 * scale * PADDING)
    size = min(round(scale * points(11)), bottom - top)
    middle = Box(box.x + (box.cx - size) // 2, (top + bottom - size) // 2, size, size)
    return [
        *(
            line("Way into the slot", (x, top), (x, bottom), dots)
            for x in (box.x + side, box.right - side)
        ),
        freeform("Arrow into the slot", middle, "M0 0L2 0L1 1.4Z", (2, 1.4), fill(ink)),
    ]


def draw_cards(cards: Sequence[Card], zone: Box, tone: Tone) -> list[str]:
    """The cards on the lower edge of *zone*, their slots, and the way of the next one."""
    boxes = _boxes(cards, zone)
    pairs = list(zip(cards, boxes, strict=True))
    seated = [pair for pair in pairs if not pair[0].next]
    size = _name_style(*zip(*seated, strict=True), NAME) if seated else None
    shapes = []
    for card, box in pairs:
        style = _name_style([card], [box], NEXT_NAME) if card.next or size is None else size
        shapes.append(draw_card(card, box, style, tone))
        shapes.append(_socket(card.name, box, zone.bottom))
        if card.next:
            shapes += _way_down(box, zone.bottom, tone.outline)
    return shapes


# The base


def _floor_text(spec: Spec, box: Box, context: Context) -> tuple[list[str], int]:
    """The base's name at the top of *box*, its points beside or under it, and their height."""
    name = spec.attrs.get("base", "")
    if not name:
        raise ComponentError('needs base="…", the name of what the cards plug into')
    children = spec.all(Spec)
    if len(children) > 1 or any(child.kind != "points" for child in children):
        raise ComponentError("holds one ::: points beside its list, and no other component")
    smallest = Style(BASE_NAME_MIN, GROUND.title, bold=True, pitch=1.2)
    wide = round(TEXT_FROM * box.cx) - CARD_GAP
    beside = bool(children) and measure(name, smallest) <= wide
    style = fit(name, smallest.at(BASE_NAME), wide if beside else box.cx, smallest=BASE_NAME_MIN)
    # Beside the points, its capitals start as high as those of their heads.
    shapes, high = [text_at("Base", box.x, box.y + style.ascent, name, style)], style.line
    for child in children:
        place = box.share(TEXT_FROM, 0, 1 - TEXT_FROM, 1)
        if not beside:
            place = box._replace(y=box.y + high + PADDING, cy=box.cy - high - PADDING)
        drawn = context.draw(child, place, context.on(GROUND).within(box))
        shapes += drawn.shapes
        high = max(high, place.y - box.y + drawn.cy)
    return shapes, high


def _label(spec: Spec, boxes: Sequence[Box], box: Box, context: Context) -> list[str]:
    """The small line over the seated cards."""
    text = spec.attrs.get("label", "")
    if not text:
        return []
    style = body_style(context.tone, LABEL)
    seated = min(boxes, key=lambda each: -each.y)
    baseline = seated.y - points(9)
    right = max((each.x for each in boxes if each.y < seated.y), default=box.right)
    room = right - CARD_GAP - box.x
    if measure(text, style) > room:
        raise ComponentError(f"label='{text}' is longer than the cards under it")
    return [text_at("Label", box.x, baseline, text, style)]


def draw(spec: Spec, box: Box, context: Context) -> Drawn:
    """The base at the foot of *box*, the cards on it."""
    spec.holds(Bullets, Spec)
    spec.takes("base", "label")
    cards, bleed = _cards(spec), context.bleed
    # The source line crosses the whole slide, so the floor lies under all of it or none.
    full = (bleed.x, bleed.right, bleed.bottom) == (0, SLIDE.right, SLIDE.bottom)
    margin = 0 if full else 2 * PADDING
    inner = Box(box.x + margin, box.y, box.cx - 2 * margin, box.cy)
    _, high = _floor_text(spec, inner, context)
    top = box.bottom - high - FLOOR_PADDING * (1 if full else 2)
    texts, _ = _floor_text(spec, inner._replace(y=top + FLOOR_PADDING, cy=high), context)
    floor = (
        Box(0, top, SLIDE.cx, SLIDE.bottom - top)
        if full
        else Box(box.x, top, box.cx, box.bottom - top)
    )
    zone = Box(inner.x, box.y, inner.cx, top - box.y)
    drawing = group("Plugins", zone, draw_cards(cards, zone, context.tone), _alt(spec, cards))
    shapes = [rectangle("Base plate", floor, fill(GROUND.background)), drawing]
    shapes += [*_label(spec, _boxes(cards, zone), zone, context), *texts]
    ground = GROUND if full else None
    return Drawn(shapes, box.cy, foot=ground, page=ground)


def _alt(spec: Spec, cards: Sequence[Card]) -> str:
    """The figure in words, for a screen reader."""
    names = ", ".join(card.name for card in cards if not card.next)
    coming = "".join(f"; {card.name} is about to be plugged in" for card in cards if card.next)
    return f"{spec.attrs['base']} with the plugins {names}{coming}"


def draw_section(spec: Spec, box: Box, context: Context) -> Drawn:
    """A card with eight cores over its free slot, for the half beside a section's title."""
    spec.takes()
    bleed, floor = context.bleed, box.y + round(0.8 * box.cy)
    left, middle, right = box._replace(cy=floor - box.y).columns((1, 2, 1), 2 * CARD_GAP)
    style = Style(NAME, INK)
    shapes = [
        rectangle(
            "Base plate",
            Box(bleed.x, floor, bleed.cx, bleed.bottom - floor),
            fill(GROUND.background),
        )
    ]
    for card, place in (
        (Card(""), left.share(0, 0.62, 1, 0.38)),
        (Card("", next=True, cores=8), middle.share(0, 0.05, 1, 0.75)),
        (Card(""), right.share(0, 0.62, 1, 0.38)),
    ):
        shapes += [draw_card(card, place, style, context.tone), _socket(card.name, place, floor)]
        if card.next:
            shapes += _way_down(place, floor, context.tone.outline)
    alt = "A card with eight cores above its free slot, between two cards that sit in theirs"
    return Drawn([group("Plugins", box, shapes, alt=alt)], box.cy)
