"""The chip, the plugs, the vectors and the path: what they show, and what they refuse."""

from __future__ import annotations

import re
from dataclasses import replace
from pathlib import Path

import pytest
from deck_samples import SAMPLES
from pptx_deck import (
    BODY,
    MakeContext,
    boxes,
    contrast,
    draw_deck,
    item,
    listed,
    named,
    section,
    slide_xml,
    table,
)

from md2pdfLib.presentation.pptx.columns import text_columns
from md2pdfLib.presentation.pptx.components import draw
from md2pdfLib.presentation.pptx.content import Bullets, Item, Run, Spec
from md2pdfLib.presentation.pptx.drawing import ComponentError, Drawn
from md2pdfLib.presentation.pptx.geometry import SLIDE, Box, points
from md2pdfLib.presentation.pptx.isometric import Block, Sides, View, solids
from md2pdfLib.presentation.pptx.path import SIZE, SIZE_LARGE
from md2pdfLib.presentation.pptx.plugs import GROUND
from md2pdfLib.presentation.pptx.polygons import polygons
from md2pdfLib.presentation.pptx.section_slide import HALF
from md2pdfLib.presentation.pptx.tones import ACCENT, NIGHT, STRONG, TONES, WHITE, fill
from md2pdfLib.presentation.pptx.typeset import Style, block, measure, text_height, wrap

KINDS = "path", "chip", "plugs", "spec"
WHITE_TONE = TONES["white"]


def _shapes(xml: str, start: str) -> list[str]:
    """Every shape whose name begins with *start*."""
    found = re.findall(r"<p:(?:sp|cxnSp)>.*?</p:(?:sp|cxnSp)>", xml, re.S)
    return [shape for shape in found if f'name="{start}' in shape]


def _box(xml: str, name: str) -> Box:
    return boxes(named(xml, name))[0]


def _all(drawn: Drawn) -> str:
    return "".join((*drawn.behind, *drawn.shapes))


def _figures(shape: str) -> int:
    """How many polygons or lines a freeform holds."""
    return shape.count("<a:moveTo>")


def _card(name: str, **attrs: str) -> Item:
    mark = ("next",) if attrs else ()
    return Item((Run(name, marks=mark, attrs=attrs, span=1 if attrs else 0),))


# All of them


@pytest.mark.parametrize("kind", KINDS)
def test_a_second_drawing_in_the_height_it_took_is_the_same(kind: str, context: MakeContext):
    first = draw(SAMPLES[kind], BODY, context())
    again = draw(SAMPLES[kind], BODY._replace(cy=first.cy), context())
    assert first.cy <= BODY.cy
    assert again == first


@pytest.mark.parametrize("kind", KINDS)
def test_a_figure_is_one_group_with_a_description_and_few_objects(kind: str, context: MakeContext):
    xml = _all(draw(SAMPLES[kind], BODY, context()))
    assert re.search(r'<p:grpSp>.*?<p:cNvPr id="\d+" name="[^"]+" descr="[^"]{10,}', xml, re.S)
    assert len(re.findall(r"<p:(?:sp|cxnSp)>", xml)) < 80


def test_a_wide_freeform_stays_in_the_range_of_a_paths_numbers():
    xml = polygons("Wide", [[(0, 0), (SLIDE.cx, 0), (SLIDE.cx, SLIDE.cy)]])
    assert boxes(xml) == [SLIDE]
    assert max(int(n) for n in re.findall(r'<a:pt x="(\d+)"', xml)) < 2**31


