"""``::: dots`` and ``::: lanes``: what is counted on a slide can be counted, and is to scale."""

from __future__ import annotations

import itertools
import re
from dataclasses import replace

import pytest
from deck_samples import SAMPLES
from pptx_deck import BODY, MakeContext, boxes, contrast, item, jpeg, listed, table

from md2pdfLib.presentation.pptx.components import draw
from md2pdfLib.presentation.pptx.content import Run, Spec
from md2pdfLib.presentation.pptx.dot_marks import dots
from md2pdfLib.presentation.pptx.dots import TEXT
from md2pdfLib.presentation.pptx.drawing import ComponentError
from md2pdfLib.presentation.pptx.geometry import EMU_PER_INCH, Box, across, down, points
from md2pdfLib.presentation.pptx.paints import bar_paint, near_paint, quiet_paint, second_paint
from md2pdfLib.presentation.pptx.pptx_common import brand_tokens
from md2pdfLib.presentation.pptx.tones import TONES, theme_colors
from md2pdfLib.presentation.pptx.typeset import Style, measure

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


def test_a_long_range_is_set_smaller_than_the_gap_to_its_neighbour(context: MakeContext):
    cells = ["12 to 13.5 %"] * 6
    spec = table("dots", ["", *"ABCDEF"], ["x", *cells], style="square")
    shapes = [shape for name, shape in _shapes(_drawn(spec, context)).items() if name[1:] == " x"]
    for one, other in itertools.pairwise(shapes):
        size = int(re.findall(r'sz="(\d+)"', one)[0])
        runs = [Run(cells[0], bold=True)]
        assert size < 2400 and boxes(one)[0].x + measure(runs, Style(size, "")) < boxes(other)[0].x


