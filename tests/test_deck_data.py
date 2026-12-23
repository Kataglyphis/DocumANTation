"""Numbers, tables and charts: what a deck shows is what its author wrote, and to scale."""

from __future__ import annotations

import io
import itertools
import re
import zipfile
from dataclasses import replace
from pathlib import Path
from xml.etree import ElementTree
from xml.sax.saxutils import escape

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
    part,
    slide_xml,
    source,
    table,
)

from md2pdfLib.presentation.pptx.charts import (
    CHART_NS,
    BarChart,
    Plot,
    _look,
    chart_xml,
    gap_width,
    parse_chart,
    plot_bars,
    sheet,
)
from md2pdfLib.presentation.pptx.components import draw
from md2pdfLib.presentation.pptx.content import Item, Run, Spec, Table
from md2pdfLib.presentation.pptx.deck_info import Deck
from md2pdfLib.presentation.pptx.drawing import ComponentError
from md2pdfLib.presentation.pptx.geometry import LEFT, across, down, points
from md2pdfLib.presentation.pptx.headings import draw_heading
from md2pdfLib.presentation.pptx.paints import (
    bar_paint,
    base_paint,
    near_paint,
    quiet_paint,
    second_paint,
)
from md2pdfLib.presentation.pptx.pptx_common import brand_tokens, undeclared_parts
from md2pdfLib.presentation.pptx.tones import MIST, TONES, Tone, fill, theme_colors
from md2pdfLib.presentation.pptx.typeset import NATURAL_PITCH, Style, measure
from md2pdfLib.presentation.pptx.values import Value

BOX = BODY
MEASURED = Item((Run("Vision:", bold=True), Run(" one detection")))
CHART = SAMPLES["chart"]
TWO = table("chart", ["", "X100", "A100"], ["Small", "4", "6"], ["Large", "9", "13"], unit="ms")

TARGET = table(
    "chart", ["", "Share"], ["Low", "20"], ["Near", "89"], ["High", "113"], target="100, Official"
)
BASED = table(
    "chart", ["", "Power"], ["Idle", "13"], ["Busy", "25"], ["Gap", "-"], base="13, At rest"
)
STACK = Spec(
    "chart",
    ("stack",),
    {"unit": "$,€"},
    table(
        "chart",
        ["Part", "Dollars", "Euros"],
        ["Kit", "409", "348"],
        ["Shipping", "20", "17"],
        ["Tax", "82", "69"],
        ["Total", "511", "434"],
    ).blocks,
)


def _xml(chart: BarChart) -> str:
    return chart_xml(chart, plot_bars(chart, BOX))


def _plot(spec: Spec) -> Plot:
    return plot_bars(parse_chart(spec), BOX)


def _runs(xml: str) -> list[tuple[str, int, bool]]:
    """(text, size, bold) of every run."""
    found = re.findall(r"<a:r><a:rPr([^>]*)>.*?<a:t>([^<]*)</a:t>", xml, re.S)
    return [
        (text, int(re.findall(r'sz="(\d+)"', attrs)[0]), 'b="1"' in attrs) for attrs, text in found
    ]


# Numbers


def test_a_single_accent_is_the_lead_and_stands_on_the_line_of_the_others(context: MakeContext):
    items = item("8.6 tokens/s", "written", "accent"), item("23 of 26", "right")
    [drawn] = draw(listed("stats", *items), BOX, context()).shapes
    lead, other = (named(drawn, f"Number {name}") for name in ("8.6 tokens/s", "23 of 26"))
    [(text, size, _)], [(_, smaller, _)] = _runs(lead), _runs(other)
    assert text == "8.6" and size >= 1.3 * smaller
    baselines = [_baseline(shape) for shape in (lead, other, named(drawn, "Unit 23 of 26"))]
    assert max(baselines) - min(baselines) <= 2
    twins = [item("1", "a", "accent"), item("2", "b", "accent")]
    [drawn] = draw(listed("stats", *twins), BOX, context()).shapes
    sizes = [size for text, size, _ in _runs(drawn) if text in "12"]
    assert len(set(sizes)) == 1, "two accents lead nobody"


def _baseline(shape: str) -> int:
    [(_, size, _)] = _runs(shape)
    [percent] = re.findall(r'<a:lnSpc><a:spcPct val="(\d+)"/>', shape)
    pitch = int(percent) / 100000 * NATURAL_PITCH
    return boxes(shape)[0].y + Style(size, "", pitch=pitch).ascent


