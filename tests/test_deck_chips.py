"""The chip: what it shows, that its lines and texts stay apart, and what it refuses."""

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
from pptx_shapes import box_of, everything, figures, shapes, text_lines, touches, way

from md2pdfLib.presentation.pptx.components import draw
from md2pdfLib.presentation.pptx.content import Bullets, Item, Spec
from md2pdfLib.presentation.pptx.drawing import ComponentError
from md2pdfLib.presentation.pptx.geometry import SLIDE, Box, points
from md2pdfLib.presentation.pptx.isometric import Block, Sides, View, solids
from md2pdfLib.presentation.pptx.polygons import part_within, polygons
from md2pdfLib.presentation.pptx.section_slide import HALF
from md2pdfLib.presentation.pptx.tones import ACCENT, NIGHT, STRONG, TONES, WHITE, fill
from md2pdfLib.presentation.pptx.typeset import Style, measure

X100, A100 = "8 × X100", "8 × A100"
CORES = Bullets((item(X100, "Runs everything"), item(A100, "Measured, not used yet")))
NARROW = BODY._replace(cx=round(0.3 * BODY.cx))
TEXT = (
    "General-purpose cores: RVA23, four instructions per cycle, out of order. Two clusters with "
    "8 MB of L2 cache in total. And some more words that make the text so long that it needs a "
    "column of its own beside the chip, which has to give way to it."
)
WORDS = TEXT.split()


def _chip(first: str = X100, second: str = A100, *units: Item, **attrs: str) -> Spec:
    return listed("chip", item(first, "text"), item(second, "text"), *units, **attrs)


def _drawn(spec: Spec, context: MakeContext, box: Box = BODY, tone: str = "white") -> str:
    return everything(draw(spec, box, context(tone)))


# What it refuses


@pytest.mark.parametrize(
    ("spec", "message"),
    [
        (listed("chip", item(X100)), "two kinds of cores and up to 4 units"),
        (listed("chip", *(item("8 × X") for _ in range(7))), "two kinds of cores"),
        (listed("chip", item("X100"), item(A100)), "'X100' must start with its number"),
        (listed("chip", item("3 × X100"), item(A100)), "2, 4, 6 or 8 cores of a kind, not 3"),
        (listed("chip", item("10 × X100"), item(A100)), "of a kind, not 10"),
        (listed("chip", item("0 × X100"), item(A100)), "of a kind, not 0"),
        (listed("chip", item("8 × X"), item("8 × A"), waiting="gpu"), "waiting=gpu names none"),
        (listed("chip", item("8 × X", "word " * 900), item("8 × A")), "no room for the chip"),
        (
            listed("chip", item(X100), item("8 × " + "wide " * 9)),
            "is too long a head: it may take 46%",
        ),
        (listed("chip", item(X100), item(A100), item("Unit", "w" * 200)), "units do not fit"),
    ],
)
def test_a_chip_that_would_look_broken_is_refused(spec: Spec, message: str, context: MakeContext):
    with pytest.raises(ComponentError, match=rf"^::: chip: .*{re.escape(message)}"):
        draw(spec, BODY, context())


# Solids and lines


def test_lines_stay_open_and_faces_are_closed():
    corners = [[(0, 0), (9, 0), (9, 9)]] * 2
    assert "<a:close/>" not in polygons("Lines", corners, closed=False)
    assert polygons("Faces", corners).count("<a:close/>") == 2


def test_a_wide_freeform_stays_in_the_range_of_a_paths_numbers():
    xml = polygons("Wide", [[(0, 0), (SLIDE.cx, 0), (SLIDE.cx, SLIDE.cy)]])
    assert boxes(xml) == [SLIDE]
    assert max(int(n) for n in re.findall(r'<a:pt x="(\d+)"', xml)) < 2**31


def test_solids_are_drawn_from_the_back_and_stand_on_the_plane():
    view, colors = View(0, 0, 10000), Sides(ACCENT, STRONG, NIGHT)
    layers = [Block(0, 0, 1, 1)], [Block(1, 1, 1, 1)]
    drawn = solids("Cube", view, layers, 0, 1, colors)
    assert view.at(0, 0, 1) == (0, -10000)
    lefts = [boxes(shape)[0] for shape in drawn if 'name="Cube left"' in shape]
    assert [each.y for each in lefts] == sorted(each.y for each in lefts)
    assert 'name="Cube top"' in drawn[-1] and figures(drawn[-1]) == 2


