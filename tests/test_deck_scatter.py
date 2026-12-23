"""``::: scatter``: points where their values put them, and words that nothing runs through."""

from __future__ import annotations

import itertools
import re

import pytest
from deck_samples import SAMPLES
from pptx_deck import BODY, MakeContext, boxes, contrast, named, table

from md2pdfLib.presentation.pptx.components import draw
from md2pdfLib.presentation.pptx.content import Item, Run, Spec, Table
from md2pdfLib.presentation.pptx.drawing import ComponentError
from md2pdfLib.presentation.pptx.geometry import Box
from md2pdfLib.presentation.pptx.scatter import make_axis
from md2pdfLib.presentation.pptx.tones import TONES, fill

SAMPLE = SAMPLES["scatter"]
HEAD = ["Model", "State", "x", "y"]


def _drawn(spec: Spec, context: MakeContext, tone: str = "white") -> str:
    [shape] = draw(spec, BODY, context(tone)).shapes
    return shape


def _all(xml: str, name: str) -> list[Box]:
    """The frames of all shapes whose name starts with *name*."""
    shapes = re.findall(r"<p:(?:sp|cxnSp)>.*?</p:(?:sp|cxnSp)>", xml, re.S)
    return [boxes(shape)[0] for shape in shapes if f'name="{name}' in shape]


def _middle(box: Box) -> tuple[float, float]:
    return box.x + box.cx / 2, box.y + box.cy / 2


@pytest.mark.parametrize(
    ("values", "low", "high", "axis"),
    [
        ([44, 33, 11], None, None, (0, 50, 10)),
        ([20, 15, 23], 10, 26, (10, 26, 4)),
        ([98, 99], None, None, (98, 99, 0.2)),
        ([5], None, None, (0, 5, 1)),
        ([0], None, None, (0, 1, 0.2)),
        ([0.3, 2], None, None, (0, 2, 0.5)),
        ([3], 3, None, (3, 4, 0.2)),
    ],
)
def test_an_axis_runs_in_even_steps_around_its_values(
    values: list[float], low: float | None, high: float | None, axis: tuple[float, float, float]
):
    found = make_axis(values, low, high, "x")
    assert found == pytest.approx(axis)
    assert found.ticks()[-1] == pytest.approx(found.high)


def test_every_point_lies_where_its_values_put_it(context: MakeContext):
    xml = _drawn(SAMPLE, context)
    plot = _all(xml, "Goal corner")[0]
    for name, x, y in (("Large slow cores", 44, 20), ("Large fast memory", 23, 23)):
        at = _middle(_all(xml, f"Point {name}")[0])
        assert at[0] == pytest.approx(plot.x + x / 50 * plot.cx, abs=2)
        assert at[1] == pytest.approx(plot.bottom - (y - 10) / 16 * plot.cy, abs=2)


def test_only_the_key_state_is_gold_and_it_is_tied_with_dots(context: MakeContext):
    xml = _drawn(SAMPLE, context)
    sizes = {
        name: _all(xml, f"Point {name}")[0].cx
        for name in ("Large slow cores", "Large fast cores", "Large fast memory")
    }
    assert sorted(sizes.values()) == list(sizes.values()), "later states are larger"
    assert xml.count(fill(TONES["white"].key)) == 1
    assert "sysDot" in named(xml, "Link") and "tailEnd" not in named(xml, "Link")
    assert xml.count("<a:tailEnd") == xml.count('name="Arrow"') == 2


def test_a_state_is_named_once(context: MakeContext):
    texts = re.findall(r"<a:t>([^<]*)</a:t>", _drawn(SAMPLE, context))
    assert texts.count("slow cores") == texts.count("Large") == texts.count("fast memory") == 1
    assert "44 s, 25 W" in texts and "Fast and right" in texts


def test_no_words_meet_a_point_a_line_or_other_words(context: MakeContext):
    xml = _drawn(SAMPLE, context)
    words = [*_all(xml, "Label"), *_all(xml, "Goal")[1:]]
    assert len(words) == 6
    for one, other in itertools.combinations(words, 2):
        assert not one.meets(other)
    for label in words:
        assert not any(label.meets(point) for point in _all(xml, "Point"))
        crossing = [line for line in _all(xml, "Grid") if line._replace(cy=1).meets(label)]
        assert not crossing, "the grid has a gap behind words"


