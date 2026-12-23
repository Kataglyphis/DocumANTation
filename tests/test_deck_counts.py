"""``::: dots`` and ``::: lanes``: what is counted on a slide can be counted, and is to scale."""

from __future__ import annotations

import re

import pytest
from deck_samples import SAMPLES
from pptx_deck import BODY, MakeContext, boxes, contrast, item, jpeg, listed, table

from md2pdfLib.presentation.pptx.components import draw
from md2pdfLib.presentation.pptx.content import Spec
from md2pdfLib.presentation.pptx.dot_marks import dots
from md2pdfLib.presentation.pptx.drawing import ComponentError
from md2pdfLib.presentation.pptx.geometry import EMU_PER_INCH, Box, across, down, points
from md2pdfLib.presentation.pptx.tones import MIST, STRONG, TONES, fill

LANES = SAMPLES["lanes"]
WRONG = [("7", "none found", "key"), ("18", "wrong", "key-open"), ("53", "right", "idle")]
LINE = listed("dots", *(item(*each) for each in WRONG), style="line", all="78")
SHARES = table(
    "dots", ["", "One", "Two"], ["Idle", "1 %", "3 to 4.5 %"], ["Busy", "49 %", "18 to 19 %"]
)
SQUARE = Spec("dots", attrs={"style": "square"}, blocks=SHARES.blocks)
FIELD = listed("dots", item("4", "a cycle"), item("12", "stages"), style="field")


def _drawn(spec: Spec, context: MakeContext, box: Box = BODY, tone: str = "white") -> str:
    return draw(spec, box, context(tone)).shapes[-1]


def _shapes(xml: str) -> dict[str, str]:
    """Every shape by its name."""
    found = re.findall(r"<p:(?:sp|pic|cxnSp)>.*?</p:(?:sp|pic|cxnSp)>", xml, re.S)
    return {re.findall(r'name="([^"]*)"', shape)[0]: shape for shape in found}


def _count(shape: str) -> int:
    """How many dots or blocks one shape holds."""
    return shape.count("<a:moveTo>")


# Dots


def test_every_row_has_as_many_dots_as_it_counts(context: MakeContext):
    shapes = _shapes(_drawn(SAMPLES["dots"], context))
    counted = {name: _count(shape) for name, shape in shapes.items() if _count(shape)}
    assert counted == {"Large: 22": 22, "Large: rest": 4, "Small: 16": 16, "Small: rest": 10}
    assert boxes(shapes["Large: 22"])[0].right < boxes(shapes["Large: rest"])[0].x
    assert "of 26" in shapes["Large of 26"] and "85 %" in shapes["Large 85 %"]


def test_a_highlighted_row_is_stronger_than_the_others(context: MakeContext):
    shapes = _shapes(_drawn(SAMPLES["dots"], context))
    large, small = (shapes[name].partition("</p:spPr>")[0] for name in ("Large: 22", "Small: 16"))
    paint = re.compile(r"</a:custGeom>(<a:solidFill>.*?</a:solidFill>)")
    assert paint.findall(large) != paint.findall(small)