def test_a_number_alone_on_a_flat_row_stands_beside_its_text(context: MakeContext):
    only = listed("stats", item("43 ms", "instead of 236 ms", "accent"))
    flat = BOX._replace(cy=down(0.15))
    drawn = draw(only, flat, context())
    number, text = (named(drawn.shapes[0], name) for name in ("Number 43 ms", "Text"))
    assert _runs(number)[0][1] > 4400 and drawn.cy <= flat.cy
    assert boxes(text)[0].x > boxes(named(drawn.shapes[0], "Unit 43 ms"))[0].x
    high = draw(only, BOX._replace(cy=down(0.182)), context())
    assert _runs(high.shapes[0])[0][1] >= 9000 and high.cy <= down(0.182)
    narrow = draw(only, flat._replace(cx=across(0.2), cy=down(0.3)), context()).shapes[0]
    under = boxes(named(narrow, "Text 43 ms"))[0]
    assert under.y > boxes(named(narrow, "Number 43 ms"))[0].y, "without the width it stands under"


# Tables


def test_the_column_with_the_emphasis_has_large_numbers_and_quiet_words(context: MakeContext):
    rows = ["speed", "4 ms", "5.5 ×"], ["power", "4 W", "Same"]
    drawn = draw(table("table", ["", "X", "Gain"], *rows, emphasis="3"), BOX, context())
    quiet = f"{fill(TONES['white'].muted)}</a:rPr><a:t>Same"
    assert quiet in drawn.shapes[0]
    runs = {text: (size, bold) for text, size, bold in _runs(drawn.shapes[0])}
    assert runs["5.5 ×"] == (1960, True) and runs["4 ms"] == (1400, False)
    assert runs["Same"] == (1400, False)
    _, *heights = re.findall(r'<a:tr h="(\d+)"', drawn.shapes[0])
    assert len(set(heights)) == 1, "a large number does not make its row higher than the others"


@pytest.mark.parametrize("column", ["1", "4"])
def test_only_a_column_of_values_can_have_the_emphasis(column: str, context: MakeContext):
    with pytest.raises(ComponentError, match="must name a column from 2 to 3"):
        draw(table("table", ["", "X", "Y"], ["a", "1", "2"], emphasis=column), BOX, context())


def test_rows_that_open_with_the_same_bold_word_form_a_group(context: MakeContext):
    header, one, two = ((Item((Run(text),)),) for text in ("Measured", "Vision: a", "Other"))
    rows = (MEASURED,), (MEASURED,), one, two
    drawn = draw(Spec("table", blocks=(Table(header, rows),)), BOX, context()).shapes[0]
    lines = [
        "<a:noFill/></a:lnT>" not in row for row in re.findall(r"<a:tr\b.*?</a:tr>", drawn, re.S)
    ]
    assert lines == [False, True, False, True, True], "no line inside a group"
    assert ("Vision:", 1400, True) in _runs(drawn) and (" one detection", 1400, False) in _runs(
        drawn
    )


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
    xml = _xml(chart)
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
    labels = ElementTree.fromstring(_xml(chart)).find(f".//{{{CHART_NS}}}dLbls")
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
    xml = _xml(parse_chart(table("chart", ["", "a"], ["x", "7"], unit='" & <')))
    codes = {found.get("formatCode") for found in ElementTree.fromstring(xml).iter()}
    assert '0" "\\"" & <"' in codes, "the quote stands between two literal texts"


def _outlined(paint: str, color: str) -> bool:
    return fill(color) in paint.partition("<a:ln ")[2]


@pytest.mark.parametrize("tone", TONES.values(), ids=TONES)
def test_every_bar_stands_out_from_its_slide_and_from_its_neighbour(tone):
    paints = {paint(tone) for paint in (bar_paint, second_paint, quiet_paint, near_paint)}
    assert len(paints) == 4, "the second series never looks like the bars around a highlight"
    assert second_paint(tone).startswith(fill(MIST))
    for paint in paints:
        edge = paint.partition("<a:ln ")[2]
        color = edge if "solidFill" in edge else paint
        assert contrast(color, tone.background) >= 3


def _bars(chart: BarChart) -> list[str]:
    """The paint of every bar of the first series."""
    first = _xml(chart).split("<c:ser>")[1]
    own = dict(re.findall(r'<c:dPt><c:idx val="(\d)"/>.*?<c:spPr>(.*?)</c:spPr>', first, re.S))
    usual = first.partition("<c:spPr>")[2].partition("</c:spPr>")[0]
    return [own.get(str(row), usual) for row in range(len(chart.categories))]


