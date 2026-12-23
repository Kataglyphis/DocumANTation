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

from md2pdfLib.presentation.pptx.area import RATIO_MAX, RATIO_MIN, best_grid
from md2pdfLib.presentation.pptx.components import draw
from md2pdfLib.presentation.pptx.content import Bullets, Item, Run, Spec
from md2pdfLib.presentation.pptx.drawing import ComponentError
from md2pdfLib.presentation.pptx.geometry import SLIDE, Box
from md2pdfLib.presentation.pptx.tones import TONES, fill
from md2pdfLib.presentation.pptx.typeset import Style, measure

AREA = SAMPLES["area"]
TITLE = "The fast memory is small, but very close"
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


def _letters(text: str, shape: str) -> Box:
    """A band through the letters of a text, no wider than its first line."""
    size, box = int(re.findall(r'<a:rPr[^>]* sz="(\d+)"', shape)[0]), boxes(shape)[0]
    cx = min(measure(text, Style(size, "", bold='b="1"' in shape)), round(box.cx * 0.9))
    return box.share(0, 0.35, 1, 0.3)._replace(cx=round(cx * 0.95))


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
    xml = slide_xml(draw_deck(tmp_path, content(TITLE, AREA, foot, tone="deep")))
    lines = _lines(xml)
    shapes = re.findall(r"<p:sp>.*?</p:sp>", xml, re.S)
    texts = {re.sub("<[^>]*>", "", shape): shape for shape in shapes if "<a:t>" in shape}
    assert len(texts) == 9
    for text, shape in texts.items():
        assert not [line for line in lines if _crosses(line, _letters(text, shape))], text


def test_the_grid_lies_under_the_title_and_the_field_over_the_grid(tmp_path: Path):
    xml = slide_xml(draw_deck(tmp_path, content(TITLE, AREA, tone="deep")))
    assert xml.index('name="Grid"') < xml.index(TITLE) < xml.index('name="One field"')
    assert "The slide as 800 equal fields. 2.4 GB my model. One field: 3 MB fast memory." in xml


@pytest.mark.parametrize("tone", TONES)
def test_the_amounts_are_readable_on_every_tone(tone: str, context: MakeContext):
    slide = TONES[tone]
    drawn = "".join(draw(AREA, BODY, context(tone)).shapes)
    small = named(drawn, "Amount 3 MB")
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


BIG, SMALL = item("2 GB", "all"), item("3 MB", "part", "key")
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
        ((Bullets((BIG, item("3 " * 9, "", "key"))),), {"ratio": "800"}, "is too long"),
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