def test_a_long_head_of_a_square_wraps_over_its_own_dots(context: MakeContext):
    head = "Sending the picture to every viewer"
    spec = table(
        "dots", ["", head, "Two"], ["x", "4 %", "3 %"], ["y", "4 %", "3 %"], style="square"
    )
    box = BODY._replace(cx=BODY.cx * 5 // 8)
    drawn = draw(spec, box, context())
    shapes = _shapes(drawn.shapes[-1])
    long, short = boxes(shapes[f"Name {head}"])[0], boxes(shapes["Name Two"])[0]
    assert long.right < short.x and long.bottom == pytest.approx(short.bottom, abs=2)
    assert long.cy > points(30), "two lines"
    assert 'anchor="b"' in shapes["Name Two"], "the short one stands beside the last line"
    every = [boxes(shape)[0] for shape in shapes.values()]
    assert max(each.right for each in every) <= box.right + 2
    assert box.y + drawn.cy == pytest.approx(max(each.bottom for each in every), abs=points(1))


def test_a_legend_with_room_stays_on_one_line(context: MakeContext):
    """The sum of rounded words may be a hair wider than the whole."""
    words = "no answer at all", "wrong answer", "right answer", "a few more", "on"
    spec = listed("dots", *(item("9", each) for each in words), style="line")
    legend = [shape for name, shape in _shapes(_drawn(spec, context)).items() if "Group" in name]
    assert len(legend) == 5
    assert all(boxes(shape)[0].cy < 1.5 * points(TEXT / 100 * 1.2) for shape in legend)


def test_a_legend_wraps_and_stays_inside_its_figure(context: MakeContext):
    groups = [item("9", "words that explain a group of the dots " * 2) for _ in range(3)]
    drawn = draw(listed("dots", *groups, style="line"), BODY, context())
    every = [boxes(shape)[0] for shape in _shapes(drawn.shapes[-1]).values()]
    assert max(each.right for each in every) <= BODY.right + 2
    assert max(each.bottom for each in every) <= BODY.y + drawn.cy + 2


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
        (table("dots", ["", "A"], ["x", "1.2.3 %"], style="square"), "'1.2.3 %' is no share"),
        (
            table("dots", ["", "Donaudampfschiff" * 3, "B"], ["x", "1 %", "2 %"], style="square"),
            "is wider than its squares; shorten it",
        ),
        (
            listed("dots", *[item("1", "one more group of dots")] * 90, style="line"),
            "need more room",
        ),
        (listed("dots", item("7", "Donaudampf" * 12), style="line"), "a word of"),
        (listed("dots", item("4", "a", "accent"), item("12", "b"), style="field"), "accent"),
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


TWO = ["", "a"], ["x", "9"], ["y", "1"]


def _lanes(header: list[str], *rows: list[str], **attrs: str) -> Spec:
    return table("lanes", header, *rows, title="One block is one picture", **attrs)


def _hex(paint: str) -> str:
    """The colour of a fill as a plain number."""
    value = re.findall(r'<a:(?:srgbClr|schemeClr) val="(\w+)"', paint)[0]
    return theme_colors(brand_tokens()).get(value, value).lstrip("#")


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


def _film(context: MakeContext, **attrs: str) -> dict[str, list[str]]:
    """Every shape of the sample as a film, by its name."""
    made = context()
    (made.folder / "cat.jpg").write_bytes(jpeg(900, 1600))
    spec = Spec("lanes", attrs={**LANES.attrs, "film": "cat.jpg", **attrs}, blocks=LANES.blocks)
    out: dict[str, list[str]] = {}
    xml = draw(spec, BODY, made).shapes[-1]
    for shape in re.findall(r"<p:(?:sp|pic)>.*?</p:(?:sp|pic)>", xml, re.S):
        out.setdefault(re.findall(r'name="([^"]*)"', shape)[0], []).append(shape)
    return out


def test_a_film_fills_every_finished_block(context: MakeContext):
    film = _film(context, focus="0.5,0.2")
    [slow] = [boxes(shape)[0] for shape in film["Slow cores: 1 done"]]
    pictures = [boxes(shape)[0] for name in film for shape in film[name] if "<p:pic>" in shape]
    assert len(pictures) == 1 + 2 + 4 + 5
    assert slow.inset(points(2)).cx < pictures[0].cx < slow.cx, "a thin frame has the lane's colour"
    assert slow.inset(points(2)).cy < pictures[0].cy < slow.cy
    assert len({each.cx for each in pictures}) == 4, "as wide as the block of its own lane"


def test_a_screen_reader_passes_the_pictures_of_a_film_over(context: MakeContext):
    pictures = [each for each in _film(context)["Picture cat.jpg"] if "<p:pic>" in each]
    assert pictures
    for picture in pictures:
        assert 'descr=""' in picture and "title=" not in picture
        assert '<adec:decorative val="1"' in picture


def test_the_values_of_a_film_stand_beside_it(context: MakeContext):
    film = _film(context)
    values, names = (
        [boxes(shape)[0] for name in film if name.startswith(what) for shape in film[name]]
        for what in ("Value", "Name")
    )
    start = boxes(film["Slow cores: 1 done"][0])[0].x
    assert len(values) == len(names) == 4
    assert all(
        name.right < value.x and value.right < start
        for name, value in zip(names, values, strict=True)
    )


@pytest.mark.parametrize("tone", TONES)
@pytest.mark.parametrize(
    ("attrs", "look"),
    [
        (
            {"highlight": "With fast memory", "quiet": "Slow cores"},
            ["quiet", "near", "near", "mark"],
        ),
        ({"highlight": "With fast memory"}, ["pale", "pale", "pale", "mark"]),
        ({"quiet": "Slow cores"}, ["quiet", "mark", "mark", "mark"]),
        ({}, ["mark"] * 4),
    ],
)
def test_every_lane_shows_what_it_is(
    attrs: dict[str, str], look: list[str], tone: str, context: MakeContext
):
    spec = replace(LANES, attrs={"title": "One block is one picture", "unit": "ms", **attrs})
    xml, slide = _drawn(spec, context, tone=tone), TONES[tone]
    paints = {"quiet": second_paint, "near": near_paint, "pale": quiet_paint, "mark": bar_paint}
    inks = re.findall(r'name="Value".*?<a:rPr[^>]*><a:solidFill>(.*?)</a:solidFill>', xml, re.S)
    blocks = re.findall(r': \d done"/>.*?</p:sp>', xml, re.S)
    for name, ink, block in zip(look, inks, blocks, strict=True):
        paint = paints[name](slide)
        assert f"</a:custGeom>{paint}" in block
        assert contrast(ink, _hex(paint)) >= 4.5
    names = re.findall(r'name="Name [^>]*>.*?<a:rPr[^>]*><a:solidFill>(.*?)</a:solidFill>', xml)
    assert len(names) == 4
    assert all(contrast(name, slide.background) >= 4.5 for name in names)


def test_a_rest_that_is_only_a_dirty_edge_is_left_out(context: MakeContext):
    head, title = ["", "a"], "One block is one picture"
    for quick, there in (("49.2", False), ("47", True)):
        spec = table("lanes", head, ["Slow", "100"], ["Quick", quick], title=title)
        assert ("Quick: not done" in _shapes(_drawn(spec, context))) == there


@pytest.mark.parametrize(
    ("spec", "box", "message"),
    [
        (_lanes(["", "a", "b"], ["x", "1", "2"]), BODY, "needs two columns"),
        (_lanes(["", "a"], ["x", "1"]), BODY, "draws 2 to 6 lanes, not 1"),
        (_lanes(["", "a"], ["x", "10"], ["y", "6"]), BODY, "use ::: chart"),
        (_lanes(["", "a"], ["x", "10"], ["y", "-"]), BODY, "'y' needs a number"),
        (_lanes(*TWO, highlight="z"), BODY, "highlight names no row of the figure: z"),
        (_lanes(*TWO, quiet="z"), BODY, "quiet names no row of the figure: z"),
        (_lanes(*TWO, quiet="x", highlight="x"), BODY, "'x' stands in highlight= and in quiet="),
        (_lanes(*TWO, focus="0,0"), BODY, "focus= needs film"),
        (table("lanes", *TWO), BODY, "needs title=, which says what a block is"),
        (_lanes(["", "a"], ["x", "99"], ["y", "1"], unit="ms"), BODY, "are too narrow"),
        (_lanes(["", "a"], ["long name " * 5, "9"], ["y", "1"]), BODY, "shorten them"),
        (LANES, BODY._replace(cy=down(0.2)), "need more height"),
    ],
)
def test_lanes_refuse_what_would_not_say_it(
    spec: Spec, box: Box, message: str, context: MakeContext
):
    with pytest.raises(ComponentError, match=message):
        draw(spec, box, context())
