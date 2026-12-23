"""``::: area``: the slide is cut into exactly as many fields as the author says."""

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

from md2pdfLib.presentation.pptx.area import KEPT_MIN, RATIO_MAX, RATIO_MIN, best_grid
from md2pdfLib.presentation.pptx.components import draw
from md2pdfLib.presentation.pptx.content import Bullets, Item, Run, Spec
from md2pdfLib.presentation.pptx.drawing import ComponentError
from md2pdfLib.presentation.pptx.geometry import (
    FOOT_BASELINE,
    RIGHT,
    SLIDE,
    Box,
    points,
)
from md2pdfLib.presentation.pptx.tones import TONES, fill
from md2pdfLib.presentation.pptx.typeset import NATURAL_PITCH, Style, measure, wrap

AREA = SAMPLES["area"]
TITLE = "The fast memory is small, but very close"
WORDS = "a text of many words that needs more than one line of its narrow place"
LONG = Spec(
    "area",
    attrs={"ratio": "800"},
    blocks=(
        Bullets((item("2.4 GB", f"{WORDS}, {WORDS}"), item("3 MB", WORDS, "key"))),
        listed("points", *(item(name, WORDS) for name in ("One", "Two", "Three"))),
    ),
)
Line = tuple[tuple[float, float], tuple[float, float]]


def _lines(xml: str) -> list[Line]:
    """Both ends of every line of the grid, in EMU."""
    grid = named(xml, "Grid")
    [(cx, cy)] = [map(int, found) for found in re.findall(r'<a:path w="(\d+)" h="(\d+)"', grid)]
    at = [
        (int(x) / cx * SLIDE.cx, int(y) / cy * SLIDE.cy)
        for x, y in re.findall(r'<a:pt x="(\d+)" y="(\d+)"', grid)
    ]
    return list(zip(at[::2], at[1::2], strict=True))


