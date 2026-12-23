"""Cards in the slots of one base, and one card that is about to go in."""

from __future__ import annotations

import itertools
import sys
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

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
    stroke,
    whole,
)
from md2pdfLib.presentation.pptx.geometry import (  # noqa: E402
    SLIDE,
    Box,
    across,
    around,
    points,
)
from md2pdfLib.presentation.pptx.plug_cards import (  # noqa: E402
    PADDING,
    Card,
    draw_card,
    name_style,
    socket,
    way_down,
)
from md2pdfLib.presentation.pptx.tones import INK, MIST, NIGHT, TONES, Tone, fill  # noqa: E402
from md2pdfLib.presentation.pptx.typeset import (  # noqa: E402
    Style,
    body_style,
    fit,
    measure,
    text_at,
)

MAX_CARDS = 6
# The base is a dark floor on every tone, so its texts use the dark tone's colours.
GROUND = replace(TONES["night"], background=INK, panel=NIGHT)

BASE_NAME, BASE_NAME_MIN = 2500, 1600
FLOOR_PADDING = points(10)
TEXT_FROM = 0.33
# The edge of the base on a dark slide.
FLOOR_EDGE = 0.75

CARD_GAP = across(0.012)
# Above the first height the details of the cards grow with them, up to the second.
CARD_HIGH, CARD_MAX = points(118), points(165)
# The next card is larger than the ones that sit, and hangs this far above its slot.
NEXT_WIDTH, SEATED = 1.6, 0.76
LIFT, LIFT_MIN, LIFT_MAX = 0.25, points(28), points(44)
LABEL, LABEL_ROOM = 1400, points(26)


def _card(item: Item) -> Card:
    """The card an item names; a text after the name would have no place on it."""
    if item.head and item.body:
        raise ComponentError(f"'{item.text[:40]}' is a name only; put its text into ::: points")
    cores = whole(item.attrs, "cores") if "cores" in item.attrs else 0
    if cores > 16:
        raise ComponentError(f"cores={cores} are too many to count; draw 16 at most")
    return Card(item.runs, item.mark == "next", cores)


def _cards(spec: Spec) -> list[Card]:
    """The cards from left to right."""
    cards = [_card(item) for item in spec.items(".next", "cores")]
    if not 2 <= len(cards) <= MAX_CARDS:
        raise ComponentError(f"has 2 to {MAX_CARDS} cards, not {len(cards)}")
    if sum(card.next for card in cards) > 1:
        raise ComponentError("one card at most is .next, the others sit in their slots")
    return cards


# The row of cards


def _boxes(cards: Sequence[Card], zone: Box) -> list[Box]:
    """Where the cards stand in *zone*, whose lower edge is the floor."""
    columns = zone.columns([NEXT_WIDTH if card.next else 1 for card in cards], CARD_GAP)
    if not any(card.next for card in cards):
        high = min(CARD_MAX, zone.cy)
        return [Box(c.x, zone.bottom - high, c.cx, high) for c in columns]
    lift = min(max(round(LIFT * zone.cy), LIFT_MIN), LIFT_MAX)
    high = min(CARD_MAX, zone.cy - lift)
    seated = round(SEATED * high)
    return [
        Box(c.x, zone.bottom - lift - high, c.cx, high)
        if card.next
        else Box(c.x, zone.bottom - seated, c.cx, seated)
        for card, c in zip(cards, columns, strict=True)
    ]


def draw_cards(cards: Sequence[Card], zone: Box, tone: Tone) -> list[str]:
    """The cards on the lower edge of *zone*, their slots, and the way of the next one."""
    boxes = _boxes(cards, zone)
    pairs = list(zip(cards, boxes, strict=True))
    scale = max(1.0, max(box.cy for box in boxes) / CARD_HIGH)
    seated = [pair for pair in pairs if not pair[0].next]
    size, cores = name_style(*zip(*seated, strict=True), scale), any(c.cores for c, _ in seated)
    shapes = []
    for card, box in pairs:
        style = name_style([card], [box], scale) if card.next else size
        shapes.append(draw_card(card, box, style, tone, scale, cores=cores and not card.next))
        shapes.append(socket(card, box, zone.bottom, scale))
        if card.next:
            shapes += way_down(box, zone.bottom, tone.outline, scale)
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


def _label(spec: Spec, cards: Sequence[Card], boxes: Sequence[Box], tone: Tone) -> list[str]:
    """The small line over the seated cards, over the wider part when the next one parts them."""
    text = spec.attrs.get("label", "")
    if not text:
        return []
    pairs = zip(cards, boxes, strict=True)
    parts = [
        around(*(box for _, box in part))
        for coming, part in itertools.groupby(pairs, key=lambda pair: pair[0].next)
        if not coming
    ]
    over, style = max(parts, key=lambda part: part.cx), body_style(tone, LABEL)
    if measure(text, style) > over.cx:
        raise ComponentError(f"label='{text}' is longer than the cards under it")
    return [text_at("Label", over.x, over.y - points(9), text, style)]


def _base(floor: Box, tone: Tone) -> list[str]:
    """The dark floor; on a dark slide a line shows where it begins."""
    shapes = [rectangle("Base plate", floor, fill(GROUND.background))]
    if tone.dark:
        ink, y = stroke(MIST, FLOOR_EDGE), floor.y
        shapes.append(line("Base edge", (floor.x, y), (floor.right, y), ink))
    return shapes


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
    # The next card leaves room over the others, where the label stands.
    above = LABEL_ROOM if spec.attrs.get("label") and not any(card.next for card in cards) else 0
    zone = Box(inner.x, box.y + above, inner.cx, top - box.y - above)
    drawing = group("Plugins", zone, draw_cards(cards, zone, context.tone), _alt(spec, cards))
    shapes = [*_base(floor, context.tone), drawing]
    shapes += [*_label(spec, cards, _boxes(cards, zone), context.tone), *texts]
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
    # These cards have no name, so any style does.
    style = Style(1600, INK)
    shapes = _base(Box(bleed.x, floor, bleed.cx, bleed.bottom - floor), context.tone)
    for card, place, scale in (
        (Card(()), left.share(0, 0.62, 1, 0.38), 1),
        (Card((), next=True, cores=8), middle.share(0, 0.05, 1, 0.75), 1.7),
        (Card(()), right.share(0, 0.62, 1, 0.38), 1),
    ):
        shapes.append(draw_card(card, place, style, context.tone, scale))
        shapes.append(socket(card, place, floor, scale))
        if card.next:
            shapes += way_down(place, floor, context.tone.outline, scale)
    alt = "A card with eight cores above its free slot, between two cards that sit in theirs"
    return Drawn([group("Plugins", box, shapes, alt=alt)], box.cy)
