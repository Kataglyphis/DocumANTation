"""Charts and tables: the numbers a deck shows are the numbers its author wrote."""

from __future__ import annotations

import io
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree

import pytest
from deck_samples import SAMPLES
from pptx_deck import (
    BODY,
    MakeContext,
    boxes,
    content,
    contrast,
    draw_deck,
    named,
    part,
    slide_xml,
    source,
    table,
)

from md2pdfLib.presentation.pptx.charts import (
    CHART_NS,
    BarChart,
    Value,
    bar_paint,
    chart_xml,
    gap_width,
    parse_chart,
    quiet_paint,
    second_paint,
    sheet,
)
from md2pdfLib.presentation.pptx.components import draw
from md2pdfLib.presentation.pptx.content import Spec
from md2pdfLib.presentation.pptx.drawing import ComponentError
from md2pdfLib.presentation.pptx.geometry import LEFT
from md2pdfLib.presentation.pptx.pptx_common import undeclared_parts
from md2pdfLib.presentation.pptx.tones import MIST, TONES, fill

BOX = BODY
CHART = SAMPLES["chart"]
TWO = table("chart", ["", "X100", "A100"], ["Small", "4", "6"], ["Large", "9", "13"], unit="ms")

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
    with pytest.raises(ComponentError, match="the table 'A' does not fit"):
        draw(table("table", ["A", "B"], *([["x", "y"]] * 40)), BOX, context())


@pytest.mark.parametrize("tone", TONES)
def test_a_line_between_two_rows_belongs_to_both(tone: str, context: MakeContext):
    """LibreOffice shows the lower row's edge, so a line that only the upper row has is lost."""
    drawn = draw(table("table", ["A", "B"], ["1", "2"], ["3", "4"]), BOX, context(tone)).shapes[0]
    rows = re.findall(r"<a:tr\b.*?</a:tr>", drawn)
    ruled = [
        tuple(
            {
                fill(TONES[tone].line) in edge
                for edge in re.findall(rf"<a:{side}\b.*?</a:{side}>", row)
            }
            for side in ("lnT", "lnB")
        )
        for row in rows
    ]
    assert ruled == [({False}, {True}), ({True}, {True}), ({True}, {False})]


# Charts


@pytest.mark.parametrize(
    ("spec", "message"),
    [
        (table("chart", ["", "a", "b", "c"], ["x", "1", "2", "3"]), "1 or 2 series, not 3"),
        (table("chart", ["", "a"], ["x", "12 ms"]), "put the unit in unit="),
        (table("chart", ["", "a"], ["x", "1,2"]), "'1,2' is no number"),
        (table("chart", ["", "a"], ["x", "-3"]), "'-3' is negative"),
        (table("chart", ["", "a"], ["x", "\u22123"]), "is negative"),
        (table("chart", ["", "a"], ["x", "n/a"]), "the column 'a' holds no number"),
        (table("chart", ["", "a"], ["x", "1"], highlight="y"), "names no row"),
        (table("chart", ["", "a", "b"], ["x", "1", "2"], highlight="x"), "one series"),
    ],
)
def test_a_chart_refuses_what_it_could_not_show_truthfully(spec: Spec, message: str):
    with pytest.raises(ComponentError, match=message):
        parse_chart(spec)


def test_a_gap_in_the_table_stays_a_gap():
    chart = parse_chart(table("chart", ["", "a"], ["x", "1,250"], ["y", "\u2013"]))
    assert chart.series == (("a", (Value(1250.0, "1,250"), None)),)
    assert "y" not in chart.alt_text()


def test_the_alt_text_says_every_value():
    assert parse_chart(CHART).alt_text() == "Bar chart. Time. Time, A: 120 ms; Time, B: 75.5 ms."


@pytest.mark.parametrize(
    ("text", "code"),
    [("1234567", "0"), ("0.00012345", "0.00000000"), ("1,250.50", "#,##0.00"), ("46.70", "0.00")],
)
def test_a_value_is_shown_and_stored_exactly_as_it_was_written(text: str, code: str):
    chart = parse_chart(table("chart", ["", "a"], ["x", text]))
    xml = chart_xml(chart, BOX)
    assert f'formatCode="{code}"' in xml
    [stored] = re.findall(r"<c:numCache>.*?<c:v>([^<]+)</c:v>", xml)
    assert float(stored) == float(text.replace(",", ""))
    with zipfile.ZipFile(io.BytesIO(sheet(chart))) as z:
        assert f"<v>{stored}</v>" in z.read("xl/worksheets/sheet1.xml").decode()
    assert f"x: {text}" in chart.alt_text()


def test_every_label_keeps_the_decimals_of_its_own_number():
    chart = parse_chart(
        table("chart", ["", "a"], ["x", "7"], ["y", "46.70"], ["z", "9"], unit="ms")
    )
    labels = ElementTree.fromstring(chart_xml(chart, BOX)).find(f".//{{{CHART_NS}}}dLbls")
    assert labels is not None
    codes = [found.get("formatCode") for found in labels.iter(f"{{{CHART_NS}}}numFmt")]
    rows = [found.get("val") for found in labels.iter(f"{{{CHART_NS}}}idx")]
    assert (rows, codes) == (["1"], ['0.00" ms"', '0" ms"']), "the odd one, then all others"