def test_a_silhouette_holds_the_solid_and_nothing_else():
    block, view = Block(0, 0, 2, 2), View(0, 0, 100)
    corners = block.silhouette(view, -1, 0)
    assert corners == [(0, 0), (200, 100), (200, 200), (0, 300), (-200, 200), (-200, 100)]


@pytest.mark.parametrize(
    ("way", "part"),
    [
        ([(5, 5), (5, 25)], [(5, 5), (5, 10)]),
        ([(5, 5), (5, 8), (5, 9)], [(5, 5), (5, 8), (5, 9)]),
        ([(5, 5), (25, 25)], [(5, 5), (10, 10)]),
        ([(5, 10), (5, 25), (9, 9)], [(5, 10), (5, 10)]),
    ],
)
def test_a_line_ends_where_it_leaves_a_polygon(way: list, part: list):
    assert part_within(way, [(0, 0), (10, 0), (10, 10), (0, 10)]) == part


# Its cores


def test_a_chip_has_as_many_cores_as_its_heads_say(context: MakeContext):
    xml = _drawn(_chip("4 × X100", "6 × A100"), context)
    assert figures(named(xml, "4 × X100 top")) == 4 and figures(named(xml, "6 × A100 top")) == 6
    assert fill(WHITE) in named(xml, "4 × X100 top") and fill(ACCENT) in named(xml, "6 × A100 top")


def test_the_second_kind_stands_behind_the_first(context: MakeContext):
    for box in (BODY, NARROW):
        xml = _drawn(_chip(), context, box)
        assert xml.index(f'name="{A100} top"') < xml.index(f'name="{X100} left"')


def test_cores_that_wait_are_dashed_outlines(context: MakeContext):
    xml = _drawn(_chip(waiting="a100"), context)
    waiting = named(xml, f"{A100} waiting")
    assert figures(waiting) == 8 and "sysDash" in waiting and "<a:noFill/>" in waiting
    assert not shapes(xml, f"{A100} top") and shapes(xml, f"{X100} top")
    assert f"{A100} (waiting)" in xml


def test_a_narrow_column_shows_the_cores_and_not_the_chip_around_them(context: MakeContext):
    drawn = draw(_chip(waiting="a100"), NARROW, context())
    narrow, wide = everything(drawn), _drawn(_chip(waiting="a100"), context)
    parts = "Board", "Pads", "Package", "Posts"
    assert not any(shapes(narrow, part) for part in parts)
    assert all(shapes(wide, part) for part in parts[:3]) and not shapes(wide, "Posts")
    die, x100, a100 = (
        box_of(narrow, name) for name in ("Die top", f"{X100} top", f"{A100} waiting")
    )
    assert die.cx == pytest.approx(NARROW.cx, rel=0.001)
    assert a100.right - x100.x > 0.85 * NARROW.cx, "the cores are the point"
    assert die.y < a100.y and a100.right < die.right and a100.bottom < die.bottom
    texts = max(box_of(narrow, name).bottom for name in (X100, A100))
    lower = box_of(narrow, "Die left").bottom
    assert abs((die.y - texts) - (NARROW.bottom - lower)) < points(20), "it stands in the middle"
    assert drawn.cy == NARROW.cy
    with_unit = _drawn(_chip(X100, A100, item("Memory")), context, NARROW)
    assert shapes(with_unit, "Board"), "a unit has no plate on a close-up"


def _layers(xml: str) -> list[str]:
    return [named(xml, f"{name} top") for name in ("Die", "Package")]


@pytest.mark.parametrize("tone", TONES)
def test_every_layer_can_be_told_from_the_slide(tone: str, context: MakeContext):
    xml = _drawn(_chip(), context, tone=tone)
    ground = TONES[tone].background
    for layer in _layers(xml):
        paint, *edge = re.findall(r"<a:solidFill>.*?</a:solidFill>", layer)
        assert bool(edge) is TONES[tone].dark
        assert contrast((edge or [paint])[0], ground) >= 3
    ink = re.search(r"<a:ln .*?</a:ln>", named(xml, f"{A100} top"))
    assert bool(ink) is (ground == ACCENT), "the green cores would be holes in a green slide"


# Its texts and lines


def _edge(xml: str, x: int) -> float:
    """The y where the chip starts at *x*, on the side where *x* lies."""
    top = box_of(xml, "Board top" if shapes(xml, "Board top") else "Die top")
    corner, inside = top.y + top.cy / 2, min(x - top.x, top.right - x)
    return corner - max(inside, 0) / 2


