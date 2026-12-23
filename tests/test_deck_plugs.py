"""The socket: cards that sit, one that hangs above its slot, and the base under them."""

from __future__ import annotations

import re
from dataclasses import replace

import pytest
from deck_samples import SAMPLES
from pptx_deck import BODY, MakeContext, boxes, contrast, item, listed, named
from pptx_shapes import box_of, everything, figures, shapes, text_colors

from md2pdfLib.presentation.pptx.components import draw
from md2pdfLib.presentation.pptx.content import Item, Run, Spec
from md2pdfLib.presentation.pptx.drawing import ComponentError
from md2pdfLib.presentation.pptx.geometry import SLIDE, Box, points
from md2pdfLib.presentation.pptx.plugs import GROUND
from md2pdfLib.presentation.pptx.tones import ACCENT, NIGHT, STRONG, TONES, WHITE, fill

SAMPLE = SAMPLES["plugs"]
ALONE = replace(SAMPLE, blocks=SAMPLE.blocks[:1])
LOW = BODY._replace(cy=points(135))


def _card(name: str, *marks: str, **attrs: str) -> Item:
    return Item((Run(name, marks=marks, attrs=attrs, span=1 if marks or attrs else 0),))


def _next(name: str = "Next", **attrs: str) -> Item:
    return _card(name, "next", **attrs)


def _drawn(spec: Spec, context: MakeContext, box: Box = BODY, tone: str = "white") -> str:
    return everything(draw(spec, box, context(tone)))


@pytest.mark.parametrize(
    ("spec", "message"),
    [
        (listed("plugs", _card("A"), base="B"), "2 to 6 cards, not 1"),
        (listed("plugs", _card("A"), _card("B")), 'needs base="'),
        (listed("plugs", _next("A"), _next("B"), base="C"), "one card at most is .next"),
        (listed("plugs", _card("A"), _next("B", cores="17"), base="C"), "cores=17 are too many"),
        (listed("plugs", item("A", "text"), _card("B"), base="C"), "is a name only"),
        (
            replace(SAMPLE, blocks=(*SAMPLE.blocks, SAMPLES["points"])),
            "one ::: points beside its list",
        ),
        (
            replace(SAMPLE, blocks=(SAMPLE.blocks[0], SAMPLES["stats"])),
            "one ::: points beside its list",
        ),
        (
            listed("plugs", _card("A"), _card("B"), base="C", label="word " * 60),
            "longer than the cards under it",
        ),
        (
            listed("plugs", _card("A"), _next("B"), base="C", label="word " * 12),
            "longer than the cards under it",
        ),
    ],
)
def test_a_socket_that_would_look_broken_is_refused(spec: Spec, message: str, context: MakeContext):
    with pytest.raises(ComponentError, match=rf"^::: plugs: .*{re.escape(message)}"):
        draw(spec, BODY, context())


# The cards


def test_only_the_next_card_is_above_its_slot(context: MakeContext):
    xml = _drawn(SAMPLE, context)
    floor = box_of(xml, "Base plate").y
    seated, coming = box_of(xml, "Card Nvidia"), box_of(xml, "Card SpacemiT K3")
    assert seated.bottom == floor and coming.bottom < box_of(xml, "Slot SpacemiT K3").y
    assert coming.cx > seated.cx and coming.cy > seated.cy
    assert len(shapes(xml, "Arrow into the slot")) == 1 and len(shapes(xml, "Slot")) == 3
    assert figures(named(xml, "Cores")) == 8
    assert box_of(xml, "Label").y < seated.y


@pytest.mark.parametrize("box", [LOW, BODY])
def test_the_next_card_hangs_clearly_above_its_slot(box: Box, context: MakeContext):
    xml = _drawn(ALONE, context, box)
    gap = box_of(xml, "Slot SpacemiT K3").y - box_of(xml, "Card SpacemiT K3").bottom
    assert gap >= points(22) and box_of(xml, "Arrow into the slot").cy >= points(13)
    ways = [boxes(shape)[0] for shape in shapes(xml, "Way into the slot")]
    assert len(ways) == 2 and all(way.cy > points(15) for way in ways)


