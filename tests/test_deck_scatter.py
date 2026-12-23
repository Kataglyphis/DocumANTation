"""``::: scatter``: points where their values put them, and words that nothing runs through."""

from __future__ import annotations

import itertools
import re
from dataclasses import replace

import pytest
from deck_samples import SAMPLES
from pptx_deck import BODY, MakeContext, boxes, contrast, named, table

from md2pdfLib.presentation.pptx import labels
from md2pdfLib.presentation.pptx.components import draw
from md2pdfLib.presentation.pptx.content import Item, Run, Spec, Table
from md2pdfLib.presentation.pptx.drawing import ComponentError
from md2pdfLib.presentation.pptx.geometry import Box, points
from md2pdfLib.presentation.pptx.labels import (
    APART,
    Place,
    Words,
    _apart,
    _best,
    _free,
    along,
    distance,
)
from md2pdfLib.presentation.pptx.scatter import EDGE, make_axis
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


def _lines(xml: str, name: str) -> list[list[tuple[float, float]]]:
    """Points along every connector whose name starts with *name*, one point wide at most."""
    out = []
    for shape in re.findall(r"<p:cxnSp>.*?</p:cxnSp>", xml, re.S):
        if f'name="{name}' in shape:
            box, up = boxes(shape)[0], ("flipH" in shape) != ("flipV" in shape)
            ends = (box.bottom, box.y) if up else (box.y, box.bottom)
            steps = [n / 100 for n in range(101)]
            out.append([(box.x + n * box.cx, ends[0] + n * (ends[1] - ends[0])) for n in steps])
    return out


def _inside(at: tuple[float, float], box: Box) -> bool:
    return box.x < at[0] < box.right and box.y < at[1] < box.bottom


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
        ([25_000_000], None, None, (0, 25_000_000, 5_000_000)),
        ([0.0003], None, None, (0, 0.0003, 0.0001)),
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


def _with_key(spec: Spec, state: str) -> Spec:
    """The same scatter with one state as the key one."""
    cell = Item((Run(state, marks=("key",), span=1),))
    rows = [
        tuple(cell if each.text == state else each for each in row) for row in spec.table().rows
    ]
    return replace(spec, blocks=(Table(spec.table().header, tuple(rows)),))


PLAIN = table(
    "scatter",
    [*HEAD, "Note"],
    ["Large", "slow", "44", "20", "25 W"],
    ["", "fast", "33", "22", "24 W"],
    ["", "with the fast memory", "23", "23", "25 W"],
    ["Small", "slow", "16", "17", "24 W"],
    ["", "fast", "11", "16", "22 W"],
    ["Another model", "slow", "22", "15", "25 W"],
    ["", "fast", "15", "15", "26 W"],
    unit="s",
    ymin="10",
    ymax="26",
    goal="Fast and right",
    corner="top-left",
)
MODELS = _with_key(PLAIN, "with the fast memory")
HALF = BODY._replace(cx=round(BODY.cx * 0.6))


def _checked(spec: Spec, box: Box, context: MakeContext) -> tuple[str, tuple[str, ...]]:
    """A drawn scatter whose words keep off everything, and its notes."""
    drawn = draw(spec, box, context())
    xml = drawn.shapes[-1]
    grid, goal = _all(xml, "Grid"), _all(xml, "Goal")[1]
    plot = Box(grid[0].x, min(each.y for each in grid), 0, 0)
    right, bottom = max(each.right for each in grid), max(each.y for each in grid)
    labels = {
        shape.partition('name="Label ')[2].partition('"')[0]: boxes(shape)[0]
        for shape in re.findall(r"<p:sp>.*?</p:sp>", xml, re.S)
        if 'name="Label ' in shape
    }
    for name, label in labels.items():
        assert plot.x + EDGE <= label.x and label.right <= right - EDGE, name
        assert plot.y + EDGE <= label.y and label.bottom <= bottom - EDGE, name
        assert not label.meets(goal), name
        assert not any(label.meets(point) for point in _all(xml, "Point")), name
        for kind in ("Arrow", "Link"):
            assert not [at for ends in _lines(xml, kind) for at in ends if _inside(at, label)], name
    items = {row[0].text for row in spec.table(".key").rows} - {""}
    for (one, box_1), (other, box_2) in itertools.combinations(labels.items(), 2):
        whose = [next(item for item in items if name.startswith(item)) for name in (one, other)]
        if whose[0] != whose[1]:
            assert distance(box_1, box_2) >= APART, (one, other)
    return xml, drawn.notes