@pytest.mark.parametrize("share", [1, 0.3])
def test_the_texts_of_the_cores_stay_off_the_chip(share: float, context: MakeContext):
    box = BODY._replace(cx=round(share * BODY.cx))
    xml = _drawn(replace(SAMPLES["chip"], blocks=(CORES,)), context, box)
    left, right = box_of(xml, X100), box_of(xml, A100)
    assert left.x == box.x and abs(right.right - box.right) < points(2)
    assert left.right < right.x
    assert left.bottom < _edge(xml, left.right) and right.bottom < _edge(xml, right.x)


@pytest.mark.parametrize("units", [0, 1, 4])
@pytest.mark.parametrize("count", [1, 3, 5, 6, 9, 14, 20, 30, 40])
@pytest.mark.parametrize("cores", ["8", "2"])
def test_no_line_runs_through_a_text(count: int, units: int, cores: str, context: MakeContext):
    text = " ".join(WORDS[:count])
    names = f"{cores} × X100", f"{cores} × A100"
    kinds = item(names[0], text), item(names[1], " ".join(WORDS[: count // 2]))
    others = [item(f"Unit {n}", "64-bit") for n in range(units)]
    for spec in (listed("chip", *kinds, *others), listed("chip", *kinds, *others, waiting="a100")):
        xml = _drawn(spec, context)
        texts = [*names, *(f"Unit {n}" for n in range(units))]
        lines = {name: text_lines(xml, name) for name in texts}
        for name in texts:
            leader = way(xml, f"Leader {name}")
            for text_name, rows in lines.items():
                assert not any(touches(leader, row) for row in rows), f"{name} over {text_name}"


def test_a_line_goes_down_at_45_degrees_or_straight_past_a_wide_text(context: MakeContext):
    def bend(words: int) -> float:
        spec = listed("chip", item(X100, " ".join(WORDS[:words])), item(A100, "AI"))
        start, middle, end = way(_drawn(spec, context), f"Leader {X100}")
        assert start[1] == pytest.approx(middle[1], abs=2)
        assert end[1] > middle[1]
        return (end[0] - middle[0]) / (end[1] - middle[1])

    assert bend(2) == pytest.approx(1, rel=0.01)
    assert bend(6) == pytest.approx(0, abs=0.01)


def test_a_line_without_room_beside_its_head_starts_under_the_text(context: MakeContext):
    xml = _drawn(replace(SAMPLES["chip"], blocks=(CORES,)), context, NARROW)
    for name in (X100, A100):
        start, end = way(xml, f"Leader {name}")
        assert start[1] > box_of(xml, name).bottom and end[1] > start[1]
        assert start[0] == pytest.approx(end[0], abs=2)


def test_the_line_to_a_long_core_ends_at_its_outer_end(context: MakeContext):
    xml = _drawn(_chip("2 × X100", "2 × A100"), context)
    left, right = box_of(xml, "2 × X100 top"), box_of(xml, "2 × A100 top")
    ends = [box_of(xml, f"End {name}") for name in ("2 × X100", "2 × A100")]
    assert ends[0].right < left.x + left.cx // 4
    assert ends[1].x > right.right - right.cx // 4


@pytest.mark.parametrize(("head", "share"), [(X100, 0.3), ("8 × X100 cores", 0.6)])
def test_the_head_over_the_cores_never_breaks(head: str, share: float, context: MakeContext):
    spec = listed("chip", item(head, "Runs all"), item(A100, "Measured"))
    xml = _drawn(spec, context, BODY._replace(cx=round(share * BODY.cx)))
    text = named(xml, head)
    size = int(re.findall(r'sz="(\d+)"', text)[0])
    assert boxes(text)[0].cx >= measure(head, Style(size, "", bold=True))


def test_every_text_of_a_chip_has_a_line_to_its_part(context: MakeContext):
    units = [item(name, "text") for name in ("Memory", "Graphics", "Video", "Links")]
    xml = _drawn(_chip(X100, A100, *units), context)
    cores, end = box_of(xml, f"{X100} top"), box_of(xml, f"End {X100}")
    assert end.right < cores.x + cores.cx // 4, "the line would cross the other cores"
    assert len(shapes(xml, "Leader")) == 6 and figures(named(xml, "Units top")) == 4
    plates, texts = (
        box_of(xml, "Units top"),
        [box_of(xml, unit.text.split()[0]) for unit in units],
    )
    ends = [box_of(xml, f"End {unit.text.split()[0]}") for unit in units]
    assert all(plates.x < end.x and end.right < plates.right for end in ends)
    assert [end.x for end in ends] == sorted(end.x for end in ends), "crossed lines"
    assert all(text.y > plates.bottom for text in texts)
    assert len({text.y for text in texts}) == 1
    assert figures(named(_drawn(SAMPLES["chip"], context), "Units top")) == 1


def test_only_the_lines_over_a_ground_of_their_own_colour_have_a_halo(context: MakeContext):
    spec = _chip(X100, A100, item("Memory", "text"))
    light, dark = (_drawn(spec, context, tone=tone) for tone in ("white", "night"))
    assert [len(shapes(xml, "Halo")) for xml in (light, dark)] == [1, 1]
    foot = box_of(light, "Package left").bottom
    assert box_of(light, "Halo Memory").bottom < foot < box_of(light, "Board left").bottom
    assert box_of(dark, "Halo Memory").bottom > box_of(light, "Halo Memory").bottom + points(5)
    assert box_of(light, "Halo Memory").bottom < box_of(light, "Leader Memory").bottom
    for tone, count in (("white", 1), ("night", 0)):
        for box in (BODY, NARROW):
            xml = _drawn(_chip(waiting="a100"), context, box, tone)
            assert len(shapes(xml, "Halo")) == count, "a dark line is lost on the dark die"
    close = _drawn(_chip(waiting="a100"), context, NARROW)
    halo, die = box_of(close, f"Halo {A100}"), box_of(close, "Die top")
    edge = die.y + abs(halo.x - die.x - die.cx / 2) / 2
    assert halo.y == pytest.approx(edge, abs=points(0.5)), "it ends with the die"


@pytest.mark.parametrize("share", [1, 0.8, 0.6])
@pytest.mark.parametrize("units", [1, 4])
def test_the_line_of_a_unit_only_goes_up(share: float, units: int, context: MakeContext):
    spec = _chip(X100, A100, *(item(f"Unit {n}", "text") for n in range(units)))
    xml = _drawn(spec, context, BODY._replace(cy=round(share * BODY.cy)))
    for n in range(units):
        heights = [y for _, y in way(xml, f"Leader Unit {n}")]
        assert heights == sorted(heights, reverse=True)


# On a section slide


@pytest.mark.parametrize("tone", ["deep", "night"])
@pytest.mark.parametrize(("figure", "part"), [("chip", "Posts Cores"), ("plugs", "Way into")])
def test_a_section_figure_stays_in_its_half(figure: str, part: str, tone: str, tmp_path: Path):
    xml = slide_xml(draw_deck(tmp_path, section("Chapter", figure=figure, tone=tone)))
    assert shapes(xml, part)
    group = re.search(r"<p:grpSp>.*</p:grpSp>", xml, re.S)
    assert group
    if figure == "chip":
        room = HALF.share(0.06, 0.08, 0.86, 0.84)
        assert all(room.x <= b.x + 1 and b.right <= room.right + 1 for b in boxes(group[0]))
    for box in boxes(group[0]):
        assert box.x >= HALF.x and box.right <= SLIDE.right and box.bottom <= SLIDE.bottom


# All four figures


@pytest.mark.parametrize("kind", ["path", "chip", "plugs", "spec"])
@pytest.mark.parametrize("box", [BODY, BODY._replace(cx=round(0.62 * BODY.cx))])
def test_a_second_drawing_in_the_height_it_took_is_the_same(
    kind: str, box: Box, context: MakeContext
):
    first = draw(SAMPLES[kind], box, context())
    again = draw(SAMPLES[kind], box._replace(cy=first.cy), context())
    assert first.cy <= box.cy
    assert again == first


@pytest.mark.parametrize("kind", ["path", "chip", "plugs", "spec"])
def test_a_figure_is_one_group_with_a_description_and_few_objects(kind: str, context: MakeContext):
    xml = _drawn(SAMPLES[kind], context)
    assert re.search(r'<p:grpSp>.*?<p:cNvPr id="\d+" name="[^"]+" descr="[^"]{10,}', xml, re.S)
    assert len(re.findall(r"<p:(?:sp|cxnSp)>", xml)) < 80


@pytest.mark.parametrize("kind", ["chip", "plugs", "spec"])
def test_a_box_without_room_says_what_to_change(kind: str, context: MakeContext):
    with pytest.raises(ComponentError, match="height="):
        draw(SAMPLES[kind], BODY._replace(cy=BODY.cy // 5), context())


def test_an_unknown_attribute_is_refused(context: MakeContext):
    for spec in (_chip(lift="3"), table("spec", ["A", "B"], ["8 × X", "1"], title="T")):
        with pytest.raises(ComponentError, match="does not know"):
            draw(spec, BODY, context())
