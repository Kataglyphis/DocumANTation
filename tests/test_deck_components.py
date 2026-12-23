"""The deck components: what they draw, and what they refuse instead of drawing it wrong."""

from __future__ import annotations

import importlib
import re
from pathlib import Path

import pytest
from deck_samples import OWN_GROUND, SAMPLES
from pptx_deck import (
    BODY,
    MakeContext,
    boxes,
    content,
    contrast,
    draw_deck,
    item,
    listed,
    named,
    slide_xml,
    source,
    table,
)

from md2pdfLib.presentation.pptx import registry
from md2pdfLib.presentation.pptx.components import (
    MARKER_NAME,
    STACK_GAP,
    STACK_GAP_MAX,
    STACK_GAP_MIN,
    draw,
    draw_stack,
)
from md2pdfLib.presentation.pptx.content import Bullets, Image, Item, Prose, Run, Spec
from md2pdfLib.presentation.pptx.context import Context
from md2pdfLib.presentation.pptx.drawing import ComponentError, Drawn, rectangle
from md2pdfLib.presentation.pptx.geometry import (
    CONTENT_BOTTOM,
    FOOT_BASELINE,
    LEFT,
    RIGHT,
    SLIDE,
    Box,
    across,
    down,
    points,
)
from md2pdfLib.presentation.pptx.points import COLUMN_GAP, LINE_MAX, PANEL_PADDING
from md2pdfLib.presentation.pptx.tones import TONES, fill
from md2pdfLib.presentation.pptx.typeset import head_style, measure

BOX = BODY
CHART = SAMPLES["chart"]


def _sizes(shapes: list[str]) -> set[int]:
    return {int(size) for size in re.findall(r'<a:rPr[^>]* sz="(\d+)"', "".join(shapes))}


# Every component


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
        (listed("points", item("A", "", "loud")), "'A' does not know .loud; it takes .lead"),
        (listed("cards", item("A", "", "loud")), "'A' does not know .loud"),
        (listed("cards", item("A", "", colour="red")), "'A' does not know colour"),
        (listed("cards", item("A", "", "dark", "accent")), "takes one mark, not .dark .accent"),
        (listed("flow", item("A", "", "dark"), item("B")), "'A' does not know .dark"),
        (listed("stats", item("4", "cores", "dark")), "'4 cores' does not know .dark"),
        (listed("points", Item((Run("A "), Run("b", marks=("key",), span=1)))), "know .key"),
        (listed("points", Item((Run("A"),), (Image("a.png"),))), "'A' holds a picture"),
        (table("table", ["A", "B"], ["x", "y"], widths="1,2,3"), "does not name 2 columns"),
        (Spec("source", blocks=(Prose((Run("x", marks=("dim",), span=1),)),)), "know .dim"),
        (source("word " * 80), "needs more than 2 lines"),
        (listed("cards", item("A", "", span="3"), columns="2"), "spans 3 of 2 columns"),
        (listed("cards", item("Long", "word " * 1800)), "does not fit"),
        (listed("stats", item("far too many words for one line " * 3), columns="4"), "long"),
        (table("cards", ["A"], ["b"]), "holds only a list, not a table"),
        (listed("table", item("A")), "holds only a table, not a list"),
        (listed("points", item("A"), columns="none"), "columns=none is no number"),
        (listed("points", item("A"), columns="1.9"), "columns=1.9 must be a whole number"),
        (listed("cards", item("A", "", span="1.5")), "span=1.5 must be a whole number"),
        (listed("points", item("word " * 90, "", "lead"), item("A")), "does not fit at 24 pt"),
        (listed("stats", *(item(str(n), "word " * 9) for n in range(24))), "fit at 11 pt"),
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


def test_a_head_stays_on_one_line_when_the_other_columns_have_room(context: MakeContext):
    def places(*heads: str, text: str = "word " * 16) -> list[Box]:
        cells = [item(heads[0], "a few words"), *(item(head, text) for head in heads[1:])]
        drawn = draw(listed("points", *cells, columns="3"), BOX, context()).shapes[0]
        return [boxes(named(drawn, head))[0] for head in heads]

    long = "No change without a yes"
    head = measure([Run(long, bold=True)], head_style(TONES["white"]))
    wide, second, third = places(long, "Two", "Six")
    assert head <= wide.cx < head + points(3) and wide.right < second.x < second.right < third.x
    assert second.cx == pytest.approx(third.cx, abs=2), "the others share the rest as before"
    assert wide.cx > places("One", "Two", "Six")[0].cx, "a short head changes nothing"
    last = places(f"{long} and so on", f"{long} at any time", "Two short words")[-1]
    needed = measure([Run("Two short words", bold=True)], head_style(TONES["white"]))
    assert last.cx > needed, "without room for all heads the columns stay as they were"


