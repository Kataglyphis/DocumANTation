"""The deck components: what they draw, and what they refuse instead of drawing it wrong."""

from __future__ import annotations

import io
import json
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree
from xml.sax.saxutils import escape

import pytest

from md2pdfLib.presentation.pptx.cards import ARROW_CX, BODY_MIN, draw_cards, draw_flow
from md2pdfLib.presentation.pptx.charts import BarChart, gap_width, parse_chart, workbook
from md2pdfLib.presentation.pptx.components import MARKER_NAME, render_components
from md2pdfLib.presentation.pptx.drawing import Box, ComponentError, positive, wrapped_lines
from md2pdfLib.presentation.pptx.make_reference import FOOTLINE_Y
from md2pdfLib.presentation.pptx.pptx_common import undeclared_parts
from md2pdfLib.presentation.pptx.tables import column_widths, draw_table

BOX = Box(457200, 1200151, 8229600, 3394472)
OFFSET = re.compile(r'<a:off x="(-?\d+)" y="(-?\d+)"/><a:ext cx="(\d+)" cy="(\d+)"/>')

NAMESPACES = " ".join(
    f'xmlns:{prefix}="http://schemas.openxmlformats.org/{path}/2006/{name}"'
    for prefix, path, name in (
        ("a", "drawingml", "main"),
        ("p", "presentationml", "main"),
        ("r", "officeDocument", "relationships"),
    )
)
LAYOUT = (
    f'<p:sldLayout {NAMESPACES}><p:cSld name="Title and Content"><p:spTree><p:sp><p:nvSpPr>'
    '<p:cNvPr id="3" name="Content 2"/><p:cNvSpPr/><p:nvPr><p:ph idx="1"/></p:nvPr></p:nvSpPr>'
    f'<p:spPr><a:xfrm><a:off x="{BOX.x}" y="{BOX.y}"/><a:ext cx="{BOX.cx}" cy="{BOX.cy}"/>'
    "</a:xfrm></p:spPr></p:sp></p:spTree></p:cSld></p:sldLayout>"
)
TYPES = (
    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
    '<Default Extension="xml" ContentType="application/xml"/>'
    '<Default Extension="rels" ContentType="r"/></Types>'
)


def _item(head: str, text: str = "", **extra: str) -> dict:
    return {"head": head, "body": [{"text": text}] if text else [], **extra}


def _list(kind: str, *items: dict, **attrs: str) -> dict:
    return {"kind": kind, "items": list(items), "attrs": attrs}


def _table(kind: str, header: list[str], *rows: list[str], **attrs: str) -> dict:
    return {"kind": kind, "header": header, "rows": list(rows), "attrs": attrs}


CHART = _table("chart", ["Board", "Time"], ["A", "120"], ["B", "75.5"], unit="ms", highlight="B")


def _marker(spec: dict) -> str:
    descr = escape(json.dumps(spec), {'"': "&quot;"})
    return (
        f'<p:sp><p:nvSpPr><p:cNvPr id="9700" name="{MARKER_NAME}" descr="{descr}"/>'
        "<p:cNvSpPr/><p:nvPr/></p:nvSpPr><p:spPr/></p:sp>"
    )


def _placeholder(kind: str, text: str) -> str:
    return (
        f'<p:sp><p:nvSpPr><p:cNvPr id="2" name="x"/><p:cNvSpPr/><p:nvPr><p:ph {kind}/></p:nvPr>'
        "</p:nvSpPr><p:spPr/><p:txBody><a:bodyPr/><a:lstStyle/><a:p><a:r><a:rPr/>"
        f"<a:t>{text}</a:t></a:r></a:p></p:txBody></p:sp>"
    )


def _deck(path: Path, *slides: list[dict], lead: str = "") -> Path:
    """A deck with one slide per list of component specs, titled ``Slide n``."""
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("[Content_Types].xml", TYPES)
        z.writestr("ppt/slideLayouts/slideLayout2.xml", LAYOUT)
        for number, specs in enumerate(slides, 1):
            body = _placeholder('type="title"', f"Slide {number}")
            body += _placeholder('idx="1"', lead) if lead else ""
            body += "".join(map(_marker, specs))
            z.writestr(
                f"ppt/slides/slide{number}.xml",
                f"<p:sld {NAMESPACES}><p:cSld><p:spTree>{body}</p:spTree></p:cSld></p:sld>",
            )
            z.writestr(
                f"ppt/slides/_rels/slide{number}.xml.rels",
                '<Relationships><Relationship Id="rId1" Type="x" '
                'Target="../slideLayouts/slideLayout2.xml"/></Relationships>',
            )
    return path


def _slide(deck: Path, number: int = 1) -> str:
    """One slide's XML, which must parse."""
    with zipfile.ZipFile(deck) as z:
        xml = z.read(f"ppt/slides/slide{number}.xml").decode()
    ElementTree.fromstring(xml)
    return xml


