"""The path: stations on a line that is done or still to come, and that may split."""

from __future__ import annotations

import re
from dataclasses import replace

import pytest
from pptx_deck import BODY, MakeContext, boxes, item, listed, named
from pptx_shapes import box_of, everything, paragraphs, shapes

from md2pdfLib.presentation.pptx.columns import text_columns
from md2pdfLib.presentation.pptx.components import draw
from md2pdfLib.presentation.pptx.content import Spec
from md2pdfLib.presentation.pptx.drawing import ComponentError
from md2pdfLib.presentation.pptx.geometry import Box
from md2pdfLib.presentation.pptx.path import SIZE, SIZES_LARGE
from md2pdfLib.presentation.pptx.tones import TONES, WHITE, fill
from md2pdfLib.presentation.pptx.typeset import block, text_height, wrap

WHITE_TONE = TONES["white"]
ARCHES = "amd64,arm64,riscv64"


def _drawn(spec: Spec, context: MakeContext, box: Box = BODY) -> str:
    return everything(draw(spec, box, context()))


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
        (
            listed("path", item("A", "word " * 500, split="4"), item("B")),
            "the text of 'A' does not fit at 14",
        ),
    ],
)
def test_a_path_that_would_look_broken_is_refused(spec: Spec, message: str, context: MakeContext):
    with pytest.raises(ComponentError, match=rf"^::: path: .*{re.escape(message)}"):
        draw(spec, BODY, context())


def test_a_fan_without_room_is_named_as_the_cause(context: MakeContext):
    low = BODY._replace(cy=round(0.35 * BODY.cy))
    steps = item("Build", "One tag"), item("Publish", "One tag", split="a,b,c,d")
    with pytest.raises(ComponentError, match=r"its 4 branches leave too little room.* height="):
        draw(listed("path", *steps), low, context())
    assert draw(listed("path", item("Build", "One tag"), item("Publish")), low, context())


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


# The line and its stations