@pytest.mark.parametrize("tone", TONES)
def test_the_free_slot_can_be_seen_on_every_tone(tone: str, context: MakeContext):
    xml = _drawn(ALONE, context, tone=tone)
    free, taken = named(xml, "Slot SpacemiT K3"), named(xml, "Slot AMD")
    rim = re.search(r"<a:ln .*?</a:ln>", free)
    assert rim and contrast(rim[0], GROUND.background) >= 3 and contrast(rim[0], NIGHT) >= 3
    assert "<a:ln " not in taken
    edges = shapes(xml, "Base edge")
    assert len(edges) == TONES[tone].dark
    assert all(contrast(edge, TONES[tone].background) >= 3 for edge in edges)
    assert all(boxes(edge)[0].y == box_of(xml, "Base plate").y for edge in edges)


def test_high_cards_have_large_names_and_the_plugs_are_told_in_words(context: MakeContext):
    sizes = []
    for cy in (BODY.cy, BODY.cy // 2):
        xml = _drawn(ALONE, context, BODY._replace(cy=cy))
        sizes += [int(s) for s in re.findall(r'sz="(\d+)"', named(xml, "Name Nvidia"))]
    assert sizes[0] > 1.2 * sizes[1]
    assert "with the plugins Nvidia, AMD; SpacemiT K3 is about to be plugged in" in xml


def test_no_card_grows_beyond_its_largest_size(context: MakeContext):
    tall = BODY._replace(cy=2 * BODY.cy)
    assert box_of(_drawn(ALONE, context, tall), "Card SpacemiT K3").cy == points(165)
    seated = listed("plugs", _card("A"), _card("B"), base="C")
    assert box_of(_drawn(seated, context, tall), "Card A").cy == points(165)


def test_a_chip_on_a_card_is_a_small_sign_and_not_a_field(context: MakeContext):
    xml = _drawn(ALONE, context)
    card, chip, name = (box_of(xml, each) for each in ("Card Nvidia", "Chip", "Name Nvidia"))
    assert chip.cx == chip.cy and points(20) < chip.cx < points(42)
    assert card.x < chip.x and name.bottom <= chip.y and chip.bottom < card.bottom - points(10)
    assert figures(named(xml, "Pins")) == 6 and "<a:ln " in named(xml, "Chip")
    above, below = name.y - card.y, box_of(xml, "Contacts").y - box_of(xml, "Pins").bottom
    assert abs(above - below) < points(12), "name and chip stand in the middle"


def test_a_low_card_has_its_name_in_the_middle_and_no_chip(context: MakeContext):
    xml = _drawn(ALONE, context, LOW)
    card, name = box_of(xml, "Card Nvidia"), box_of(xml, "Name Nvidia")
    assert not shapes(xml, "Chip")
    above, below = name.y - card.y, box_of(xml, "Contacts").y - name.bottom
    assert abs(above - below) <= points(6.5)


def test_the_names_stand_on_one_line_when_one_card_has_cores(context: MakeContext):
    spec = listed("plugs", _card("A"), _card("B", cores="8"), _card("C"), base="D")
    xml = _drawn(spec, context)
    assert len({box_of(xml, f"Name {name}").y for name in "ABC"}) == 1


@pytest.mark.parametrize("order", [(0, 1), (1, 0)])
@pytest.mark.parametrize("points_high", range(60, 150, 6))
def test_cores_can_be_counted_or_the_build_stops(
    order: tuple[int, int], points_high: int, context: MakeContext
):
    cards = _card("A"), _card("B", cores="8")
    spec = listed("plugs", *(cards[n] for n in order), base="C")
    try:
        xml = _drawn(spec, context, BODY._replace(cy=points(points_high)))
    except ComponentError as error:
        assert "no room for its cards" in str(error) and points_high < 100
        return
    cores, name = box_of(xml, "Cores"), box_of(xml, "Name B")
    assert cores.cy >= points(10) and name.bottom <= cores.y
    assert cores.bottom < box_of(xml, "Contacts").y


def test_cores_take_the_rows_that_make_them_largest(context: MakeContext):
    def shape(count: int) -> Box:
        spec = listed("plugs", _card("A"), _next("B", cores=str(count)), base="C")
        return box_of(_drawn(spec, context, BODY._replace(cx=BODY.cx // 2)), "Cores")

    eight, one = shape(8), shape(1)
    assert eight.cx == pytest.approx(4.75 / 2.25 * eight.cy, rel=0.01), "two rows of four"
    assert one.cx == one.cy


def test_links_and_struck_names_stay(context: MakeContext):
    names = Item((Run("Nvidia", link="https://x"),)), Item((Run("AMD", strike=True),))
    xml = _drawn(listed("plugs", *names, base="B"), context)
    assert "link:https://x" in named(xml, "Name Nvidia") and "sngStrike" in named(xml, "Name AMD")


# The label


@pytest.mark.parametrize(
    ("cards", "over"),
    [
        ((_card("A"), _card("B"), _next()), "A"),
        ((_next(), _card("A"), _card("B")), "A"),
        ((_card("A"), _next(), _card("B"), _card("C")), "B"),
    ],
)
def test_the_label_stands_over_the_seated_cards(
    cards: tuple[Item, ...], over: str, context: MakeContext
):
    xml = _drawn(listed("plugs", *cards, base="D", label="These are loaded"), context)
    label, card, coming = (box_of(xml, name) for name in ("Label", f"Card {over}", "Card Next"))
    assert label.x == card.x and label.bottom < card.y
    assert not label.meets(coming)


def test_a_label_over_high_cards_stays_in_the_figures_room(context: MakeContext):
    cards = listed("plugs", _card("A"), _card("B"), base="C", label="These are loaded")
    label = box_of(_drawn(cards, context, LOW), "Label")
    assert label.y >= LOW.y


# The base


def test_the_base_reaches_the_slides_foot_and_colours_what_stands_there(context: MakeContext):
    drawn = draw(SAMPLE, BODY, context())
    floor = box_of(everything(drawn), "Base plate")
    assert (floor.x, floor.right, floor.bottom) == (0, SLIDE.right, SLIDE.bottom)
    assert drawn.foot == drawn.page == GROUND


def test_the_base_keeps_to_its_column_beside_a_neighbour(context: MakeContext):
    beside = context().within(SLIDE._replace(cx=SLIDE.cx // 2))
    box = BODY._replace(cx=SLIDE.cx // 2 - BODY.x)
    drawn = draw(SAMPLE, box, beside)
    floor, base = (box_of(everything(drawn), name) for name in ("Base plate", "Base"))
    assert (floor.x, floor.right, floor.bottom) == (box.x, box.right, box.bottom)
    assert base.x > floor.x and drawn.foot is None and drawn.page is None


def test_a_long_name_of_the_base_has_its_text_under_it(context: MakeContext):
    long = replace(SAMPLE, attrs={"base": "A runtime with a rather long name of its own"})
    for spec, beside in ((SAMPLE, True), (long, False)):
        xml = _drawn(spec, context)
        base, text = box_of(xml, "Base"), box_of(xml, "Open")
        assert (text.x > base.right) is beside and (text.y >= base.bottom) is not beside
        assert text.y > box_of(xml, "Base plate").y


@pytest.mark.parametrize("tone", TONES)
def test_every_text_of_the_plugs_is_readable(tone: str, context: MakeContext):
    xml = _drawn(SAMPLE, context, tone=tone)
    green = STRONG if tone == "accent" else ACCENT
    assert fill(green) in named(xml, "Card SpacemiT K3"), "it would be lost on its own colour"
    grounds = {
        "Name Nvidia": WHITE,
        "Name SpacemiT K3": green,
        "Label": TONES[tone].background,
        "Base": GROUND.background,
        "Open": GROUND.background,
    }
    for name, ground in grounds.items():
        assert all(contrast(color, ground) >= 4.5 for color in text_colors(named(xml, name))), name