def _boxes(xml: str) -> list[Box]:
    return [Box(*map(int, match)) for match in OFFSET.findall(xml)]


# Text fitting


def test_a_word_wider_than_its_box_never_counts_as_fitting():
    assert wrapped_lines("Donaudampfschifffahrt", 1200, 400000) is None


def test_a_non_breaking_space_keeps_a_number_with_its_unit():
    width = 900000
    assert wrapped_lines("up to 32 GB", 1200, width) == 1
    assert wrapped_lines("runs up to 32 GB", 1200, width) == 2
    assert wrapped_lines("runs\u00a0up\u00a0to\u00a032\u00a0GB", 1200, width) is None


@pytest.mark.parametrize("raw", ["zero", "0", "-1"])
def test_an_attribute_no_layout_can_use_is_named(raw: str):
    with pytest.raises(ComponentError, match=f"columns={raw}"):
        positive({"columns": raw}, "columns")


# Cards, numbers and flows


def test_cards_share_one_grid_and_stay_in_their_box():
    spec = _list("cards", _item("Wide", span="2"), _item("B"), _item("C"), columns="3")
    group, wide, second, third = _boxes(draw_cards(spec, BOX).shapes[0])
    assert group.cx == BOX.cx
    assert wide.y == second.y < third.y
    assert wide.cx > 2 * second.cx
    assert wide.x == third.x == BOX.x
    assert abs(second.x + second.cx - (BOX.x + BOX.cx)) <= 1


def test_the_theme_not_the_component_decides_the_colours():
    drawn = draw_cards(_list("cards", _item("A", "text"), _item("B", tone="dark")), BOX)
    assert "srgbClr" not in drawn.shapes[0]


def test_every_number_of_one_component_has_one_size():
    spec = _list("stats", _item("4", "issued"), _item("2 × 64 KB", "of cache"))
    sizes = set(re.findall(r'sz="(\d{4})" b="1"', draw_cards(spec, BOX).shapes[0]))
    assert len(sizes) == 1


def test_a_flow_puts_an_arrow_between_steps_only():
    drawn = draw_flow(_list("flow", _item("A"), _item("B"), _item("C")), BOX)
    assert drawn.shapes[0].count('prst="rightArrow"') == 2
    _, first, second, _, arrow, _ = _boxes(drawn.shapes[0])
    assert first.x + first.cx < arrow.x
    assert arrow.x + ARROW_CX < second.x


def test_a_head_with_markup_characters_stays_well_formed(tmp_path: Path):
    deck = _deck(tmp_path / "d.pptx", [_list("cards", _item('R&D <"x">', "a < b & c"))])
    render_components(deck)
    assert "R&amp;D" in _slide(deck)


@pytest.mark.parametrize(
    ("spec", "message"),
    [
        (_list("cards", _item("A", tone="loud")), "unknown tone .loud"),
        (_list("cards", _item("A", span="3"), columns="2"), "spans 3 of 2 columns"),
        (_list("cards", _item("Long", "word " * 900)), "does not fit"),
        (_list("stats", _item("a number of far too many words for one line"), columns="4"), "long"),
    ],
)
def test_cards_refuse_what_would_look_broken(spec: dict, message: str):
    with pytest.raises(ComponentError, match=message):
        draw_cards(spec, BOX)


@pytest.mark.parametrize("count", [1, 7])
def test_a_flow_has_a_readable_number_of_steps(count: int):
    with pytest.raises(ComponentError, match="2 to 6 steps"):
        draw_flow(_list("flow", *(_item(str(i)) for i in range(count))), BOX)


def test_no_card_text_goes_below_the_floor():
    drawn = draw_cards(_list("cards", *(_item(f"H{i}", "some text " * 14) for i in range(8))), BOX)
    assert min(map(int, re.findall(r'sz="(\d+)"', drawn.shapes[0]))) >= BODY_MIN


# Tables


def test_a_table_is_native_and_reports_its_height():
    spec = _table("table", ["", "X"], ["Row", "1"], ["", ""], widths="1,3")
    drawn = draw_table(spec, BOX)
    heights = [int(h) for h in re.findall(r'<a:tr h="(\d+)"', drawn.shapes[0])]
    widths = [int(w) for w in re.findall(r'<a:gridCol w="(\d+)"', drawn.shapes[0])]
    assert sum(heights) == drawn.cy <= BOX.cy
    assert widths[1] == pytest.approx(3 * widths[0], abs=3)
    assert "srgbClr" not in drawn.shapes[0]


def test_rows_of_equal_text_are_equally_high():
    rows = [["name", "Columns the card takes"], ["other", "Columns of the grid now"]]
    drawn = draw_table(_table("table", ["A", "B"], *rows), BOX)
    assert len(set(re.findall(r'<a:tr h="(\d+)"', drawn.shapes[0]))) == 1