def test_a_full_figure_keeps_its_words_apart_and_beside_their_points(context: MakeContext):
    xml, notes = _checked(MODELS, HALF, context)
    assert not notes and "Leader" not in xml
    for point in _all(xml, "Point"):
        near = min(distance(label, point) for label in _all(xml, "Label"))
        assert near <= points(12)
    best, at = (
        _all(xml, "Label Large with the fast memory")[0],
        _all(xml, "Point Large with the fast memory")[0],
    )
    assert best.right < at.x, "away from the line to the point before"


def test_a_lower_figure_has_smaller_words_and_says_so(context: MakeContext):
    titled = replace(MODELS, attrs={**MODELS.attrs, "title": "A title"})
    for spec, box in ((titled, HALF), (MODELS, HALF._replace(cy=points(262)))):
        xml, notes = _checked(spec, box, context)
        assert "12 pt" in notes[0] and "Leader" not in xml


def test_words_that_stand_far_off_are_tied_to_their_point(context: MakeContext):
    xml, _ = _checked(MODELS, HALF._replace(cy=points(240)), context)
    leaders, words = _lines(xml, "Leader"), _all(xml, "Label")
    assert leaders
    for ends in leaders:
        touched = [
            each
            for each in words
            if any(_inside(at, each.inset(-points(1))) for at in (ends[0], ends[-1]))
        ]
        assert len(touched) == 1
        assert not [at for at in ends[3:-3] for each in words if _inside(at, each.inset(9))]


AREA = Box(0, 0, points(400), points(300))


def _beside(x: int, y: int, item: str = "A") -> Words:
    """Words of three lines beside a point at *x*, *y*."""
    mark = Box(points(x) - points(8), points(y) - points(8), points(16), points(16))
    return Words(mark, points(80), points(54), points(18), item)


@pytest.mark.parametrize("at", [(8, 150), (392, 150), (200, 8), (200, 292)])
def test_words_stay_inside_at_every_edge(at: tuple[int, int]):
    for place in _free(_beside(*at), [_beside(*at)], AREA, [], far=True):
        box = place.box
        assert box.x >= 0 and box.y >= 0
        assert box.right <= AREA.right and box.bottom <= AREA.bottom


def test_a_leader_runs_over_no_other_point_and_no_other_words():
    here, there = _beside(150, 150), _beside(180, 150, "B")
    leaders = [place for place in _free(here, [here, there], AREA, [], far=True) if place.leader]
    assert leaders and all(
        place.box.x < there.mark.right for place in leaders if place.leader[1][1] == points(150)
    )
    for place in leaders:
        assert not any(part.meets(there.mark) for part in along(*place.leader))
    tied = Place(
        Box(points(100), 0, points(80), points(20)),
        "l",
        0,
        ((0, points(10)), (points(100), points(10))),
    )
    between = Place(Box(points(40), 0, points(20), points(20)), "l", 0)
    aside = between._replace(box=between.box._replace(y=points(60)))
    assert not _apart(tied, between, 0) and not _apart(between, tied, 0)
    assert _apart(tied, aside, 0)


def test_the_cheapest_places_win_and_the_search_ends(monkeypatch: pytest.MonkeyPatch):
    costs = [[0, 1], [0, 5]]
    fits = {(a, n, b): 3 for a, b in ((0, 1), (1, 0)) for n in (0, 1)}
    fits[0, 0, 1], fits[1, 0, 0] = 2, 2
    assert _best(costs, fits) == [1, 0], "0 + 5 is worse than 1 + 0"
    monkeypatch.setattr(labels, "MAX_STEPS", 1)
    assert _best(costs, fits) == [], "without an answer the figure is refused"


def test_a_state_looks_the_same_in_every_item(context: MakeContext):
    rows = [
        ["A", "slow", "40", "20"],
        ["", "fast", "30", "20"],
        ["B", "slow", "20", "10"],
        ["C", "fast", "10", "15"],
    ]
    xml = _drawn(table("scatter", HEAD, *rows, xmin="0", ymin="0"), context)

    def look(name: str) -> tuple[int, str]:
        shape = named(xml, f"Point {name}")
        return boxes(shape)[0].cx, shape.partition("</a:prstGeom>")[2].partition("</p:spPr>")[0]

    assert look("A slow") == look("B slow") != look("A fast") == look("C fast")
    rows[2:] = [["B", "fast", "20", "10"], ["", "turbo", "10", "15"]]
    xml = _drawn(table("scatter", HEAD, *rows, xmin="0", ymin="0"), context)
    assert len({look(name) for name in ("A slow", "A fast", "B turbo")}) == 3
    assert look("B fast") == look("A fast")
    filled = look("A fast")
    rows[1][1], rows[3][1] = "best", "fast"
    rows[2][1] = "slow"
    xml = _drawn(_with_key(table("scatter", HEAD, *rows, xmin="0", ymin="0"), "best"), context)
    assert look("B fast") == filled, "the gold state takes no look away from the others"