@pytest.mark.parametrize("tone", TONES)
def test_the_text_of_a_chart_is_readable_on_every_tone(tone: str, context: MakeContext):
    charted = context(tone)
    draw(CHART, BOX, charted)
    xml = charted.parts.added["ppt/charts/chart1.xml"].decode()
    colors = re.findall(r"<a:defRPr[^>]*>(<a:solidFill>.*?</a:solidFill>)", xml)
    assert colors
    for color in colors:
        assert contrast(color, TONES[tone].background) >= 4.5


def test_a_unit_with_a_quote_stays_inside_its_format():
    xml = chart_xml(parse_chart(table("chart", ["", "a"], ["x", "7"], unit='" & <')), BOX)
    codes = {found.get("formatCode") for found in ElementTree.fromstring(xml).iter()}
    assert '0" "\\"" & <"' in codes, "the quote stands between two literal texts"


def _outlined(paint: str, color: str) -> bool:
    return fill(color) in paint.partition("<a:ln ")[2]


@pytest.mark.parametrize("tone", TONES.values(), ids=TONES)
def test_every_bar_stands_out_from_its_slide_and_from_its_neighbour(tone):
    paints = {paint(tone) for paint in (bar_paint, second_paint, quiet_paint)}
    assert len(paints) == 3, "the second series never looks like the bars around a highlight"
    assert second_paint(tone).startswith(fill(MIST))
    for paint in paints:
        edge = paint.partition("<a:ln ")[2]
        color = edge if "solidFill" in edge else paint
        assert contrast(color, tone.background) >= 3


def test_the_first_bars_carry_the_names_of_their_series():
    chart = parse_chart(TWO)
    labels = [[chart.label(series, row) for row in (0, 1)] for series in (0, 1)]
    assert labels == [["X100  4 ms", "9 ms"], ["A100  6 ms", "13 ms"]]
    xml = chart_xml(chart, BOX)
    assert "<c:legend>" not in xml
    assert xml.count('<c:showSerName val="1"/>') == 2
    # LibreOffice wraps a label at a fifth of the chart's width unless told not to.
    values = re.findall(r"<c:dLbl>.*?</c:dLbl>", xml, re.S)
    assert values and all('<a:bodyPr wrap="none"/>' in value for value in values)


def test_the_longest_bar_ends_where_its_label_still_fits():
    xml = chart_xml(parse_chart(CHART), BOX)
    end = re.search(r'<c:max val="([\d.]+)"/>', xml)
    assert end and 120 < float(end.group(1)) < 150
    narrow = BOX._replace(cx=BOX.cx // 9)
    with pytest.raises(ComponentError, match="too narrow for '120 ms'"):
        chart_xml(parse_chart(CHART), narrow)


def test_the_title_of_a_chart_is_a_heading_at_the_edge_of_the_slide(tmp_path: Path):
    titled = table("chart", ["", "a"], ["x", "1"], title="Speed & <power>")
    xml = slide_xml(draw_deck(tmp_path, content("T", titled)))
    heading = boxes(named(xml, "Heading"))[0]
    chart = part(tmp_path / "deck.pptx", "ppt/charts/chart1.xml")
    assert heading.x == LEFT
    assert "<c:title>" not in chart


def test_bars_stay_slim_however_few_there_are():
    value = Value(1.0, "1")
    one = BarChart(("a",), (("s", (value,)),))
    many = BarChart(tuple("abcdefgh"), (("s", (value,) * 8),))
    assert gap_width(one, BOX.cy) > gap_width(many, BOX.cy) >= 40


def test_edit_data_opens_the_numbers_the_chart_shows():
    with zipfile.ZipFile(io.BytesIO(sheet(parse_chart(CHART)))) as z:
        cells = z.read("xl/worksheets/sheet1.xml").decode()
        for name in z.namelist():
            ElementTree.fromstring(z.read(name))
    assert re.findall(r"<v>([^<]+)</v>", cells) == ["120", "75.5"]
    assert re.findall(r"<t>([^<]*)</t>", cells) == ["", "Time", "A", "B"]


def test_charts_on_two_slides_get_their_own_parts(tmp_path: Path):
    deck = draw_deck(tmp_path, content("One", CHART), content("Two", CHART, CHART))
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


# The source line


def test_a_chart_ends_above_the_source_line(tmp_path: Path):
    long = source("Source: " + "a long list of places " * 7)
    xml = slide_xml(draw_deck(tmp_path, content("T", CHART, long)))
    frame = next(box for box in boxes(xml[xml.index("<p:graphicFrame>") :]))
    foot = boxes(named(xml, "Source"))[0]
    assert frame.bottom < foot.y