def test_a_table_that_cannot_fit_is_refused():
    with pytest.raises(ComponentError, match="does not fit"):
        draw_table(_table("table", ["A", "B"], *([["x", "y"]] * 40)), BOX)
    with pytest.raises(ComponentError, match="does not name 2 columns"):
        column_widths(_table("table", ["A", "B"], ["x", "y"], widths="1,2,3"), BOX.cx)


# Charts


@pytest.mark.parametrize(
    ("spec", "message"),
    [
        (_table("chart", ["", "a", "b", "c"], ["x", "1", "2", "3"]), "1 or 2 series"),
        (_table("chart", ["", "a"], ["x", "12 ms"]), "put the unit in unit="),
        (_table("chart", ["", "a"], ["x", "1"], highlight="y"), "names no row"),
        (_table("chart", ["", "a", "b"], ["x", "1", "2"], highlight="x"), "one series"),
    ],
)
def test_a_chart_refuses_what_it_could_not_show_truthfully(spec: dict, message: str):
    with pytest.raises(ComponentError, match=message):
        parse_chart(spec)


def test_a_gap_in_the_table_stays_a_gap():
    chart = parse_chart(_table("chart", ["", "a"], ["x", "1,250"], ["y", "–"]))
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
    deck = _deck(tmp_path / "d.pptx", [CHART], [CHART, CHART])
    assert render_components(deck) == 2
    assert undeclared_parts(deck) == set()
    with zipfile.ZipFile(deck) as z:
        names = z.namelist()
        types = z.read("[Content_Types].xml").decode()
        rels = [z.read(f"ppt/slides/_rels/slide{n}.xml.rels").decode() for n in (1, 2)]
        for n in (1, 2, 3):
            ElementTree.fromstring(z.read(f"ppt/charts/chart{n}.xml"))
    assert len(names) == len(set(names))
    assert types.count('Extension="xlsx"') == 1
    for n in (1, 2, 3):
        assert f'PartName="/ppt/charts/chart{n}.xml"' in types
        assert f"ppt/embeddings/chart{n}.xlsx" in names
    assert [rel.count("rIdBrandChart") for rel in rels] == [1, 2]
    assert 'r:id="rIdBrandChart1"' in _slide(deck, 1)


# The slide


def test_components_fill_the_slide_between_the_title_and_the_footline(tmp_path: Path):
    specs = [
        _list("stats", _item("1", "a"), _item("2", "b")),
        {"kind": "row", "attrs": {}, "children": [CHART, _list("cards", _item("A", "text"))]},
        {"kind": "source", "attrs": {}, "body": [{"text": "Source: here"}]},
    ]
    deck = _deck(tmp_path / "d.pptx", specs)
    render_components(deck)
    xml = _slide(deck)
    assert MARKER_NAME not in xml
    boxes = _boxes(xml)
    assert min(b.y for b in boxes) >= BOX.y
    assert max(b.y + b.cy for b in boxes) < FOOTLINE_Y
    assert max(b.x + b.cx for b in boxes) <= BOX.x + BOX.cx
    source = boxes[-1]
    assert all(b.y + b.cy < source.y for b in boxes[:-1])


def test_height_weights_split_the_slide(tmp_path: Path):
    low, high = ({**CHART, "attrs": {**CHART["attrs"], "height": h}} for h in ("1", "3"))
    deck = _deck(tmp_path / "d.pptx", [low, high])
    render_components(deck)
    first, second = _boxes(_slide(deck))
    assert second.cy == pytest.approx(3 * first.cy, abs=3)
    assert first.y + first.cy < second.y


def test_the_slides_own_text_stands_above_its_components(tmp_path: Path):
    deck = _deck(tmp_path / "d.pptx", [_list("cards", _item("A"))], lead="First a sentence.")
    render_components(deck)
    lead, cards, _ = _boxes(_slide(deck))
    assert lead.y == BOX.y
    assert lead.y + lead.cy < cards.y


def test_a_slide_without_components_is_untouched(tmp_path: Path):
    deck = _deck(tmp_path / "d.pptx", [], lead="Only text.")
    before = _slide(deck)
    assert render_components(deck) == 0
    assert _slide(deck) == before


@pytest.mark.parametrize(
    "spec",
    [
        {"kind": "row", "attrs": {}, "children": [CHART]},
        {"kind": "pie", "attrs": {}},
        _list("cards", _item("A"), columns="none"),
    ],
)
def test_an_error_names_the_slide(spec: dict, tmp_path: Path):
    deck = _deck(tmp_path / "d.pptx", [_list("cards", _item("fine"))], [spec])
    with pytest.raises(ComponentError, match="slide 'Slide 2': "):
        render_components(deck)
