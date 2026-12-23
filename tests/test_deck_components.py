"""The deck components: what they draw, and what they refuse instead of drawing it wrong."""

from __future__ import annotations

import importlib
import io
import re
import zipfile
from collections.abc import Callable, Iterator
from pathlib import Path
from xml.etree import ElementTree

import pytest
from pptx_deck import (
    BODY,
    boxes,
    content,
    contrast,
    item,
    listed,
    part,
    slide_xml,
    source,
    table,
    write_deck,
)

from md2pdfLib.presentation.pptx import registry
from md2pdfLib.presentation.pptx.charts import BarChart, gap_width, parse_chart, workbook
from md2pdfLib.presentation.pptx.components import MARKER_NAME, draw, draw_stack
from md2pdfLib.presentation.pptx.content import Bullets, Spec
from md2pdfLib.presentation.pptx.context import Context
from md2pdfLib.presentation.pptx.drawing import ComponentError, Drawn, rectangle
from md2pdfLib.presentation.pptx.geometry import (
    CONTENT_BOTTOM,
    FOOT_BASELINE,
    LEFT,
    RIGHT,
    SLIDE,
    Box,
    down,
)
from md2pdfLib.presentation.pptx.pptx_common import DeckParts, undeclared_parts
from md2pdfLib.presentation.pptx.slides import draw_slides
from md2pdfLib.presentation.pptx.tables import column_widths
from md2pdfLib.presentation.pptx.tones import TONES, fill

BOX = BODY
CHART = table("chart", ["Board", "Time"], ["A", "120"], ["B", "75.5"], unit="ms", highlight="B")
MakeContext = Callable[..., Context]


@pytest.fixture
def context(tmp_path: Path) -> Iterator[MakeContext]:
    """The context of a component on the first slide of a deck."""
    deck = write_deck(tmp_path / "context.pptx", content("Slide"))
    with zipfile.ZipFile(deck) as archive:
        parts = DeckParts(archive)

        def make(tone: str = "white") -> Context:
            return Context(parts, "ppt/slides/slide1.xml", TONES[tone], SLIDE, tmp_path, draw)

        yield make


def _sizes(shapes: list[str]) -> set[int]:
    return {int(size) for size in re.findall(r'<a:rPr[^>]* sz="(\d+)"', "".join(shapes))}


# Every component


# One line per component, in alphabetical order.
SAMPLES = {
    "cards": listed("cards", item("A", "text", "dark"), item("B", "", "accent")),
    "chart": CHART,
    "flow": listed("flow", item("A", "text"), item("B", "", "accent")),
    "points": listed("points", item("Lead", "text", "lead"), item("A", "text"), item("B")),
    "row": Spec("row", blocks=(CHART, listed("points", item("A", "text")))),
    "source": source("Source: here"),
    "stats": listed("stats", item("4", "cores"), item("2 × 64 KB", "of cache")),
    "table": table("table", ["", "X"], ["Row", "1"]),
}
# Components that paint a background of their own check the contrast in their own tests.
OWN_GROUND: frozenset[str] = frozenset()


def _drawable() -> list[str]:
    """The components whose module exists; the others are still to be written."""
    folder = Path(registry.__file__).parent
    return [
        kind
        for kind, target in registry.COMPONENTS.items()
        if (folder / f"{target.split(':')[0]}.py").is_file()
    ]


@pytest.mark.parametrize("tone", TONES)
@pytest.mark.parametrize("kind", sorted(SAMPLES.keys() - OWN_GROUND))
def test_every_text_of_a_component_is_readable_on_every_tone(
    kind: str, tone: str, context: MakeContext
):
    drawn = "".join(draw(SAMPLES[kind], BOX, context(tone)).shapes)
    runs = re.findall(r"<a:rPr[^>]*><a:solidFill>(.*?)</a:solidFill>", drawn)
    assert runs or kind == "chart", "a run without a colour depends on the viewer"
    for color in runs:
        assert contrast(color, TONES[tone].background) >= 4.5, color