@pytest.mark.parametrize(
    ("spec", "message"),
    [
        (listed("path", item("A")), "2 to 6 steps"),
        (listed("path", item("A", "", "key"), item("B", "", "key")), "one step in gold"),
        (listed("path", item("A", "", "open"), item("B")), "'B' follows 'A', which is still .open"),
        (listed("path", item("A", "", split="1"), item("B")), "2 to 4 branches, not 1"),
        (listed("path", item("A", "", split="a,b,c,d,e"), item("B")), "2 to 4 branches, not 5"),
        (listed("path", item("A", "", split="2"), item("B", "", split="2")), "splits once"),
        (listed("path", item("A", "word " * 500), item("B")), "the text of 'A' does not fit at 14"),
        (listed("chip", item("8 × X100")), "two kinds of cores and up to 4 units"),
        (listed("chip", *(item("8 × X") for _ in range(7))), "two kinds of cores"),
        (listed("chip", item("X100"), item("8 × A100")), "'X100' must start with its number"),
        (listed("chip", item("3 × X100"), item("8 × A100")), "2, 4, 6 or 8 cores of a kind, not 3"),
        (listed("chip", item("10 × X100"), item("8 × A100")), "of a kind, not 10"),
        (listed("chip", item("0 × X100"), item("8 × A100")), "of a kind, not 0"),
        (listed("chip", item("8 × X"), item("8 × A"), waiting="gpu"), "waiting=gpu names none"),
        (listed("chip", item("8 × X", "word " * 900), item("8 × A")), "no room for the chip"),
        (table("spec", ["A"], ["8 × X"], ["8 × A"]), "columns cores, length"),
        (table("spec", ["A", "B"], ["8 × X", "256"]), "compares 2 or 3 kinds of cores, not 1"),
        (table("spec", ["A", "B"], ["X", "256"], ["8 × A", "1"]), "'X' must start with its number"),
        (table("spec", ["A", "B"], ["8 × X", "long"], ["8 × A", "1"]), "length=long"),
        (table("spec", ["A", "B"], ["17 × X", "2"], ["8 × A", "1"]), "16 cores of a kind at most"),
        (
            table("spec", ["A", "B", "C"], ["8 × X", "2", "word " * 90], ["8 × A", "1", ""]),
            "no room for its rows",
        ),
        (listed("plugs", _card("A"), base="B"), "2 to 6 cards, not 1"),
        (listed("plugs", _card("A"), _card("B")), 'needs base="'),
        (
            listed("plugs", _card("A", cores="8"), _card("B", cores="8"), base="C"),
            "one card at most is .next",
        ),
        (listed("plugs", _card("A"), _card("B", cores="17"), base="C"), "cores=17 are too many"),
        (listed("plugs", item("A", "text"), _card("B"), base="C"), "is a name only"),
        (
            replace(SAMPLES["plugs"], blocks=(*SAMPLES["plugs"].blocks, SAMPLES["points"])),
            "one ::: points beside its list",
        ),
        (
            replace(SAMPLES["plugs"], blocks=(SAMPLES["plugs"].blocks[0], SAMPLES["stats"])),
            "one ::: points beside its list",
        ),
        (
            listed("plugs", _card("A"), _card("B"), base="C", label="word " * 60),
            "longer than the cards under it",
        ),
    ],
)
def test_what_would_look_broken_is_refused(spec: Spec, message: str, context: MakeContext):
    with pytest.raises(ComponentError, match=rf"^::: {spec.kind}: .*{re.escape(message)}"):
        draw(spec, BODY, context())


def test_lines_stay_open_and_faces_are_closed():
    corners = [[(0, 0), (9, 0), (9, 9)]] * 2
    assert "<a:close/>" not in polygons("Lines", corners, closed=False)
    assert polygons("Faces", corners).count("<a:close/>") == 2


def test_solids_are_drawn_from_the_back_and_stand_on_the_plane():
    view, colors = View(0, 0, 10000), Sides(ACCENT, STRONG, NIGHT)
    layers = [Block(0, 0, 1, 1)], [Block(1, 1, 1, 1)]
    shapes = solids("Cube", view, layers, 0, 1, colors)
    assert view.at(0, 0, 1) == (0, -10000)
    lefts = [boxes(shape)[0] for shape in shapes if 'name="Cube left"' in shape]
    assert [each.y for each in lefts] == sorted(each.y for each in lefts)
    assert 'name="Cube top"' in shapes[-1] and _figures(shapes[-1]) == 2