def test_close_states_are_tied_without_a_head(context: MakeContext):
    rows = ["A", "slow", "24", "10"], ["", "fast", "22.5", "11"], ["B", "", "40", "20"]
    xml = _drawn(table("scatter", HEAD, *rows, xmin="0", ymin="0"), context)
    [ends] = _lines(xml, "Link")
    middles = [_middle(_all(xml, f"Point A {state}")[0]) for state in ("slow", "fast")]
    for end, middle in zip(sorted((ends[0], ends[-1])), sorted(middles), strict=True):
        assert end == pytest.approx(middle, abs=2)
    assert "tailEnd" not in named(xml, "Link")
    assert xml.index('name="Link"') < xml.index('name="Point A slow"'), "under both points"


def test_every_number_stands_at_its_place_on_the_axis(context: MakeContext):
    rows = ["A", "", "500", "1200"], ["B", "", "2400", "3800"]
    xml = _drawn(table("scatter", HEAD, *rows, xmin="0", ymin="0"), context)
    grid = sorted({each.y for each in _all(xml, "Grid")})
    ticks = sorted(_middle(each)[1] for each in _all(xml, "Tick y"))
    assert ticks == pytest.approx(grid, abs=points(2))
    texts = re.findall(r"<a:t>([^<]*)</a:t>", xml)
    assert {"4,000", "2,000", "2,500"} <= set(texts), "with separators"


def test_the_item_with_the_key_state_has_the_larger_name(context: MakeContext):
    xml = _drawn(SAMPLE, context)
    sizes = {
        name: int(re.findall(rf'sz="(\d+)"[^>]*>(?:(?!<a:t>).)*<a:t>{name}</a:t>', xml)[0])
        for name in ("Large", "Small")
    }
    assert sizes["Large"] > sizes["Small"]


def test_words_go_to_a_free_side_of_their_point(context: MakeContext):
    rows = ["A", "", "10", "5"], ["B", "", "11", "5"], ["C", "", "20", "9"]
    xml = _drawn(table("scatter", HEAD, *rows, ymin="0"), context)
    for label in _all(xml, "Label"):
        assert not any(label.meets(point) for point in _all(xml, "Point"))


def test_an_arrow_needs_room_for_more_than_its_head(context: MakeContext):
    rows = ["A", "old", "10", "5"], ["", "new", "10.7", "5"], ["B", "", "20", "9"]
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
        (table("scatter", HEAD, *CROWD), "'A rather long name 0 state' and .* cover each other"),
        (table("scatter", ["a", "b", "x " * 90, "y"], ["A", "", "1", "2"]), "'x x .*' is wider"),
        (table("scatter", ["a", "b", "x", "y " * 90], ["A", "", "1", "2"]), "'y y .*' is wider"),
        (table("scatter", HEAD, ["A", "", "1", "2"], goal="G " * 90), "goal='G G .*' is wider"),
        (table("scatter", HEAD, ["A long name " * 9, "", "1", "2"]), "no free place for"),
        (_keyed(["A", "x", "1", "2"], ["B", "y", "3", "4"]), "one .key at most"),
    ],
)
def test_a_scatter_refuses_what_could_not_be_read(spec: Spec, message: str, context: MakeContext):
    with pytest.raises(ComponentError, match=message):
        draw(spec, BODY, context())


def test_numbers_that_touch_each_other_are_refused(context: MakeContext):
    spec = table("scatter", HEAD, ["A", "", "25000000", "2"])
    assert draw(spec, BODY, context()).shapes
    with pytest.raises(ComponentError, match="the numbers under 'x' touch each other"):
        draw(spec, BODY._replace(cx=BODY.cx * 2 // 5), context())


def test_a_scatter_needs_room(context: MakeContext):
    with pytest.raises(ComponentError, match="needs more room"):
        draw(SAMPLE, BODY._replace(cy=BODY.cy // 3), context())