@pytest.mark.parametrize(("kind", "mark"), [("flow", "accent"), ("path", "key")])
def test_every_step_has_a_station_on_the_line_and_the_one_that_matters_is_gold(
    kind: str, mark: str, context: MakeContext
):
    xml = _drawn(listed(kind, item("A"), item("B", "", mark), item("C")), context)
    line, stations = box_of(xml, "Line"), shapes(xml, "Station")
    places = [boxes(shape)[0] for shape in stations]
    assert all(abs(each.y + each.cy // 2 - line.y) <= 1 for each in places)
    assert places[1].cx > places[0].cx == places[2].cx
    assert [fill(WHITE_TONE.key) in shape for shape in stations] == [False, True, False]


def test_a_path_is_solid_up_to_now_and_dotted_behind_it(context: MakeContext):
    steps = item("A"), item("B", "", "key"), item("C", "", "open"), item("D", "", "open")
    xml = _drawn(listed("path", *steps), context)
    now, later = box_of(xml, "Station B"), box_of(xml, "Station C")
    done = named(xml, "Line")
    assert "prstDash" not in done and boxes(done)[0].right == now.x
    ahead = shapes(xml, "Line to come")
    assert len(ahead) == 3 and all('prstDash val="dot"' in shape for shape in ahead)
    first = boxes(ahead[0])[0]
    assert now.right <= first.x and first.right <= later.x, "dots under a station look like dirt"
    assert fill(WHITE) in named(xml, "Station C") and fill(WHITE) not in named(xml, "Station A")


def test_the_alt_text_says_now_only_before_a_later_step(context: MakeContext):
    steps = item("A"), item("B", "", "key"), item("C", "", "open")
    assert "A; B (now); C (later)" in _drawn(listed("path", *steps), context)
    done = item("A"), item("B", "", "key"), item("C")
    xml = _drawn(listed("path", *done), context)
    assert "A; B (key step); C" in xml and "(now)" not in xml


def test_a_path_that_is_done_has_no_dots(context: MakeContext):
    assert "prstDash" not in _drawn(listed("path", item("A"), item("B")), context)


def test_a_path_grows_with_the_room_and_only_a_flow_shrinks(context: MakeContext):
    def size(spec: Spec, box: Box) -> int:
        text = named(_drawn(spec, context, box), "A").split("</a:r>")[1]
        return int(re.findall(r'sz="(\d+)"', text)[0])

    path = listed("path", item("A", "word " * 24), item("B", "word " * 24))
    assert (size(path, BODY), size(path, _low(0.5)), size(path, _low(0.36))) == (*SIZES_LARGE, SIZE)
    lower = _low(0.31)
    with pytest.raises(ComponentError, match="does not fit at 14 pt"):
        draw(path, lower, context())
    drawn = draw(replace(path, kind="flow"), lower, context())
    assert drawn.notes and "hard to read" in drawn.notes[0]


def test_a_whole_head_counts_more_than_large_text(context: MakeContext):
    steps = (
        item("Question", "“How many visits were there yesterday?”"),
        item("Language model", "picks a tool"),
        item("ObservANT", "looks into its visit log"),
        item("Language model", "reads the result and answers"),
        item("I approve", "before anything changes"),
    )
    xml = _drawn(listed("path", *steps), context)
    for name in ("Question", "Language model", "ObservANT", "I approve"):
        head, body = paragraphs(named(xml, name))
        assert body.style.size == SIZES_LARGE[1]
        assert len(wrap(head.text, head.style, box_of(xml, name).cx) or ()) == 1


@pytest.mark.parametrize(("kind", "head"), [("path", "Several short words"), ("flow", "Two words")])
def test_a_head_that_breaks_at_every_usual_size_costs_nothing(
    kind: str, head: str, context: MakeContext
):
    box = BODY._replace(cx=round(0.8 * BODY.cx)) if kind == "flow" else BODY
    xml = _drawn(listed(kind, *(item(head, "text") for _ in range(6))), context, box)
    _, body = paragraphs(named(xml, head))
    assert body.style.size == SIZES_LARGE[0]


def _low(share: float) -> Box:
    return BODY._replace(cy=round(BODY.cy * share))


def test_large_text_has_large_stations_and_small_text_no_smaller_ones(context: MakeContext):
    path = listed("flow", item("A", "word " * 24), item("B", "word " * 24, "accent"))
    large, usual, small = (_drawn(path, context, _low(share)) for share in (1, 0.36, 0.31))
    for name in ("Station A", "Station B"):
        sizes = [box_of(xml, name).cx for xml in (large, usual, small)]
        assert sizes[0] > 1.25 * sizes[1] and sizes[1] == sizes[2]
        assert box_of(large, name).bottom < box_of(large, name[-1]).y


def test_a_quiet_step_is_grey_and_the_one_that_matters_dark(context: MakeContext):
    steps = item("A", "text", "muted"), item("B", "text", "key"), item("C", "text")
    texts = [named(_drawn(listed("path", *steps), context), name) for name in "ABC"]
    assert [fill(WHITE_TONE.strong) in text for text in texts] == [False, True, True]
    assert [fill(WHITE_TONE.body) in text for text in texts] == [True, False, True]


# A path that splits


def _split(*steps: str, split: str = ARCHES, fork: str = "") -> Spec:
    """Step A, which splits, and more steps named B, C ... with these marks."""
    marks = (fork,) if fork else ()
    others = (item(name, "", *filter(None, [mark])) for name, mark in zip("BCD", steps))  # noqa: B905
    return listed("path", item("A", "", *marks, split=split), *others)


def test_a_split_goes_on_along_its_lowest_branch(context: MakeContext):
    xml = _drawn(_split("key", ""), context)
    lines = [boxes(shape)[0] for shape in shapes(xml, "Branch")]
    assert [name in xml for name in ("amd64", "arm64", "riscv64")] == [True] * 3
    assert len({each.y for each in lines}) == 3
    middle = box_of(xml, "Station B")
    assert abs(middle.y + middle.cy // 2 - max(each.y for each in lines)) <= 1
    arrows = [boxes(shape)[0].right for shape in shapes(xml, "Arrow")]
    assert arrows == [BODY.right] * 3
    assert box_of(xml, "B").y > max(each.y for each in lines)


@pytest.mark.parametrize("names", [ARCHES, "a branch with a long name,another", "3"])
def test_the_fan_has_a_place_of_its_own(names: str, context: MakeContext):
    xml = _drawn(_split("key", "", split=names), context)
    curves = [boxes(shape)[0] for shape in shapes(xml, "Curve")]
    station, text = box_of(xml, "Station B"), box_of(xml, "B")
    assert all(box_of(xml, "A").right <= curve.x < curve.right < station.x for curve in curves)
    for shape in shapes(xml, "Name "):
        name = boxes(shape)[0]
        assert name.right < station.x and not name.meets(text)


def test_a_split_by_number_has_no_names_and_is_told_by_its_number(context: MakeContext):
    xml = _drawn(_split("", split="3"), context)
    assert len(shapes(xml, "Curve")) == 3 and not shapes(xml, "Name")
    assert "A, which splits into 3 branches; B" in xml
    assert "A, which splits into amd64, arm64, riscv64; B" in _drawn(_split(""), context)


def test_only_the_branch_with_the_stations_has_dots_behind_now(context: MakeContext):
    xml = _drawn(_split("key", "open"), context)
    dotted = [name for name in ARCHES.split(",") if shapes(xml, f"Branch {name} to come")]
    assert dotted == ["riscv64"]
    right = [box_of(xml, f"Branch {name}").right for name in ("amd64", "arm64")]
    assert right[0] == right[1] > box_of(xml, "Station C").right
    assert "prstDash" not in "".join(shapes(xml, "Curve"))


@pytest.mark.parametrize("fork", ["", "key"])
def test_a_split_that_is_still_to_come_is_dotted(fork: str, context: MakeContext):
    xml = _drawn(_split("open", fork=fork), context)
    drawn = [*shapes(xml, "Curve"), *shapes(xml, "Branch")]
    assert len(shapes(xml, "Curve")) == 3
    assert all('prstDash val="dot"' in shape for shape in drawn)