@pytest.mark.parametrize("tone", TONES.values(), ids=TONES)
def test_the_rows_of_a_chart_show_which_ones_are_compared(tone: Tone):
    rows = ["X100", "9"], ["A100", "7"], ["New", "2"]
    mark, near, pale, quiet = (
        paint(tone) for paint in (bar_paint, near_paint, quiet_paint, second_paint)
    )
    for attrs, wanted in (
        ({}, [mark, mark, mark]),
        ({"highlight": "New"}, [pale, pale, mark]),
        ({"quiet": "X100"}, [quiet, mark, mark]),
        ({"highlight": "New", "quiet": "X100"}, [quiet, near, mark]),
    ):
        assert _bars(parse_chart(table("chart", ["", "ms"], *rows, **attrs), tone)) == wanted


@pytest.mark.parametrize("tone", TONES.values(), ids=TONES)
def test_the_base_of_a_bar_never_looks_like_a_kind_of_core(tone: Tone):
    rows = ["X100", "25"], ["A100", "22"], ["New", "23"]
    spec = table("chart", ["", "W"], *rows, base="13, At rest", highlight="New", quiet="X100")
    chart = parse_chart(spec, tone)
    base = _xml(chart).split("<c:ser>")[2].partition("<c:spPr>")[2].partition("</c:spPr>")[0]
    assert base == base_paint(tone) and base not in _bars(chart)
    assert base.startswith(fill(tone.background)), "empty, so that the rest is what came on top"
    assert contrast(base.partition("<a:ln ")[2], tone.background) >= 3


@pytest.mark.parametrize("tone", TONES.values(), ids=TONES)
def test_a_value_inside_a_bar_is_readable(tone: Tone):
    rows = ["X100", "70"], ["A100", "80"], ["New", "90"]
    spec = table("chart", ["", "%"], *rows, target="100", highlight="New", quiet="X100")
    chart = parse_chart(spec, tone)
    slots = {slot: value.lstrip("#") for slot, value in theme_colors(brand_tokens()).items()}
    for row, paint in enumerate(_bars(chart)):
        look = _look(chart, 0, row, plot_bars(chart, BOX))
        assert look and look.place == "inEnd"
        ground = re.findall(r'<a:(?:srgbClr|schemeClr) val="(\w+)"', paint)[0]
        assert contrast(fill(look.color), slots.get(ground, ground)) >= 4.5


def test_the_first_bars_carry_the_names_of_their_series():
    chart = parse_chart(TWO)
    labels = [[chart.label(series, row) for row in (0, 1)] for series in (0, 1)]
    assert labels == [["X100  4 ms", "9 ms"], ["A100  6 ms", "13 ms"]]
    xml = _xml(chart)
    assert "<c:legend>" not in xml
    assert xml.count('<c:showSerName val="1"/>') == 2
    # LibreOffice wraps a label at a fifth of the chart's width unless told not to.
    values = re.findall(r"<c:dLbl>.*?</c:dLbl>", xml, re.S)
    assert values and all('<a:bodyPr wrap="none"/>' in value for value in values)