def test_a_component_without_a_module_says_what_is_missing(
    context: MakeContext, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setitem(registry.COMPONENTS, "wall", "no_such_module:draw")
    with pytest.raises(ComponentError, match="::: wall.*no_such_module.py is missing"):
        draw(Spec("wall"), BOX, context())


def test_the_registry_and_the_filter_know_the_same_names():
    lua = (Path(registry.__file__).parent / "components.lua").read_text("utf-8")
    names = re.search(r"for name in \(\[\[(.*?)\]\]\)", lua, re.S)
    assert names and set(names.group(1).split()) == set(registry.COMPONENTS)


@pytest.mark.parametrize(
    ("spec", "message"),
    [
        (listed("points", item("A"), colums="3"), "does not know colums; it takes columns"),
        (listed("flow", item("A"), item("B"), columns="2"), "does not know columns"),
        (Spec("points", ("big",), blocks=(Bullets((item("A"),)),)), "does not know .big"),
        (listed("points", item("A", "", "loud")), "unknown mark .loud"),
        (listed("cards", item("A", "", "loud")), "unknown mark .loud"),
        (listed("cards", item("A", "", span="3"), columns="2"), "spans 3 of 2 columns"),
        (listed("cards", item("Long", "word " * 1800)), "does not fit"),
        (listed("stats", item("far too many words for one line of numbers"), columns="4"), "long"),
        (table("cards", ["A"], ["b"]), "holds only a list, not a table"),
        (listed("table", item("A")), "holds only a table, not a list"),
        (listed("points", item("A"), columns="none"), "columns=none is no number"),
        (listed("points", *(item("A") for _ in range(7))), "at most 6 items"),
        (listed("points", item("A", "", "lead"), item("B", "", "lead")), "one lead at most"),
        (listed("flow", item("A")), "2 to 6 steps"),
        (listed("flow", *(item(str(n)) for n in range(7))), "2 to 6 steps"),
        (Spec("row", blocks=(CHART,)), "at least two components"),
    ],
)
def test_what_would_look_broken_is_refused(spec: Spec, message: str, context: MakeContext):
    with pytest.raises(ComponentError, match=rf"^::: {spec.kind}: .*{re.escape(message)}"):
        draw(spec, BOX, context())


# Points and cards


def test_points_stand_on_the_slide_without_a_box(context: MakeContext):
    drawn = draw(listed("points", item("A", "text"), item("B", "text")), BOX, context())
    shape_properties = re.findall(r"<p:spPr>.*?</p:spPr>", drawn.shapes[0])
    assert len(shape_properties) == 2
    assert not any("solidFill" in properties for properties in shape_properties)


def test_the_lead_is_the_largest_text_and_stands_left(context: MakeContext):
    drawn = draw(SAMPLES["points"], BOX, context())
    lead, *rest = drawn.shapes
    assert max(_sizes([lead])) > max(_sizes(rest))
    assert boxes(lead)[0].right < min(box.x for box in boxes("".join(rest)))


def test_a_lead_with_many_long_points_moves_above_them(context: MakeContext):
    others = [item(f"Point {n}", "one more sentence of the usual length " * 3) for n in range(5)]
    drawn = draw(listed("points", item("Lead", "", "lead"), *others), BOX, context())
    lead, rest = boxes(drawn.shapes[0])[0], boxes("".join(drawn.shapes[1:]))
    assert all(lead.bottom < box.y for box in rest)


def test_cards_share_one_grid_and_stay_in_their_box(context: MakeContext):
    cards = item("Wide", "", span="2"), item("B"), item("C")
    drawn = draw(listed("cards", *cards, columns="3"), BOX, context())
    group, wide, second, third = boxes(drawn.shapes[0])
    assert wide.y == second.y < third.y
    assert wide.x == third.x == group.x == BOX.x
    assert max(box.right for box in (wide, second, third)) <= BOX.right


def test_a_dark_card_gets_a_quiet_field_and_no_other_card(context: MakeContext):
    drawn = draw(SAMPLES["cards"], BOX, context()).shapes[0]
    assert drawn.count('name="Panel ') == 1


def test_no_card_text_goes_below_the_floor(context: MakeContext):
    cards = (item(f"H{n}", "some text " * 14) for n in range(8))
    drawn = draw(listed("cards", *cards), BOX, context())
    assert min(_sizes(drawn.shapes)) >= 1100


def test_a_head_with_markup_characters_stays_well_formed(tmp_path: Path):
    deck = write_deck(
        tmp_path / "d.pptx", content("S", listed("cards", item('R&D <"x">', "a < b & c")))
    )
    draw_slides(deck)
    assert "R&amp;D" in slide_xml(deck)


# Numbers and flows


def test_every_number_of_one_component_has_one_size(context: MakeContext):
    shapes = draw(SAMPLES["stats"], BOX, context()).shapes
    assert len({size for size in _sizes(shapes) if size > 1600}) == 1


def test_a_flow_has_one_station_per_step_on_its_line(context: MakeContext):
    steps = item("A"), item("B", "", "accent"), item("C")
    shapes = draw(listed("flow", *steps), BOX, context()).shapes
    track, *stations = (boxes(shape)[0] for shape in shapes[:4])
    assert all('name="Station"' in shape for shape in shapes[1:4])
    assert all(abs(each.y + each.cy // 2 - track.y) <= 1 for each in stations)
    assert stations[1].cx > stations[0].cx
    assert fill(TONES["white"].key) in shapes[2] and fill(TONES["white"].key) not in shapes[1]


# Tables


def test_a_table_is_native_and_reports_its_height(context: MakeContext):
    drawn = draw(table("table", ["", "X"], ["Row", "1"], ["", ""], widths="1,3"), BOX, context())
    heights = [int(h) for h in re.findall(r'<a:tr h="(\d+)"', drawn.shapes[0])]
    widths = [int(w) for w in re.findall(r'<a:gridCol w="(\d+)"', drawn.shapes[0])]
    assert sum(heights) == drawn.cy <= BOX.cy
    assert widths[1] == pytest.approx(3 * widths[0], abs=3)


def test_rows_of_equal_text_are_equally_high(context: MakeContext):
    rows = [["name", "Columns the card takes"], ["other", "Columns of the grid now"]]
    drawn = draw(table("table", ["A", "B"], *rows), BOX, context())
    _, *body = re.findall(r'<a:tr h="(\d+)"', drawn.shapes[0])
    assert len(set(body)) == 1


def test_a_table_that_cannot_fit_is_refused(context: MakeContext):
    with pytest.raises(ComponentError, match="does not fit"):
        draw(table("table", ["A", "B"], *([["x", "y"]] * 40)), BOX, context())
    with pytest.raises(ComponentError, match="does not name 2 columns"):
        column_widths(table("table", ["A", "B"], ["x", "y"], widths="1,2,3"), BOX.cx)


# Charts


@pytest.mark.parametrize(
    ("spec", "message"),
    [
        (table("chart", ["", "a", "b", "c"], ["x", "1", "2", "3"]), "1 or 2 series"),
        (table("chart", ["", "a"], ["x", "12 ms"]), "put the unit in unit="),
        (table("chart", ["", "a"], ["x", "1"], highlight="y"), "names no row"),
        (table("chart", ["", "a", "b"], ["x", "1", "2"], highlight="x"), "one series"),
    ],
)
def test_a_chart_refuses_what_it_could_not_show_truthfully(spec: Spec, message: str):
    with pytest.raises(ComponentError, match=message):
        parse_chart(spec)


def test_a_gap_in_the_table_stays_a_gap():
    chart = parse_chart(table("chart", ["", "a"], ["x", "1,250"], ["y", "–"]))
    assert chart.series == (("a", (1250.0, None)),)
    assert "y" not in chart.alt_text()


def test_the_alt_text_says_every_value():
    assert parse_chart(CHART).alt_text() == "Bar chart. Time. Time, A: 120 ms; Time, B: 75.5 ms."


def test_bars_stay_slim_however_few_there_are():
    one = BarChart(("a",), (("s", (1.0,)),))
    many = BarChart(tuple("abcdefgh"), (("s", (1.0,) * 8),))
    assert gap_width(one, BOX.cy) > gap_width(many, BOX.cy) >= 40


def test_edit_data_opens_the_numbers_the_chart_shows():
    with zipfile.ZipFile(io.BytesIO(workbook(parse_chart(CHART)))) as z:
        sheet = z.read("xl/worksheets/sheet1.xml").decode()
        for name in z.namelist():
            ElementTree.fromstring(z.read(name))
    assert re.findall(r"<v>([^<]+)</v>", sheet) == ["120", "75.5"]
    assert re.findall(r"<t>([^<]*)</t>", sheet) == ["", "Time", "A", "B"]


def test_charts_on_two_slides_get_their_own_parts(tmp_path: Path):
    deck = write_deck(tmp_path / "d.pptx", content("One", CHART), content("Two", CHART, CHART))
    draw_slides(deck)
    assert undeclared_parts(deck) == set()
    with zipfile.ZipFile(deck) as z:
        names = z.namelist()
        for n in (1, 2, 3):
            ElementTree.fromstring(z.read(f"ppt/charts/chart{n}.xml"))
    types = part(deck, "[Content_Types].xml")
    rels = [part(deck, f"ppt/slides/_rels/slide{n}.xml.rels") for n in (1, 2)]
    assert len(names) == len(set(names))
    assert types.count('Extension="xlsx"') == 1
    for n in (1, 2, 3):
        assert f'PartName="/ppt/charts/chart{n}.xml"' in types
        assert f"ppt/embeddings/chart{n}.xlsx" in names
    assert [rel.count("/charts/chart") for rel in rels] == [1, 2]


# Several components on a slide


def test_components_fill_the_slide_between_the_title_and_the_foot(tmp_path: Path):
    specs = SAMPLES["stats"], SAMPLES["row"], source("Source: here")
    deck = write_deck(tmp_path / "d.pptx", content("Title", *specs))
    draw_slides(deck)
    xml = slide_xml(deck)
    assert MARKER_NAME not in xml
    title, *drawn, foot, _ = boxes(xml)
    assert min(box.y for box in drawn) > title.y
    assert max(box.bottom for box in drawn) <= min(CONTENT_BOTTOM, foot.y)
    assert max(box.right for box in drawn) <= RIGHT + 1
    assert foot.y < FOOT_BASELINE < foot.bottom


def test_height_weights_split_the_slide(context: MakeContext):
    low, high = (
        table("chart", ["", "a"], ["x", "1"], height=height, title=height) for height in ("1", "3")
    )
    drawn = draw_stack([low, high], BOX, context())
    first, second = (boxes(shape)[0] for shape in drawn.shapes)
    assert second.cy == pytest.approx(3 * first.cy, abs=3)
    assert first.bottom < second.y


def test_a_height_below_one_is_a_share_of_the_slide(context: MakeContext):
    chart = table("chart", ["", "a"], ["x", "1"], height="0.3")
    drawn = draw_stack([chart, SAMPLES["points"]], BOX, context())
    assert boxes(drawn.shapes[0])[0].cy == down(0.3)
    with pytest.raises(ComponentError, match="add up to more"):
        draw_stack([chart, chart, chart], BOX, context())


def test_the_slides_own_text_stands_above_its_components(tmp_path: Path):
    deck = write_deck(
        tmp_path / "d.pptx",
        content("Title", listed("cards", item("A")), lead="First a sentence."),
    )
    draw_slides(deck)
    _, lead, cards, _ = boxes(slide_xml(deck))
    assert lead.x == LEFT
    assert lead.bottom < cards.y


def test_an_error_names_the_slide(tmp_path: Path):
    broken = listed("cards", item("A"), columns="none")
    deck = write_deck(tmp_path / "d.pptx", content("Slide 1"), content("Slide 2", broken))
    with pytest.raises(ComponentError, match="slide 'Slide 2': ::: cards: "):
        draw_slides(deck)


# What a component may ask of the slide


@pytest.fixture
def floor(monkeypatch: pytest.MonkeyPatch) -> list[Box]:
    """Register a stand-in ``band`` that paints all it may; return the areas it was given."""
    seen: list[Box] = []

    def draw_floor(spec: Spec, box: Box, context: Context) -> Drawn:
        seen.append(context.bleed)
        night = TONES["night"]
        behind = (rectangle("Floor", context.bleed, fill(night.background)),)
        return Drawn([], 0, behind, title=night.title, foot=night, page=night)

    monkeypatch.setattr("md2pdfLib.presentation.pptx.components.component", lambda kind: draw_floor)
    return seen


def test_a_lone_component_may_paint_the_whole_slide(tmp_path: Path, floor: list[Box]):
    deck = write_deck(tmp_path / "d.pptx", content("Title", Spec("band")))
    draw_slides(deck)
    xml = slide_xml(deck)
    assert floor == [SLIDE]
    assert xml.index('name="Floor"') < xml.index('type="title"'), "it lies under the title"
    white = fill(TONES["night"].title)
    title = xml[xml.index('type="title"') :]
    assert white in title[: title.index("</p:sp>")]
    assert white in xml[xml.index('name="Brand Slide Number"') :]


def test_neighbours_share_the_slides_edges(context: MakeContext, floor: list[Box]):
    draw_stack([Spec("band", attrs={"height": "1"}), Spec("band")], BOX, context())
    first, second = floor
    assert (first.y, second.bottom) == (0, SLIDE.bottom)
    assert first.x == second.x == 0 and first.right == second.right == SLIDE.right


def test_every_component_with_a_module_has_a_sample():
    """So the tone test above covers a new component from its first day."""
    assert set(_drawable()) == set(SAMPLES), "add the component to SAMPLES"


def test_the_example_in_the_docs_draws_what_it_says(context: MakeContext):
    """The docs teach the interface with a component; it must keep working."""
    page = Path(__file__).resolve().parents[1] / "docs" / "deck-components.md"
    example = re.search(r"```python\n(.*?)```", page.read_text("utf-8"), re.S)
    assert example
    names: dict = {"__name__": "example"}
    for module in ("content", "context", "drawing", "geometry", "tones", "typeset"):
        names |= vars(importlib.import_module(f"md2pdfLib.presentation.pptx.{module}"))
    exec(compile(example.group(1), str(page), "exec"), names)
    word = Spec("badge", blocks=source("Hello").blocks)
    drawn = names["draw"](word, BOX, context())
    assert "Hello" in drawn.shapes[0] and 'name="Badge"' in drawn.shapes[0]
    assert drawn.cy == boxes(drawn.shapes[0])[0].cy