def test_a_lead_with_many_long_points_moves_above_them(context: MakeContext):
    others = [item(f"Point {n}", "one more sentence of a usual length " * 3) for n in range(5)]
    drawn = draw(listed("points", item("Lead", "", "lead"), *others), BOX, context())
    lead, rest = boxes(drawn.shapes[0])[0], boxes("".join(drawn.shapes[1:]))
    assert all(lead.bottom < box.y for box in rest)


def test_points_never_shrink_and_cards_say_when_they_do(context: MakeContext):
    long = [item(f"H{n}", "some text " * 22) for n in range(6)]
    with pytest.raises(ComponentError, match="does not fit at 14 pt"):
        draw(listed("points", *long), BOX, context())
    cards = draw(listed("cards", *long), BOX, context())
    assert 1100 <= min(_sizes(cards.shapes)) < 1400 and cards.notes, "cards say so when they do"


def test_two_columns_leave_no_hole_between_them(context: MakeContext):
    pair = item("A", "a sentence of some length " * 3), item("B", "short")
    drawn = draw(listed("points", *pair), BOX, context()).shapes[0]
    _, first, second = boxes(drawn)
    assert second.x <= across(0.4975) + 1
    assert first.right <= BOX.x + LINE_MAX * 1.02


def test_a_dark_card_keeps_its_panel_inside_its_column(context: MakeContext):
    four = item("A", "text on a panel", "dark"), *(item(name, "text beside it") for name in "BCD")
    drawn = draw(listed("cards", *four), BOX, context()).shapes[0]
    panel, inside = boxes(named(drawn, "Panel A"))[0], boxes(named(drawn, "A"))[0]
    beside = boxes(named(drawn, "B"))[0]
    assert panel.x == BOX.x and panel.right <= beside.x - COLUMN_GAP + 1
    assert (inside.x, inside.y) == (panel.x + PANEL_PADDING, panel.y + PANEL_PADDING)
    assert panel.bottom == inside.bottom + PANEL_PADDING
    assert beside.y == inside.y, "all heads of a row stand on one line"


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


def test_a_head_with_markup_characters_stays_well_formed(tmp_path: Path):
    deck = draw_deck(tmp_path, content("S", listed("cards", item('R&D <"x">', "a < b & c"))))
    assert "R&amp;D" in slide_xml(deck)


# Numbers and flows