@pytest.mark.parametrize("kind", ["chip", "plugs", "spec"])
def test_a_box_without_room_says_what_to_change(kind: str, context: MakeContext):
    with pytest.raises(ComponentError, match="height="):
        draw(SAMPLES[kind], BODY._replace(cy=BODY.cy // 5), context())


# Columns


def test_columns_fill_the_width_and_give_long_texts_more_of_it():
    texts = [block(head, body, WHITE_TONE) for head, body in (("A", "short"), ("B", "word " * 30))]
    widths = text_columns(texts, 5000000)
    assert widths and widths[1] > 2 * widths[0]
    assert 5000000 - len(widths) < sum(widths) <= 5000000


def test_columns_keep_every_head_on_one_line_while_they_can():
    texts = [block(head, "word " * 20, WHITE_TONE) for head in ("A", "Language model", "B", "C")]
    widths = text_columns(texts, 6000000)
    assert widths
    lines = {text_height(text[:1], cx) for text, cx in zip(texts, widths, strict=True)}
    assert lines == {text_height(texts[0][:1], widths[0])}


def test_a_single_text_gets_the_spare_width_that_saves_it_a_line():
    texts = [block("A", "word " * count, WHITE_TONE) for count in (24, 8, 24)]
    widths = text_columns(texts, 7100000)
    assert widths
    lines = [
        len(wrap(t[1].runs, t[1].style, cx) or ()) for t, cx in zip(texts, widths, strict=True)
    ]
    assert lines == [4, 2, 4]


def test_columns_too_narrow_for_a_word_are_none():
    assert text_columns([block("Incomprehensibilities", "", WHITE_TONE)] * 3, 900000) is None


# The path


@pytest.mark.parametrize(("kind", "mark"), [("flow", "accent"), ("path", "key")])
def test_every_step_has_a_station_on_the_line_and_the_one_that_matters_is_gold(
    kind: str, mark: str, context: MakeContext
):
    spec = listed(kind, item("A"), item("B", "", mark), item("C"))
    xml = _all(draw(spec, BODY, context()))
    line, stations = _box(xml, "Line"), _shapes(xml, "Station")
    places = [boxes(shape)[0] for shape in stations]
    assert all(abs(each.y + each.cy // 2 - line.y) <= 1 for each in places)
    assert places[1].cx > places[0].cx == places[2].cx
    assert [fill(WHITE_TONE.key) in shape for shape in stations] == [False, True, False]


def test_a_path_is_solid_up_to_now_and_dotted_behind_it(context: MakeContext):
    steps = item("A"), item("B", "", "key"), item("C", "", "open"), item("D", "", "open")
    xml = _all(draw(listed("path", *steps), BODY, context()))
    now, later = _box(xml, "Station B"), _box(xml, "Station C")
    done = named(xml, "Line")
    assert "prstDash" not in done and boxes(done)[0].right == now.x
    ahead = _shapes(xml, "Line to come")
    assert len(ahead) == 3 and all('prstDash val="dot"' in shape for shape in ahead)
    first = boxes(ahead[0])[0]
    assert now.right <= first.x and first.right <= later.x, "dots under a station look like dirt"
    assert fill(WHITE) in named(xml, "Station C") and fill(WHITE) not in named(xml, "Station A")


def test_a_path_that_is_done_has_no_dots(context: MakeContext):
    xml = _all(draw(listed("path", item("A"), item("B")), BODY, context()))
    assert "prstDash" not in xml


def test_a_split_goes_on_along_its_lowest_branch(context: MakeContext):
    steps = item("A", "", split="amd64,arm64,riscv64"), item("B", "", "key"), item("C")
    xml = _all(draw(listed("path", *steps), BODY, context()))
    lines = [boxes(shape)[0] for shape in _shapes(xml, "Branch")]
    assert [name in xml for name in ("amd64", "arm64", "riscv64")] == [True] * 3
    assert len({each.y for each in lines}) == 3
    middle = _box(xml, "Station B")
    assert abs(middle.y + middle.cy // 2 - max(each.y for each in lines)) <= 1
    arrows = [boxes(shape)[0].right for shape in _shapes(xml, "Arrow")]
    assert arrows == [BODY.right] * 3
    assert _box(xml, "B").y > max(each.y for each in lines)


def test_a_split_by_number_has_no_names(context: MakeContext):
    xml = _all(draw(listed("path", item("A", "", split="3"), item("B")), BODY, context()))
    assert len(_shapes(xml, "Curve")) == 3 and not _shapes(xml, "Name")


def test_a_path_grows_with_the_room_and_only_a_flow_shrinks(context: MakeContext):
    def size(spec: Spec, box: Box) -> int:
        text = named(_all(draw(spec, box, context())), "A").split("</a:r>")[1]
        return int(re.findall(r'sz="(\d+)"', text)[0])

    path = listed("path", item("A", "word " * 24), item("B", "word " * 24))
    assert size(path, BODY) == SIZE_LARGE
    low = BODY._replace(cy=round(BODY.cy * 0.38))
    assert size(path, low) == SIZE
    lower = BODY._replace(cy=round(BODY.cy * 0.31))
    with pytest.raises(ComponentError, match="does not fit at 14 pt"):
        draw(path, lower, context())
    drawn = draw(replace(path, kind="flow"), lower, context())
    assert drawn.notes and "hard to read" in drawn.notes[0]


def test_a_quiet_step_is_grey_and_the_one_that_matters_dark(context: MakeContext):
    steps = item("A", "text", "muted"), item("B", "text", "key"), item("C", "text")
    xml = _all(draw(listed("path", *steps), BODY, context()))
    texts = [named(xml, name) for name in "ABC"]
    assert [fill(WHITE_TONE.strong) in text for text in texts] == [False, True, True]
    assert [fill(WHITE_TONE.body) in text for text in texts] == [True, False, True]


# The chip

CORES = Bullets((item("8 × X100", "Runs everything"), item("8 × A100", "Measured, not used yet")))


def _chip(first: str = "8 × X100", second: str = "8 × A100", *units: Item, **attrs: str) -> Spec:
    return listed("chip", item(first, "text"), item(second, "text"), *units, **attrs)


def test_a_chip_has_as_many_cores_as_its_heads_say(context: MakeContext):
    xml = _all(draw(_chip("4 × X100", "6 × A100"), BODY, context()))
    assert _figures(named(xml, "4 × X100 top")) == 4 and _figures(named(xml, "6 × A100 top")) == 6
    assert fill(WHITE) in named(xml, "4 × X100 top") and fill(ACCENT) in named(xml, "6 × A100 top")


def test_cores_that_wait_are_dashed_outlines(context: MakeContext):
    xml = _all(draw(_chip(waiting="a100"), BODY, context()))
    waiting = named(xml, "8 × A100 waiting")
    assert _figures(waiting) == 8 and "sysDash" in waiting and "<a:noFill/>" in waiting
    assert not _shapes(xml, "8 × A100 top") and _shapes(xml, "8 × X100 top")
    assert "8 × A100 (waiting)" in xml


def _edge(xml: str, x: int) -> float:
    """The y where the board starts at *x*, on the side where *x* lies."""
    board = _box(xml, "Board top")
    corner, inside = board.y + board.cy / 2, min(x - board.x, board.right - x)
    return corner - max(inside, 0) / 2


@pytest.mark.parametrize("share", [1, 0.3])
def test_the_texts_of_the_cores_stay_off_the_chip(share: float, context: MakeContext):
    box = BODY._replace(cx=round(share * BODY.cx))
    xml = _all(draw(replace(SAMPLES["chip"], blocks=(CORES,)), box, context()))
    left, right = _box(xml, "8 × X100"), _box(xml, "8 × A100")
    assert left.x == box.x and abs(right.right - box.right) < points(2)
    assert left.right < right.x
    assert left.bottom < _edge(xml, left.right) and right.bottom < _edge(xml, right.x)


@pytest.mark.parametrize(("head", "share"), [("8 × X100", 0.3), ("8 × X100 cores", 0.6)])
def test_the_head_over_the_cores_never_breaks(head: str, share: float, context: MakeContext):
    spec = listed("chip", item(head, "Runs all"), item("8 × A100", "Measured"))
    xml = _all(draw(spec, BODY._replace(cx=round(share * BODY.cx)), context()))
    text = named(xml, head)
    size = int(re.findall(r'sz="(\d+)"', text)[0])
    assert boxes(text)[0].cx >= measure(head, Style(size, "", bold=True))


def test_every_text_of_a_chip_has_a_line_to_its_part(context: MakeContext):
    units = [item(name, "text") for name in ("Memory", "Graphics", "Video", "Links")]
    xml = _all(draw(_chip("8 × X100", "8 × A100", *units), BODY, context()))
    cores, end = _box(xml, "8 × X100 top"), _box(xml, "End 8 × X100")
    assert end.right < cores.x + cores.cx // 4, "the line would cross the other cores"
    assert len(_shapes(xml, "Leader")) == 6 and _figures(named(xml, "Units top")) == 4
    plates, texts = _box(xml, "Units top"), [_box(xml, unit.text.split()[0]) for unit in units]
    ends = [_box(xml, f"End {unit.text.split()[0]}") for unit in units]
    assert all(plates.x < end.x and end.right < plates.right for end in ends)
    assert [end.x for end in ends] == sorted(end.x for end in ends), "crossed lines"
    assert all(text.y > plates.bottom for text in texts)
    assert len({text.y for text in texts}) == 1
    assert _figures(named(_all(draw(SAMPLES["chip"], BODY, context())), "Units top")) == 1


def test_a_long_text_stays_off_the_line_to_the_first_unit(context: MakeContext):
    first = item("8 × X100", "word " * 40)
    spec = listed("chip", first, item("8 × A100"), item("Memory", "text"))
    xml = _all(draw(spec, BODY, context()))
    text, leader = _box(xml, "8 × X100"), _box(xml, "Leader Memory")
    assert text.bottom + text.cx / 2 < leader.bottom + points(20)


def test_a_narrow_chip_pulls_its_layers_apart_to_fill_the_height(context: MakeContext):
    box = BODY._replace(cx=round(0.3 * BODY.cx))
    narrow, wide = (draw(_chip(), each, context()) for each in (box, BODY))
    assert len(_shapes(_all(narrow), "Posts")) == 3 and not _shapes(_all(wide), "Posts")
    assert narrow.cy > 0.8 * box.cy
    with_unit = draw(_chip("8 × X100", "8 × A100", item("Memory")), box, context())
    assert not _shapes(_all(with_unit), "Posts"), "a unit's line would end beside its plate"


# The vectors


def test_vectors_are_true_to_scale_with_one_bar_for_each_core(context: MakeContext):
    rows = ["8 × X100", "256"], ["4 × A100", "1,024"]
    xml = _all(draw(table("spec", ["Cores", "Length"], *rows, unit="bit"), BODY, context()))
    short, long = named(xml, "Bars 8 × X100"), named(xml, "Bars 4 × A100")
    assert (_figures(short), _figures(long)) == (8, 4)
    assert boxes(long)[0].cx == pytest.approx(4 * boxes(short)[0].cx, rel=0.001)
    assert boxes(long)[0].x == boxes(short)[0].x
    assert "1,024 bit" in named(xml, "Length 4 × A100")
    assert _box(xml, "Length 4 × A100").right <= BODY.right + 1000


def test_vectors_have_a_title_and_bars_that_can_be_counted(context: MakeContext):
    xml = _all(draw(SAMPLES["spec"], BODY, context()))
    assert _box(xml, "Heading").bottom < _box(xml, "8 × X100").y
    many = table("spec", ["Cores", "Length"], ["16 × X100", "256"], ["8 × A100", "1024"])
    with pytest.raises(ComponentError, match="no room for its rows"):
        draw(many, BODY._replace(cy=points(130)), context())


@pytest.mark.parametrize("tone", TONES)
def test_the_longest_vectors_are_green_on_the_dark(tone: str, context: MakeContext):
    drawn = draw(SAMPLES["spec"], BODY, context(tone))
    dark = TONES[tone].dark
    band = "".join(drawn.behind)
    assert bool(band) is not dark
    if band:
        assert (boxes(band)[0].x, boxes(band)[0].cx) == (0, SLIDE.cx) and fill(NIGHT) in band
    assert fill(ACCENT) in named(_all(drawn), "Bars 8 × A100")
    grounds = {"X100": TONES[tone].background, "A100": TONES[tone].background if dark else NIGHT}
    for kind, ground in grounds.items():
        for name in (f"8 × {kind}", f"Length 8 × {kind}"):
            for color in _colors(named(_all(drawn), name)):
                assert contrast(color, ground) >= 4.5


def _colors(shape: str) -> list[str]:
    found = re.findall(r"<a:rPr[^>]*><a:solidFill>(.*?)</a:solidFill>", shape)
    assert found
    return found


# The plugs


def test_only_the_next_card_is_above_its_slot(context: MakeContext):
    xml = _all(draw(SAMPLES["plugs"], BODY, context()))
    floor = _box(xml, "Base plate").y
    seated, coming = _box(xml, "Card Nvidia"), _box(xml, "Card SpacemiT K3")
    assert seated.bottom == floor and coming.bottom < _box(xml, "Slot SpacemiT K3").y
    assert coming.cx > seated.cx and coming.cy > seated.cy
    assert len(_shapes(xml, "Arrow into the slot")) == 1 and len(_shapes(xml, "Slot")) == 3
    assert _figures(named(xml, "Cores")) == 8
    assert _box(xml, "Label").y < seated.y


def test_high_cards_have_large_names_and_the_plugs_are_told_in_words(context: MakeContext):
    alone = replace(SAMPLES["plugs"], blocks=SAMPLES["plugs"].blocks[:1])
    sizes = []
    for cy in (BODY.cy, BODY.cy // 2):
        xml = _all(draw(alone, BODY._replace(cy=cy), context()))
        sizes += [int(s) for s in re.findall(r'sz="(\d+)"', named(xml, "Name Nvidia"))]
    assert sizes[0] > 1.2 * sizes[1]
    assert "with the plugins Nvidia, AMD; SpacemiT K3 is about to be plugged in" in xml


def test_the_base_reaches_the_slides_foot_and_colours_what_stands_there(context: MakeContext):
    drawn = draw(SAMPLES["plugs"], BODY, context())
    floor = _box(_all(drawn), "Base plate")
    assert (floor.x, floor.right, floor.bottom) == (0, SLIDE.right, SLIDE.bottom)
    assert drawn.foot == drawn.page == GROUND


def test_the_base_keeps_to_its_column_beside_a_neighbour(context: MakeContext):
    beside = context().within(SLIDE._replace(cx=SLIDE.cx // 2))
    box = BODY._replace(cx=SLIDE.cx // 2 - BODY.x)
    drawn = draw(SAMPLES["plugs"], box, beside)
    floor, base = _box(_all(drawn), "Base plate"), _box(_all(drawn), "Base")
    assert (floor.x, floor.right, floor.bottom) == (box.x, box.right, box.bottom)
    assert base.x > floor.x and drawn.foot is None and drawn.page is None


@pytest.mark.parametrize("tone", TONES)
def test_every_text_of_the_plugs_is_readable(tone: str, context: MakeContext):
    xml = _all(draw(SAMPLES["plugs"], BODY, context(tone)))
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
        assert all(contrast(color, ground) >= 4.5 for color in _colors(named(xml, name))), name


# On a section slide


@pytest.mark.parametrize("tone", ["deep", "night"])
@pytest.mark.parametrize(("figure", "part"), [("chip", "Posts Cores"), ("plugs", "Way into")])
def test_a_section_figure_stays_in_its_half(figure: str, part: str, tone: str, tmp_path: Path):
    xml = slide_xml(draw_deck(tmp_path, section("Chapter", figure=figure, tone=tone)))
    assert _shapes(xml, part)
    group = re.search(r"<p:grpSp>.*</p:grpSp>", xml, re.S)
    assert group
    if figure == "chip":
        room = HALF.share(0.06, 0.08, 0.86, 0.84)
        assert all(room.x <= b.x + 1 and b.right <= room.right + 1 for b in boxes(group[0]))
    for box in boxes(group[0]):
        assert box.x >= HALF.x and box.right <= SLIDE.right and box.bottom <= SLIDE.bottom