def test_the_longest_bar_ends_where_its_label_still_fits():
    xml = _xml(parse_chart(CHART))
    end = re.search(r'<c:max val="([\d.]+)"/>', xml)
    assert end and 120 < float(end.group(1)) < 150
    narrow = BOX._replace(cx=BOX.cx // 9)
    with pytest.raises(ComponentError, match="too narrow for '75.5 ms'"):
        plot_bars(parse_chart(CHART), narrow)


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


def test_the_names_of_the_rows_stand_at_the_edge_with_their_notes_under_them(
    context: MakeContext,
):
    rows = (MEASURED, Item((Run("236"),))), (Item((Run("Plain"),)), Item((Run("43"),)))
    blocks = (Table((Item(()), Item((Run("Time"),))), rows),)
    charted = context()
    drawn = draw(Spec("chart", attrs={"highlight": "Vision:"}, blocks=blocks), BOX, charted)
    name = named(drawn.shapes[-1], "Name Vision: one detection")
    assert boxes(name)[0].x == BOX.x
    assert _runs(name) == [("Vision:", 1400, True), ("one detection", 1200, False)]
    assert "<a:t>one" not in charted.parts.added["ppt/charts/chart1.xml"].decode()


def test_a_name_gets_smaller_before_it_takes_a_second_line(context: MakeContext):
    spec = table("chart", ["", "a"], ["A name of some length", "12"], ["Short", "7"])
    sizes = []
    for share in (0.5, 0.42):
        [drawn] = draw(spec, BOX._replace(cx=across(share)), context()).shapes
        sizes.append(_runs(named(drawn, "Name A name of some length"))[0][1])
    assert sizes[0] == 1400 > sizes[1] >= 1200


@pytest.mark.parametrize("spec", [CHART, TWO, TARGET, BASED])
def test_drawn_bars_stand_where_the_excel_chart_has_them(spec: Spec, context: MakeContext):
    here = replace(context(), drawn_charts=True)
    [drawn] = draw(spec, BOX, here).shapes
    assert "<p:graphicFrame>" not in drawn
    assert not any(name.startswith("ppt/charts/") for name in here.parts.added)
    [native] = draw(spec, BOX, context()).shapes
    frame = boxes(native.partition("<p:graphicFrame>")[2])[0]
    chart = parse_chart(spec)
    assert escape(chart.alt_text(), {'"': "&quot;"}) in drawn
    end = plot_bars(chart, frame).end
    values = [
        series[row]
        for row in range(len(chart.categories))
        for _, series in chart.series
        if series[row] is not None
    ]
    bars = [boxes(each)[0] for each in re.findall(r'name="Bar .*?</p:sp>', drawn, re.S)]
    assert len(bars) == len(values) == len(re.findall(r'name="Value ', drawn))
    for bar, value in zip(bars, values, strict=True):
        assert bar.x == frame.x and bar.y >= frame.y and bar.bottom <= frame.bottom
        assert bar.cx == pytest.approx(value.number / end * frame.cx, abs=2)
    assert all(one.bottom <= other.y for one, other in itertools.pairwise(bars))


def test_an_unknown_kind_of_chart_is_refused():
    assert Deck({"charts": "shapes"}, Path(), ()).drawn_charts
    assert not Deck({}, Path(), ()).drawn_charts
    with pytest.raises(ComponentError, match="use excel or shapes"):
        _ = Deck({"charts": "bars"}, Path(), ()).drawn_charts


def test_the_chart_moves_with_its_names(context: MakeContext):
    [drawn] = draw(CHART, BOX, context()).shapes
    assert drawn.startswith("<p:grpSp>") and "<p:graphicFrame>" in drawn
    assert "noGrp" not in drawn, "PowerPoint keeps a locked chart out of its group"


@pytest.mark.parametrize(
    ("spec", "share", "message"),
    [
        (
            table("chart", ["", "a"], *([f"n{n}", "1"] for n in range(9))),
            0.2,
            "does not fit its row",
        ),
        (TARGET, 0.09, "the chart needs more height"),
    ],
)
def test_a_flat_chart_is_refused(spec: Spec, share: float, message: str, context: MakeContext):
    with pytest.raises(ComponentError, match=message):
        draw(spec, BOX._replace(cy=down(share)), context())


def test_the_title_of_a_figure_is_readable_and_shrinks_for_its_last_word(context: MakeContext):
    title, sizes = "Speed of all boards (higher is better)", []
    words = Style(1400, "")
    for cx in (measure(title, words) + 100, measure(title, words) - 100, across(0.2)):
        heading, _ = draw_heading(title, BOX._replace(cx=cx), context())
        sizes.append(_runs(heading[0])[0][1])
    assert sizes == [1400, 1350, 1400], "a title of two lines is not set small as well"


def test_the_base_lies_over_the_start_of_every_bar(context: MakeContext):
    xml = _xml(parse_chart(BASED))
    assert '<c:overlap val="100"/>' in xml and xml.count("<c:ser>") == 2
    base = xml.split("<c:ser>")[2]
    assert re.findall(r"<c:v>([^<]*)</c:v>", base.partition("<c:val>")[2]) == ["13", "13"]
    assert "<c:dLbls>" not in base, "its name stands above it once"
    [drawn] = draw(BASED, BOX, context()).shapes
    assert "At rest  13" in named(drawn, "Base")
    with zipfile.ZipFile(io.BytesIO(sheet(parse_chart(BASED)))) as z:
        assert "<t>At rest</t>" in z.read("xl/worksheets/sheet1.xml").decode()


def test_the_target_is_a_line_where_its_value_lies(context: MakeContext):
    [drawn] = draw(TARGET, BOX, context()).shapes
    frame, stroke_at = (
        boxes(drawn.partition("<p:graphicFrame>")[2])[0],
        boxes(named(drawn, "Target line"))[0],
    )
    chart = context().parts.added["ppt/charts/chart1.xml"].decode()
    end = float(re.findall(r'<c:max val="([\d.]+)"/>', chart)[0])
    assert stroke_at.x == pytest.approx(frame.x + 100 / end * frame.cx, abs=2)
    places = re.findall(r'<c:idx val="(\d)"/><c:numFmt.*?<c:dLblPos val="(\w+)"/>', chart)
    assert places == [("2", "outEnd")] and chart.count('<c:dLblPos val="inEnd"/>') == 1
    assert "Target: Official  100" in drawn
    edge = named(drawn, "Target edge")
    assert boxes(edge)[0] == stroke_at and fill(TONES["white"].background) in edge
    assert drawn.index("Target edge") < drawn.index("Target line"), "light around the line"


@pytest.mark.parametrize(
    ("rows", "target"),
    [([["", "10"], ["", "100"]], "2"), ([["x", "50"], ["y", "80"]], "100")],
    ids=["left", "right"],
)
def test_the_name_of_a_target_stays_inside_the_figure(
    rows: list[list[str]], target: str, context: MakeContext
):
    spec = table("chart", ["", "a"], *rows, target=f"{target}, What the maker of the chip says")
    [drawn] = draw(spec, BOX, context()).shapes
    name, stroke_at = (boxes(named(drawn, each))[0] for each in ("Target", "Target line"))
    assert BOX.x - 1 <= name.x and name.right <= BOX.right + 1
    assert abs(name.x + name.cx // 2 - stroke_at.x) > points(20), "moved off the line's middle"


@pytest.mark.parametrize(
    ("rows", "attrs", "message"),
    [
        ([["x", "12"]], {"base": "13"}, "'x' lies below base=13"),
        ([["x", "12"]], {"base": "At rest"}, "needs a number, a comma and its name"),
        ([["x", "12"]], {"base": "11 W, At rest"}, "needs a number, a comma and its name"),
        ([["x", "12"]], {"target": "13 %"}, "needs a number, a comma and its name"),
        ([["x", "12"]], {"base": "1, " + "a long name " * 12}, "is wider than the chart"),
        ([["x", "12"]], {"target": "20, " + "a long name " * 12}, "is wider than the chart"),
        ([["x", "12"]], {"base": "1", "target": "20"}, "only one of them"),
        ([["x", "12", "3"]], {"target": "20"}, "with one series"),
        ([["x", "99"]], {"target": "100", "unit": "%"}, ""),
        ([["x", "2"], ["y", "100"]], {"target": "3"}, "'x' stands on the target"),
    ],
)
def test_a_base_and_a_target_need_bars_that_can_be_read_against_them(
    rows: list[list[str]], attrs: dict[str, str], message: str, context: MakeContext
):
    spec = table("chart", ["", *"ab"[: len(rows[0]) - 1]], *rows, **attrs)
    if not message:
        assert draw(spec, BOX, context()).cy <= BOX.cy
        return
    with pytest.raises(ComponentError, match=message):
        draw(spec, BOX, context())


def test_few_bars_do_not_stand_far_apart(context: MakeContext):
    two, eight = (
        draw(table("chart", ["", "a"], *([str(n), "1"] for n in range(count))), BOX, context()).cy
        for count in (2, 8)
    )
    assert two < 0.6 * BOX.cy and eight > 0.95 * BOX.cy


# One bar of parts


def test_the_parts_of_a_stack_are_as_long_as_their_values(context: MakeContext):
    drawn = draw(STACK, BOX, context())
    kit, shipping, tax = (
        boxes(named(drawn.shapes[0], name))[0] for name in ("Kit", "Shipping", "Tax")
    )
    assert (kit.x, kit.right, shipping.right, tax.right) == (
        BOX.x,
        shipping.x,
        tax.x,
        BOX.right,
    )
    assert kit.cx == pytest.approx(BOX.cx * 409 / 511, abs=2)
    assert "Shipping: $20, €17" in drawn.shapes[0]
    texts = [text for text, *_ in _runs(drawn.shapes[0])]
    assert {"$511", "€434", "Total", "$409"} <= set(texts)
    labels = [boxes(named(drawn.shapes[0], f"Label {n}"))[0] for n in ("Kit", "Shipping", "Tax")]
    assert all(a.right < b.x for a, b in itertools.pairwise(labels))
    assert 'name="Leader"' in drawn.shapes[0], "a short part is tied to its words"


def test_the_words_of_two_small_parts_stand_well_apart(context: MakeContext):
    """At 18 pt a gap of 14 pt read as one line: $20 €17 $82 €69."""
    figure = draw(STACK, BOX, context()).shapes[0]
    shipping, tax = (boxes(named(figure, f"Label {name}"))[0] for name in ("Shipping", "Tax"))
    assert tax.x - shipping.right >= points(28)


def test_no_part_of_a_stack_has_two_outlines(context: MakeContext):
    for tone in TONES:
        for name in ("Kit", "Shipping", "Tax"):
            shape = named(draw(STACK, BOX, context(tone)).shapes[0], name)
            assert shape.partition("<p:txBody>")[0].count("<a:ln") == 1


@pytest.mark.parametrize(
    ("rows", "attrs", "message"),
    [
        ([["a", "1"], ["b", "2"], ["all", "5"]], {}, "'all' says 5, but the parts add up to 3"),
        ([["a", "409"], ["b", "20"], ["c", "82"], ["all", "512"]], {}, "add up to 511"),
        ([["a", "33.3"], ["b", "33.3"], ["all", "66.8"]], {}, "add up to 66.6"),
        ([["a", "1"], ["b", "2"], ["all of it " * 14, "3"]], {}, "too long to stand over the bar"),
        ([["a", "1"], ["b", "2"]], {}, "two or more parts"),
        ([["a", "1"], ["b", "0"], ["all", "1"]], {}, "'b' needs a number above zero"),
        ([["a", "1"], ["b", "2"], ["all", "3"]], {"unit": "$,€"}, "does not fit 1 columns"),
        ([["a", "1"], ["b", "2"], ["all", "3"]], {"highlight": "c"}, "names no row"),
        ([["a", "1"], ["b", "2"], ["all", "3"]], {"base": "1"}, "does not know base"),
        ([[f"a long name {n}", "1"] for n in range(30)] + [["all", "30"]], {}, "no room for"),
    ],
)
def test_a_stack_refuses_what_is_not_the_sum_of_its_parts(
    rows: list[list[str]], attrs: dict[str, str], message: str, context: MakeContext
):
    spec = Spec("chart", ("stack",), attrs, table("chart", ["", "x"], *rows).blocks)
    with pytest.raises(ComponentError, match=message):
        draw(spec, BOX, context())


def test_rounded_parts_may_miss_their_total_by_the_rounding(context: MakeContext):
    rows = ["a", "33.3"], ["b", "33.3"], ["c", "33.3"], ["all", "100"]
    spec = Spec("chart", ("stack",), {}, table("chart", ["", "x"], *rows).blocks)
    drawn = draw(spec, BOX, context())
    assert drawn.cy <= BOX.cy
    assert drawn.notes == (
        "'all' says 100, but the parts add up to 99.9, which is right only for rounded numbers",
    )
    assert not draw(STACK, BOX, context()).notes


def test_the_leader_of_a_part_starts_under_its_middle(context: MakeContext):
    shapes = draw(STACK, BOX, context()).shapes[0]
    part, leader = (boxes(named(shapes, name))[0] for name in ("Shipping", "Leader"))
    assert leader.x == pytest.approx(part.x + part.cx / 2, abs=1) and leader.cx == 0
    assert leader.y == part.bottom


def test_a_flat_stack_says_which_height_it_needs(context: MakeContext):
    flat = BOX._replace(cy=down(0.2))
    with pytest.raises(ComponentError, match=r"set height=0\.\d+") as caught:
        draw(STACK, flat, context())
    needed = float(str(caught.value).rpartition("=")[2])
    assert draw(STACK, BOX._replace(cy=down(needed)), context()).cy <= down(needed)


# The source line


def test_a_chart_ends_above_the_source_line(tmp_path: Path):
    long = source("Source: " + "a long list of places " * 7)
    xml = slide_xml(draw_deck(tmp_path, content("T", CHART, long)))
    frame = next(box for box in boxes(xml[xml.index("<p:graphicFrame>") :]))
    foot = boxes(named(xml, "Source"))[0]
    assert frame.bottom < foot.y