def test_every_number_of_one_component_has_one_size(context: MakeContext):
    numbers = item("9"), item("23 of 26", "right"), item("4 ms", "each")
    [drawn] = draw(listed("stats", *numbers), BOX, context()).shapes
    [size] = _sizes([named(drawn, f"Number {name}") for name in ("9", "23 of 26", "4 ms")])
    assert _sizes([named(drawn, "Unit 4 ms")]) == {size // 2}, "the unit is quieter"


def test_a_flow_has_one_station_per_step_on_its_line(context: MakeContext):
    steps = item("A"), item("B", "", "accent"), item("C")
    shapes = draw(listed("flow", *steps), BOX, context()).shapes
    track, *stations = (boxes(shape)[0] for shape in shapes[:4])
    assert all('name="Station"' in shape for shape in shapes[1:4])
    assert all(abs(each.y + each.cy // 2 - track.y) <= 1 for each in stations)
    assert stations[1].cx > stations[0].cx
    assert fill(TONES["white"].key) in shapes[2] and fill(TONES["white"].key) not in shapes[1]


def test_only_the_step_that_matters_now_has_the_key_colour(context: MakeContext):
    tone = TONES["night"]
    shapes = draw(SAMPLES["flow"], BOX, context("night")).shapes
    stations = [shape for shape in shapes if 'name="Station"' in shape]
    assert [fill(tone.key) in shape for shape in stations] == [False, True]


def test_small_text_leaves_a_note_for_the_author(tmp_path: Path, capsys: pytest.CaptureFixture):
    small = listed("cards", *(item(f"H{n}", "some text " * 22) for n in range(6)))
    draw_deck(tmp_path, content("Small", small), content("Large", SAMPLES["stats"]))
    notes = capsys.readouterr().err.splitlines()
    assert len(notes) == 1 and re.match(r"Note: slide 'Small': text at 1[1-3](\.5)? pt", notes[0])


# Several components on a slide


def test_components_fill_the_slide_between_the_title_and_the_foot(tmp_path: Path):
    specs = SAMPLES["stats"], SAMPLES["row"], source("Source: here")
    xml = slide_xml(draw_deck(tmp_path, content("Title", *specs)))
    assert MARKER_NAME not in xml
    title, *drawn, foot, _ = boxes(xml)
    assert min(box.y for box in drawn) > title.y
    assert max(box.bottom for box in drawn) <= min(CONTENT_BOTTOM, foot.y)
    assert max(box.right for box in drawn) <= RIGHT + 1
    assert foot.y < FOOT_BASELINE < foot.bottom


def _chart(**attrs: str) -> Spec:
    return table("chart", ["", "a"], ["x", "1"], ["y", "2"], ["z", "3"], **attrs)


def test_height_weights_split_the_slide(context: MakeContext):
    drawn = draw_stack([_chart(height="1"), _chart(height="3")], BOX, context())
    first, second = (boxes(shape)[0] for shape in drawn.shapes)
    assert second.cy == pytest.approx(3 * first.cy, abs=3)
    assert second.y - first.bottom == pytest.approx(STACK_GAP, abs=2)


def test_the_gaps_of_a_stack_take_the_room_that_nothing_needs(context: MakeContext):
    text = listed("cards", item("A", "text"))
    drawn = draw_stack([text, text], BOX, context())
    first, second = (boxes(shape)[0] for shape in drawn.shapes)
    assert second.y - first.bottom == pytest.approx(STACK_GAP_MAX, abs=2)


def test_a_full_stack_comes_closer_together_before_it_fails(context: MakeContext):
    text = listed("cards", item("A", "text"))
    cy = draw(text, BOX, context()).cy
    assert _sizes(draw(text, BOX, context()).shapes) == {1600, 1400}
    tight = BOX._replace(cy=2 * cy + STACK_GAP_MIN + down(0.005))
    shapes = draw_stack([text] * 2, tight, context()).shapes
    first, second = (boxes(shape)[0] for shape in shapes)
    assert _sizes(shapes) == {1600, 1400}, "the gap shrinks before the text"
    assert STACK_GAP_MIN - 1 <= second.y - first.bottom < STACK_GAP
    with pytest.raises(ComponentError):
        draw_stack([text] * 3, tight, context())


def test_a_stack_that_is_drawn_twice_stores_its_chart_once(context: MakeContext):
    charted = context()
    draw_stack([listed("cards", item("A")), _chart(height="0.3")], BOX, charted)
    assert [name for name in charted.parts.added if name.endswith(".xlsx")] == [
        "ppt/embeddings/chart1.xlsx"
    ]


def test_a_height_below_one_is_a_share_of_the_slide(context: MakeContext):
    chart = _chart(height="0.3")
    drawn = draw_stack([chart, SAMPLES["points"]], BOX, context())
    assert boxes(drawn.shapes[0])[0].cy == down(0.3)
    with pytest.raises(ComponentError, match="add up to more"):
        draw_stack([chart, chart, chart], BOX, context())


def test_neighbours_with_and_without_a_title_start_their_figures_at_one_height(
    context: MakeContext,
):
    row = Spec("row", blocks=(_chart(title="A title"), _chart(), _chart(title="A long one " * 6)))
    shapes = draw(row, BOX, context()).shapes
    frames = [boxes(shape)[0] for shape in shapes if "graphicFrame" in shape]
    assert len({frame.y for frame in frames}) == 1 and frames[0].y > BOX.y


def test_the_slides_own_text_stands_above_its_components(tmp_path: Path):
    slide = content("Title", listed("cards", item("A")), lead="First a sentence.")
    _, lead, cards, _ = boxes(slide_xml(draw_deck(tmp_path, slide)))
    assert lead.x == LEFT
    assert lead.bottom < cards.y


def test_an_error_names_the_slide(tmp_path: Path):
    broken = listed("cards", item("A"), columns="none")
    with pytest.raises(ComponentError, match="slide 'Slide 2': ::: cards: "):
        draw_deck(tmp_path, content("Slide 1"), content("Slide 2", broken))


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

    monkeypatch.setattr(
        "md2pdfLib.presentation.pptx.components.component",
        lambda kind: draw_floor if kind == "band" else registry.component(kind),
    )
    return seen


def test_a_lone_component_may_paint_the_whole_slide(tmp_path: Path, floor: list[Box]):
    xml = slide_xml(draw_deck(tmp_path, content("Title", Spec("band"), source("Here"))))
    assert floor == [SLIDE]
    assert xml.index('name="Floor"') < xml.index('type="title"'), "it lies under the title"
    white = fill(TONES["night"].title)
    title = xml[xml.index('type="title"') :]
    assert white in title[: title.index("</p:sp>")]
    assert white in xml[xml.index('name="Brand Slide Number"') :]
    foot = contrast(named(xml, "Source"), TONES["night"].background)
    assert foot >= 4.5, "the source line takes the tone of what lies under it"


def test_neighbours_share_the_slides_edges(context: MakeContext, floor: list[Box]):
    draw_stack([Spec("band", attrs={"height": "1"}), Spec("band")], BOX, context())
    first, second = floor
    assert (first.y, second.bottom) == (0, SLIDE.bottom)
    assert first.x == second.x == 0 and first.right == second.right == SLIDE.right


def test_neighbours_in_a_row_paint_no_further_than_their_column(
    context: MakeContext, floor: list[Box]
):
    draw(Spec("row", blocks=(Spec("band"), Spec("band"))), BOX, context())
    left, right = floor
    assert (left.x, right.right) == (0, SLIDE.right)
    assert left.right == right.x and BOX.x < left.right < BOX.right


def test_every_component_with_a_module_has_a_sample():
    """So the tone test above covers a new component from its first day."""
    assert set(_drawable()) == set(SAMPLES), "add a file to tests/deck_samples"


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