def test_a_wide_row_stands_on_one_line_and_a_narrow_one_under_its_name(context: MakeContext):
    wide = _shapes(_drawn(SAMPLES["dots"], context))
    narrow = _shapes(_drawn(SAMPLES["dots"], context, BODY._replace(cx=BODY.cx // 2)))
    for shapes, beside in ((wide, True), (narrow, False)):
        name, marks = boxes(shapes["Name Large"])[0], boxes(shapes["Large: 22"])[0]
        assert (marks.y < name.bottom) == beside


def test_neighbours_with_other_totals_keep_the_same_rows(context: MakeContext):
    """Two figures in a row have one box each, and their dots differ in size."""
    head, box = ["", "Right", "All"], BODY._replace(cx=BODY.cx // 2, cy=down(0.45))
    tops = [
        [
            boxes(shape)[0].y
            for name, shape in _shapes(
                _drawn(table("dots", head, ["a", "9", total], ["b", "8", total]), context, box)
            ).items()
            if name.startswith("Name")
        ]
        for total in ("26", "42")
    ]
    assert tops[0] == tops[1]


def test_a_line_has_one_shape_for_every_group(context: MakeContext):
    shapes = _shapes(_drawn(LINE, context))
    groups = [shape for name, shape in shapes.items() if name.startswith("Dots")]
    assert [_count(shape) for shape in groups] == [7, 18, 53]
    right = [boxes(shape)[0] for shape in groups]
    assert right[0].right < right[1].x and right[1].right < right[2].x
    assert "18" in shapes["Group 18 wrong"] and _count(shapes["Sample 18"]) == 1


def test_sixteen_cores_are_large_dots(context: MakeContext):
    cores = listed("dots", item("8", "on", "idle"), item("8", "off", "open"), style="line")
    marks = boxes(_shapes(_drawn(cores, context))["Dots 8 on"])[0]
    assert marks.cy > 0.3 * EMU_PER_INCH


def test_a_square_is_filled_from_its_lowest_line_up(context: MakeContext):
    shapes = _shapes(_drawn(SQUARE, context))
    names = [name for name in shapes if name.endswith((" on", " near"))]
    assert {name: _count(shapes[name]) for name in names} == {
        "One Idle on": 1,
        "One Busy on": 49,
        "Two Idle near": 2,
        "Two Idle on": 3,
        "Two Busy near": 1,
        "Two Busy on": 18,
    }
    busy, idle = boxes(shapes["One Busy on"])[0], boxes(shapes["One Idle on"])[0]
    assert busy.bottom == pytest.approx(idle.bottom, abs=2) and busy.y < idle.y


def test_only_a_range_has_a_part_that_varies(context: MakeContext):
    spec = table("dots", ["", "A"], ["x", "4.5 %"], ["y", "4 to 4.5 %"], style="square")
    shapes = _shapes(_drawn(spec, context))
    assert "A x near" not in shapes and "A y near" in shapes


def test_a_part_of_a_percent_is_a_part_of_a_dot():
    size = points(10)
    [half] = dots("Half", [(size, size)], size, "on", TONES["white"], 0.5)
    [whole] = dots("Whole", [(size, size)], size, "on", TONES["white"])
    xs = [int(x) for x in re.findall(r'<a:pt x="(\d+)"', half)]
    full = [int(x) for x in re.findall(r'<a:pt x="(\d+)"', whole)]
    assert max(xs) == pytest.approx(max(full) / 2, rel=0.01)


def test_two_counts_span_a_field(context: MakeContext):
    shapes = _shapes(_drawn(FIELD, context))
    field, side = boxes(shapes["Field"])[0], boxes(shapes["Span down"])[0]
    assert _count(shapes["Field"]) == 48
    assert field.cx > 2.5 * field.cy
    assert side.right <= field.x and side.cy == pytest.approx(field.cy, abs=2)


@pytest.mark.parametrize("tone", TONES)
@pytest.mark.parametrize("state", ["on", "near", "open", "idle", "key", "key-open"])
def test_every_dot_stands_out_from_its_slide(tone: str, state: str):
    [shape] = dots("Dot", [(0, 0)], points(10), state, TONES[tone])
    head = shape.partition("</p:spPr>")[0]
    edge = head.partition("<a:ln ")[2]
    assert contrast(edge or head, TONES[tone].background) >= 3


@pytest.mark.parametrize(
    ("spec", "message"),
    [
        (table("dots", ["", "n"], ["a", "1"]), "the columns name, count, all"),
        (table("dots", ["", "n", "all"], ["a", "1.5", "4"]), "whole number to count, not '1.5'"),
        (table("dots", ["", "n", "all"], ["a", "5", "4"]), "'a' has 5 of 4"),
        (table("dots", ["", "n", "all"], ["a", "5", "121"]), "at most 120 dots"),
        (table("dots", ["", "n", "all"], ["a", "1", "4"], highlight="b"), "names no row"),
        (table("dots", ["", "n", "all"], ["a", "1", "4"], style="pie"), "style=pie is unknown"),
        (table("dots", ["", "n", "all"], ["a", "1", "4"], all="4"), "does not know all"),
        (listed("dots", item("7", "a"), item("8", "b"), style="line", all="16"), "add up to 15"),
        (listed("dots", item("150", "a"), style="line"), "do not fit on one line"),
        (listed("dots", item("4", "a"), style="field"), "needs two items"),
        (listed("dots", item("12", "a"), item("4", "b"), style="field"), "12 down and 4 across"),
        (listed("dots", item("4", "a"), item("12", "b " * 90), style="field"), "above the dots"),
        (
            listed("dots", item("4", "a word " * 60), item("12", "b"), style="field"),
            "beside the dots",
        ),
        (table("dots", ["", "A"], ["x", "49"], style="square"), "'49' is no share"),
        (table("dots", ["", "A"], ["x", "49 to 4 %"], style="square"), "is no share"),
        (table("dots", ["", "A"], ["x", "120 %"], style="square"), "is no share"),
        (table("dots", ["", *"ABCDEFGHIJ"], ["x", *["1 %"] * 10], style="square"), "more width"),
    ],
)
def test_dots_refuse_what_could_not_be_counted(spec: Spec, message: str, context: MakeContext):
    with pytest.raises(ComponentError, match=message):
        draw(spec, BODY, context())


@pytest.mark.parametrize(
    ("spec", "message"),
    [
        (SAMPLES["dots"], "too small to count"),
        (SQUARE, "need more height"),
        (FIELD, "the field needs more room"),
    ],
)
def test_dots_need_room(spec: Spec, message: str, context: MakeContext):
    with pytest.raises(ComponentError, match=message):
        draw(spec, BODY._replace(cy=down(0.13)), context())


def test_a_name_that_meets_its_count_is_refused(context: MakeContext):
    spec = table("dots", ["", "n", "all"], ["A long name of a model", "1", "4"])
    with pytest.raises(ComponentError, match="need more width"):
        draw(spec, BODY._replace(cx=across(0.2)), context())


# Lanes


def test_every_lane_has_as_many_blocks_as_it_finishes(context: MakeContext):
    shapes = _shapes(_drawn(LANES, context))
    done = {
        name: _count(shape)
        for name, shape in shapes.items()
        if name.endswith(" done") and "not" not in name
    }
    assert done == {
        "Slow cores: 1 done": 1,
        "Fast cores: 2 done": 2,
        "With a plugin: 4 done": 4,
        "With fast memory: 5 done": 5,
    }
    assert sum("not done" in name for name in shapes) == 2, "4 x 59 is 236: nothing is left there"
    assert all("prstDash" in shape for name, shape in shapes.items() if "not done" in name)


def test_blocks_are_as_long_as_their_time(context: MakeContext):
    shapes, gap = _shapes(_drawn(LANES, context)), points(3)
    slow, quick = (boxes(shapes[name])[0] for name in ("Slow cores: 1 done", "Fast cores: 2 done"))
    assert (quick.cx + gap) / (slow.cx + gap) == pytest.approx(2 * 101 / 236, rel=1e-4)
    rest = boxes(shapes["Fast cores: not done"])[0]
    assert rest.right == pytest.approx(slow.right, abs=2), "all lanes stop at one time"


def test_a_film_starts_every_finished_block_with_the_same_picture(context: MakeContext):
    made = context()
    (made.folder / "cat.jpg").write_bytes(jpeg(1600, 900))
    attrs = {**LANES.attrs, "film": "cat.jpg", "focus": "0.5,0.2"}
    xml = draw(Spec("lanes", attrs=attrs, blocks=LANES.blocks), BODY, made).shapes[0]
    pictures = [boxes(shape)[0] for shape in re.findall(r"<p:pic>.*?</p:pic>", xml, re.S)]
    assert len(pictures) == 1 + 2 + 4 + 5
    assert len({(each.cx, each.cy) for each in pictures}) == 1
    values = [
        boxes(shape)[0].x for shape in re.findall(r"<p:sp>.*?</p:sp>", xml) if '"Value"' in shape
    ]
    assert min(values) > pictures[0].right, "the value stands beside the picture"


@pytest.mark.parametrize("tone", TONES)
def test_values_are_readable_on_their_blocks(tone: str, context: MakeContext):
    xml = _drawn(LANES, context, tone=tone)
    inks = re.findall(r'name="Value".*?<a:rPr[^>]*><a:solidFill>(.*?)</a:solidFill>', xml, re.S)
    blocks = MIST, STRONG, STRONG, TONES[tone].mark
    for color, block in zip(blocks, re.findall(r': \d done"/>.*?</p:sp>', xml, re.S), strict=True):
        assert f"</a:custGeom>{fill(color)}" in block
    for ink, block in zip(inks, blocks, strict=True):
        assert contrast(ink, block) >= 4.5
    names = re.findall(r'name="Name [^>]*>.*?<a:rPr[^>]*><a:solidFill>(.*?)</a:solidFill>', xml)
    assert len(names) == 4
    assert all(contrast(name, TONES[tone].background) >= 4.5 for name in names)


@pytest.mark.parametrize(
    ("spec", "box", "message"),
    [
        (table("lanes", ["", "a", "b"], ["x", "1", "2"]), BODY, "needs two columns"),
        (table("lanes", ["", "a"], ["x", "1"]), BODY, "draws 2 to 6 lanes, not 1"),
        (table("lanes", ["", "a"], ["x", "10"], ["y", "6"]), BODY, "use ::: chart"),
        (table("lanes", ["", "a"], ["x", "10"], ["y", "-"]), BODY, "'y' needs a number"),
        (table("lanes", ["", "a"], ["x", "9"], ["y", "1"], highlight="z"), BODY, "names no row"),
        (table("lanes", ["", "a"], ["x", "9"], ["y", "1"], focus="0,0"), BODY, "focus= needs film"),
        (table("lanes", ["", "a"], ["x", "99"], ["y", "1"], unit="ms"), BODY, "are too narrow"),
        (table("lanes", ["", "a"], ["long name " * 5, "9"], ["y", "1"]), BODY, "shorten them"),
        (LANES, BODY._replace(cy=down(0.2)), "need more height"),
    ],
)
def test_lanes_refuse_what_would_not_say_it(
    spec: Spec, box: Box, message: str, context: MakeContext
):
    with pytest.raises(ComponentError, match=message):
        draw(spec, box, context())