def test_words_go_to_a_free_side_of_their_point(context: MakeContext):
    rows = ["A", "", "10", "5"], ["B", "", "11", "5"], ["C", "", "20", "9"]
    xml = _drawn(table("scatter", HEAD, *rows, ymin="0"), context)
    points = _all(xml, "Point")
    for label in _all(xml, "Label"):
        assert not any(label.meets(point) for point in points)


def test_an_arrow_needs_room_for_more_than_its_head(context: MakeContext):
    rows = ["A", "old", "10", "5"], ["", "new", "10.5", "5"], ["B", "", "20", "9"]
    assert 'name="Arrow"' not in _drawn(table("scatter", HEAD, *rows), context)
    rows[1][2] = "14"
    assert 'name="Arrow"' in _drawn(table("scatter", HEAD, *rows), context)


def test_a_first_state_is_only_hollow_when_another_one_follows(context: MakeContext):
    xml = _drawn(table("scatter", HEAD, ["A", "", "1", "2"], ["B", "", "3", "4"]), context)
    assert xml.count(f"{fill(TONES['white'].mark)}<a:ln") == 2
    assert "Arrow" not in xml


@pytest.mark.parametrize("tone", TONES)
def test_marks_and_words_stand_out_on_every_tone(tone: str, context: MakeContext):
    xml = _drawn(SAMPLE, context, tone)
    for name in ("Point Large fast cores", "Arrow", "Link"):
        [*_, color] = re.findall(r"<a:solidFill>(.*?)</a:solidFill>", named(xml, name))
        assert contrast(color, TONES[tone].background) >= 3
    first = named(xml, "Point Large slow cores").partition("</p:spPr>")[0]
    edge = first if TONES[tone].dark else first.partition("<a:ln ")[2]
    assert contrast(edge, TONES[tone].background) >= 3


def _keyed(*rows: list[str]) -> Spec:
    """A scatter whose states are all the key one."""
    cells = [
        (Item((Run(row[0]),)), Item((Run(row[1], marks=("key",), span=1),)), *map(_plain, row[2:]))
        for row in rows
    ]
    return Spec("scatter", blocks=(Table(tuple(map(_plain, HEAD)), tuple(cells)),))


def _plain(text: str) -> Item:
    return Item((Run(text),))


CROWD = [[f"A rather long name {n}", "state", "10", "10"] for n in range(5)]


@pytest.mark.parametrize(
    ("spec", "message"),
    [
        (table("scatter", ["", "x", "y"], ["A", "1", "2"]), "the columns name, state, x, y"),
        (table("scatter", HEAD, ["A", "", "1", "-"]), "'A' needs a number for both axes"),
        (table("scatter", HEAD, ["A", "", "4", "2"], xmax="3"), "outside xmin and xmax"),
        (table("scatter", HEAD, ["A", "", "4", "2"], ymin="3"), "outside ymin and ymax"),
        (table("scatter", HEAD, ["A", "", "4", "2"], xmin="4", xmax="4"), "larger than xmin"),
        (table("scatter", HEAD, ["A", "", "4", "2"], ymin="low"), "ymin=low is no number"),
        (table("scatter", HEAD, ["A", "", "4", "2"], xmin="0", xmax="97.3"), "no round steps"),
        (table("scatter", HEAD, ["A", "", "4", "2"], corner="top-left"), "corner= needs goal="),
        (table("scatter", HEAD, ["A", "", "4", "2"], goal="G", corner="top"), "corner=top is unkn"),
        (table("scatter", HEAD, *([f"{n}", "", "1", "2"] for n in range(6))), "at most 5 items"),
        (table("scatter", HEAD, *(["A", "", f"{n}", "2"] for n in range(4))), "3 states each"),
        (
            table("scatter", HEAD, *([name, "", "1", "2"] for name in "ABA")),
            "of one item stand below each other",
        ),
        (table("scatter", HEAD, *CROWD), "cover each other"),
        (table("scatter", HEAD, ["A long name " * 9, "", "1", "2"]), "no free place for"),
        (_keyed(["A", "x", "1", "2"], ["B", "y", "3", "4"]), "one .key at most"),
    ],
)
def test_a_scatter_refuses_what_could_not_be_read(spec: Spec, message: str, context: MakeContext):
    with pytest.raises(ComponentError, match=message):
        draw(spec, BODY, context())


def test_a_scatter_needs_room(context: MakeContext):
    with pytest.raises(ComponentError, match="needs more room"):
        draw(SAMPLE, BODY._replace(cy=BODY.cy // 3), context())