def _letters(text: str, shape: str) -> list[Box]:
    """A band through the letters of every line of a text."""
    size, box = int(re.findall(r'<a:rPr[^>]* sz="(\d+)"', shape)[0]), boxes(shape)[0]
    [percent, *_] = [*re.findall(r'<a:spcPct val="(\d+)"', shape), "100000"]
    pitch = round(int(percent) / 1e5 * NATURAL_PITCH * points(size / 100))
    style = Style(size, "", bold='b="1"' in shape)
    wrapped = (
        wrap([Run(text, bold=style.bold)], style, box.cx) if 'wrap="square"' in shape else None
    )
    return [
        Box(box.x, box.y + n * pitch + pitch // 3, round(cx * 0.95), pitch // 3)
        for n, cx in enumerate(wrapped or [measure(text, style)])
    ]


def _crosses(line: Line, box: Box) -> bool:
    (x1, y1), (x2, y2) = line
    return x1 < box.right and x2 > box.x and y1 < box.bottom and y2 > box.y


def test_the_slide_has_exactly_the_fields_of_the_ratio(tmp_path: Path):
    xml = slide_xml(draw_deck(tmp_path, content(TITLE, AREA, tone="deep")))
    grid, field = best_grid(800), boxes(named(xml, "One field"))[0]
    assert grid == (40, 20)
    assert SLIDE.cx * SLIDE.cy / (field.cx * field.cy) == pytest.approx(800, rel=1e-3)
    assert field.x / field.cx == pytest.approx(round(field.x / field.cx), abs=0.01), "on the grid"
    assert field.y / field.cy == pytest.approx(round(field.y / field.cy), abs=0.01)
    inside = [line for line in _lines(xml) if line[0][0] == 0 or line[0][1] == 0]
    assert len(inside) == 39 + 19, "every line starts at the slide's edge"


def test_no_line_runs_through_a_text(tmp_path: Path):
    foot = source("Source: a list of places that is long enough for the grid " * 2)
    xml = slide_xml(draw_deck(tmp_path, content(TITLE, LONG, foot, tone="deep")))
    lines = _lines(xml)
    shapes = re.findall(r"<p:sp>.*?</p:sp>", xml, re.S)
    texts = [(re.sub("<[^>]*>", "", shape), shape) for shape in shapes if "<a:t>" in shape]
    bands = [band for text, shape in texts for band in _letters(text, shape)]
    assert len(texts) == 13, "title, 5 heads, 5 texts, source and page number"
    assert len(bands) >= 20
    page = Box(RIGHT - points(8), FOOT_BASELINE - points(8), points(8), points(8))
    for band in (*bands, page):
        assert not [line for line in lines if _crosses(line, band)], band


def test_the_grid_stays_in_one_piece_and_runs_between_the_lines_of_a_text(tmp_path: Path):
    xml = slide_xml(draw_deck(tmp_path, content(TITLE, LONG, tone="deep")))
    lines = _lines(xml)
    every = 39 * SLIDE.cy + 19 * SLIDE.cx
    assert sum(x2 - x1 + y2 - y1 for (x1, y1), (x2, y2) in lines) / every > KEPT_MIN
    boxed = [
        Box(int(x1), int(y1), int(x2 - x1), int(y2 - y1)).inset(-9) for (x1, y1), (x2, y2) in lines
    ]
    reached, waiting = boxed[:1], boxed[1:]
    for one in reached:
        reached += [other for other in waiting if one.meets(other)]
        waiting = [other for other in waiting if not one.meets(other)]
    assert not waiting, "no part of the grid stands alone"
    text = boxes(named(xml, "Text One"))[0]
    between = [y for (x1, y), (x2, end) in lines if y == end and x1 < text.x and x2 > text.x]
    assert len([y for y in between if text.y < y < text.bottom]) >= 3


def test_an_area_without_enough_of_its_grid_is_refused(tmp_path: Path):
    amounts = Bullets((item("5.95 GB", WORDS), item("3 MB", WORDS, "key")))
    crowded = replace(LONG, attrs={"ratio": "1984"}, blocks=(amounts, LONG.blocks[1]))
    slide = content(f"{TITLE} to the cores of the chip", crowded, source(WORDS * 2), tone="deep")
    with pytest.raises(ComponentError, match="hide more than half of the grid"):
        draw_deck(tmp_path, slide)


@pytest.mark.parametrize(
    ("large", "small", "message"),
    [("2.4 GB", "4 MB", "ratio=800, but 2.4 GB is 600 times 4 MB"), ("2.6 GB", "3 MB", "866.7")],
)
def test_the_amounts_must_say_the_same_as_the_ratio(
    large: str, small: str, message: str, context: MakeContext
):
    spec = listed("area", item(large, "all"), item(small, "part", "key"), ratio="800")
    with pytest.raises(ComponentError, match=message):
        draw(spec, BODY, context())


def test_amounts_that_cannot_be_compared_leave_a_note(context: MakeContext):
    for large in ("A model", "2400 W", "2.4 Gb"):
        spec = listed("area", item(large, "all"), item("3 MB", "part", "key"), ratio="800")
        [note] = draw(spec, BODY, context()).notes
        assert f"nothing shows that '3 MB' goes 800 times into '{large}'" in note
    close = listed("area", item("2.5 GB", "all"), item("3 MB", "part", "key"), ratio="800")
    assert not draw(close, BODY, context()).notes, "both amounts are rounded"


def test_the_alt_text_of_an_area_ends_each_sentence_once(context: MakeContext):
    amounts = item("2.4 GB", "my model."), item("3 MB", "fast memory", "key")
    figure = draw(listed("area", *amounts, ratio="800"), BODY, context()).shapes[-1]
    said = "2.4 GB my model. One field: 3 MB fast memory."
    assert f'descr="The slide as 800 equal fields. {said}"' in figure


def test_no_text_may_stand_over_the_grid(tmp_path: Path):
    slide = content(TITLE, AREA, lead="A sentence over the figure", tone="deep")
    with pytest.raises(ComponentError, match="no text may stand above it"):
        draw_deck(tmp_path, slide)


def test_a_large_digit_starts_where_the_text_under_it_does(context: MakeContext):
    drawn = draw(AREA, BODY, context()).shapes[0]
    for amount in ("2.4 GB", "3 MB"):
        shape, under = named(drawn, amount), boxes(named(drawn, f"Text {amount}"))[0]
        size = int(re.findall(r'sz="(\d+)"', shape)[0])
        # A digit has some free room at its left, which grows with its size.
        assert under.x - boxes(shape)[0].x == pytest.approx(points(size / 100 * 0.025), abs=2)


def test_the_grid_lies_under_the_title_and_the_field_over_the_grid(tmp_path: Path):
    xml = slide_xml(draw_deck(tmp_path, content(TITLE, AREA, tone="deep")))
    assert xml.index('name="Grid"') < xml.index(TITLE) < xml.index('name="One field"')
    assert "The slide as 800 equal fields. 2.4 GB my model. One field: 3 MB fast memory." in xml


@pytest.mark.parametrize("tone", TONES)
def test_the_amounts_are_readable_on_every_tone(tone: str, context: MakeContext):
    slide = TONES[tone]
    drawn = "".join(draw(AREA, BODY, context(tone)).shapes)
    small = named(drawn, "3 MB")
    [(size, color)] = re.findall(r'<a:rPr[^>]*sz="(\d+)"[^>]*><a:solidFill>(.*?)</a:sol', small)
    assert int(size) >= 4000 and contrast(color, slide.background) >= 3, "large text"
    assert (color in fill(slide.key)) == slide.dark or tone == "accent"
    for run in re.findall(
        r"<a:rPr[^>]*><a:solidFill>(.*?)</a:solidFill>", drawn.replace(small, "")
    ):
        assert contrast(run, slide.background) >= 4.5


def test_a_ratio_without_an_even_grid_names_the_nearest_one(context: MakeContext):
    with pytest.raises(ComponentError, match=r"797 fields make no even grid.*; ratio=(\d+)") as why:
        draw(replace(AREA, attrs={"ratio": "797"}), BODY, context())
    near = int(re.findall(r"ratio=(\d+)", str(why.value))[0])
    assert best_grid(near) and abs(near - 797) < 6


@pytest.mark.parametrize("ratio", [RATIO_MIN - 1, RATIO_MAX + 1])
def test_a_field_is_neither_huge_nor_invisible(ratio: int, context: MakeContext):
    with pytest.raises(ComponentError, match="holds 200 to 4000 fields; use ::: chart"):
        draw(replace(AREA, attrs={"ratio": str(ratio)}), BODY, context())


BIG, SMALL = item("2.4 GB", "all"), item("3 MB", "part", "key")
POINTS = listed("points", item("A"))


@pytest.mark.parametrize(
    ("blocks", "attrs", "message"),
    [
        ((Bullets((BIG, SMALL)),), {}, "needs ratio="),
        ((Bullets((BIG, BIG)),), {"ratio": "800"}, "needs two items"),
        ((Bullets((SMALL, SMALL)),), {"ratio": "800"}, "needs two items"),
        ((Bullets((BIG, SMALL)), POINTS, POINTS), {"ratio": "800"}, "holds one ::: points"),
        (
            (Bullets((BIG, SMALL)), table("chart", ["", "a"], ["x", "1"])),
            {"ratio": "800"},
            "holds one ::: points",
        ),
        ((Bullets((BIG, item("3 " * 9, "", "key"))),), {"ratio": "800"}, "does not fit its place"),
        ((Bullets((BIG, item("3", "x " * 300, "key"))),), {"ratio": "800"}, "is too long"),
        ((Bullets((item("2" * 30), SMALL)),), {"ratio": "800"}, "needs more room"),
        ((Bullets((Item((Run("2 GB"),)), SMALL)),), {"ratio": "800"}, "'2 GB' needs its amount"),
    ],
)
def test_an_area_refuses_what_is_not_two_amounts(
    blocks: tuple, attrs: dict[str, str], message: str, context: MakeContext
):
    with pytest.raises(ComponentError, match=message):
        draw(Spec("area", attrs=attrs, blocks=blocks), BODY, context())


def test_an_area_needs_the_slide_for_itself(context: MakeContext):
    with pytest.raises(ComponentError, match="needs the slide for itself"):
        draw(AREA, BODY, context().within(BODY))
