"""Native PowerPoint bar charts with their embedded workbook, drawn from a Markdown table."""

from __future__ import annotations

import re
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import NamedTuple
from xml.sax.saxutils import escape, quoteattr

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.content import Spec, Table  # noqa: E402
from md2pdfLib.presentation.pptx.context import Context  # noqa: E402
from md2pdfLib.presentation.pptx.drawing import (  # noqa: E402
    ComponentError,
    Drawn,
    graphic_frame,
    stroke,
)
from md2pdfLib.presentation.pptx.geometry import EMU_PER_INCH, Box, points  # noqa: E402
from md2pdfLib.presentation.pptx.headings import draw_heading  # noqa: E402
from md2pdfLib.presentation.pptx.package import (  # noqa: E402
    REL_NS,
    declare_default,
    declare_part,
    relate,
)
from md2pdfLib.presentation.pptx.pptx_common import NO_LINE  # noqa: E402
from md2pdfLib.presentation.pptx.tones import (  # noqa: E402
    FOREST,
    MINT,
    MIST,
    TONES,
    Tone,
    fill,
)
from md2pdfLib.presentation.pptx.typeset import Style, measure  # noqa: E402
from md2pdfLib.presentation.pptx.workbook import (  # noqa: E402
    SHEET_TYPE,
    XML_HEAD,
    exact,
    relationships,
    workbook,
)

CHART_NS = "http://schemas.openxmlformats.org/drawingml/2006/chart"
_DRAWING_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
_CHART_TYPE = "application/vnd.openxmlformats-officedocument.drawingml.chart+xml"

MAX_SERIES = 2
MAX_BAR = 0.3 * EMU_PER_INCH
LABEL_SIZE = 1200
# Values are as large as running text while the bars leave room for it.
VALUE_SIZES = (1400, 1200)
# The names of the rows wrap rather than take more than this share of the chart.
NAMES_MAX = 0.42
NAME_GAP, VALUE_GAP = points(9), points(8)
EDGE = 0.75
# Between a series' name and the value on the first bars.
_SEPARATOR = "  "
_BLANK = {"", "-", "–", "—", "n/a"}
_NUMBER_RE = re.compile(r"(?:\d{1,3}(,\d{3})+|\d+)(?:\.(\d+))?")


class Value(NamedTuple):
    """One number of the table and how its author wrote it."""

    number: float
    text: str

    @property
    def number_format(self) -> str:
        """The Excel format that shows the number as it was written."""
        found = _NUMBER_RE.fullmatch(self.text)
        grouped, decimals = found.groups() if found else (None, None)
        whole = "#,##0" if grouped else "0"
        return f"{whole}.{'0' * len(decimals)}" if decimals else whole


Series = tuple[str, tuple[Value | None, ...]]


@dataclass(frozen=True)
class BarChart:
    """The parsed table: one category per row, one series per further column."""

    categories: tuple[str, ...]
    series: tuple[Series, ...]
    title: str = ""
    unit: str = ""
    highlight: frozenset[str] = frozenset()
    tone: Tone = TONES["white"]

    def number_format(self, value: Value) -> str:
        """The Excel format of *value* with the unit behind it."""
        # A quote ends the literal text, so it stands outside, escaped by a backslash.
        unit = f" {self.unit}".replace('"', '"\\""')
        return f'{value.number_format}"{unit}"' if self.unit else value.number_format

    def alt_text(self) -> str:
        """Every value in words, for a reader who cannot see the bars."""
        values = [
            f"{name}, {category}: {value.text} {self.unit}".rstrip()
            for name, numbers in self.series
            for category, value in zip(self.categories, numbers, strict=True)
            if value is not None
        ]
        return f"Bar chart. {self.title or self.series[0][0]}. {'; '.join(values)}."

    def label(self, index: int, row: int) -> str:
        """What stands beside the bar of series *index* in *row*, "" at a gap."""
        name, values = self.series[index]
        value = values[row]
        if value is None:
            return ""
        text = f"{value.text} {self.unit}".rstrip()
        return f"{name}{_SEPARATOR}{text}" if self.names(index, row) else text

    def names(self, index: int, row: int) -> bool:
        """Whether that bar also carries its series' name, as the first one does."""
        values = self.series[index][1]
        first = next((n for n, value in enumerate(values) if value is not None), None)
        return len(self.series) > 1 and row == first


def _value(cell: str) -> Value | None:
    """A table cell as a number, or None for a gap."""
    text = cell.strip()
    if text.lower() in _BLANK:
        return None
    if re.match(r"[-−]\s*\d", text):
        raise ComponentError(f"chart cell '{cell}' is negative; a bar starts at zero")
    if not _NUMBER_RE.fullmatch(text):
        raise ComponentError(f"chart cell '{cell}' is no number; put the unit in unit=")
    return Value(float(text.replace(",", "")), text)


def parse_chart(spec: Spec, tone: Tone = TONES["white"]) -> BarChart:
    """The chart of a component *spec*, refusing one that could not be read correctly."""
    attrs, (header, *rows) = spec.attrs, spec.table().texts()
    names = header[1:]
    if not 1 <= len(names) <= MAX_SERIES:
        raise ComponentError(f"a chart takes 1 or 2 series, not {len(names)}; split it")
    categories = tuple(row[0] for row in rows)
    highlight = frozenset(n.strip() for n in attrs.get("highlight", "").split(",") if n.strip())
    if unknown := highlight - set(categories):
        raise ComponentError(f"highlight names no row of the chart: {', '.join(sorted(unknown))}")
    if highlight and len(names) > 1:
        raise ComponentError("highlight needs a chart with one series")
    columns = zip(*(row[1:] for row in rows), strict=True)
    series = tuple(
        (name, tuple(_value(cell) for cell in column))
        for name, column in zip(names, columns, strict=True)
    )
    for name, values in series:
        if not any(values):
            raise ComponentError(f"the column '{name}' holds no number")
    title, unit = attrs.get("title", ""), attrs.get("unit", "")
    return BarChart(categories, series, title, unit, highlight, tone)


def bar_paint(tone: Tone) -> str:
    """The bars that matter: the first series, or the highlighted ones."""
    return f"{fill(tone.mark)}{NO_LINE}"


def second_paint(tone: Tone) -> str:
    """The second series, in the colour that the X100 cores have in every figure."""
    return fill(MIST) + (NO_LINE if tone.dark else stroke(tone.outline, EDGE))


def quiet_paint(tone: Tone) -> str:
    """The bars around a highlight, never in the colour of the second series."""
    if not tone.dark:
        return fill(MINT) + stroke(tone.outline, EDGE)
    return fill(FOREST if tone.name == "deep" else tone.idle) + stroke(MIST, EDGE)


def _text_properties(color: str, size: int = LABEL_SIZE) -> str:
    """Chart text in the theme font."""
    run = f'<a:defRPr sz="{size}" b="0">{fill(color)}<a:latin typeface="+mn-lt"/></a:defRPr>'
    body = f"<a:bodyPr/><a:lstStyle/><a:p><a:pPr>{run}</a:pPr></a:p>"
    return f"<c:txPr>{body}</c:txPr>"


def _value_properties(color: str, size: int) -> str:
    """The text of a value: bold, and never wrapped as LibreOffice would do with a series' name."""
    text = _text_properties(color, size).replace(' b="0"', ' b="1"')
    return text.replace("<a:bodyPr/>", '<a:bodyPr wrap="none"/>')


def _label_xml(chart: BarChart, code: str, size: int, *, named: bool = False) -> str:
    """What one label or all labels of a series share, in the schema's order."""
    separator = f"<c:separator>{_SEPARATOR}</c:separator>" if named else ""
    return (
        f'<c:numFmt formatCode={quoteattr(code)} sourceLinked="0"/>'
        "<c:spPr><a:noFill/><a:ln><a:noFill/></a:ln></c:spPr>"
        f"{_value_properties(chart.tone.strong, size)}"
        '<c:dLblPos val="outEnd"/><c:showLegendKey val="0"/><c:showVal val="1"/>'
        f'<c:showCatName val="0"/><c:showSerName val="{int(named)}"/><c:showPercent val="0"/>'
        f'<c:showBubbleSize val="0"/>{separator}'
    )


def _labels_xml(chart: BarChart, index: int, size: int) -> str:
    """The labels of a series; a point with its own decimals or a name is written apart."""
    values = chart.series[index][1]
    codes = [value and chart.number_format(value) for value in values]
    usual = Counter(filter(None, codes)).most_common(1)[0][0]
    apart = "".join(
        f'<c:dLbl><c:idx val="{row}"/>{_label_xml(chart, code, size, named=named)}</c:dLbl>'
        for row, code in enumerate(codes)
        if code and ((named := chart.names(index, row)) or code != usual)
    )
    return f"<c:dLbls>{apart}{_label_xml(chart, usual, size)}</c:dLbls>"


def _series_xml(chart: BarChart, index: int, size: int) -> str:
    """One ``<c:ser>`` with its cached values and direct labels."""
    name, values = chart.series[index]
    column = chr(ord("B") + index)
    last = len(chart.categories) + 1
    paint = (bar_paint, second_paint)[index](chart.tone)
    marked = "".join(
        f'<c:dPt><c:idx val="{i}"/><c:invertIfNegative val="0"/><c:bubble3D val="0"/>'
        f"<c:spPr>{bar_paint(chart.tone)}</c:spPr></c:dPt>"
        for i, category in enumerate(chart.categories)
        if category in chart.highlight
    )
    names = "".join(
        f'<c:pt idx="{i}"><c:v>{escape(c)}</c:v></c:pt>' for i, c in enumerate(chart.categories)
    )
    numbers = "".join(
        f'<c:pt idx="{i}"><c:v>{exact(value.number)}</c:v></c:pt>'
        for i, value in enumerate(values)
        if value is not None
    )
    count = f'<c:ptCount val="{len(chart.categories)}"/>'
    return (
        f'<c:ser><c:idx val="{index}"/><c:order val="{index}"/>'
        f"<c:tx><c:strRef><c:f>Sheet1!${column}$1</c:f><c:strCache>"
        f'<c:ptCount val="1"/><c:pt idx="0"><c:v>{escape(name)}</c:v></c:pt>'
        "</c:strCache></c:strRef></c:tx>"
        f"<c:spPr>{quiet_paint(chart.tone) if chart.highlight else paint}</c:spPr>"
        f'<c:invertIfNegative val="0"/>{marked}{_labels_xml(chart, index, size)}'
        f"<c:cat><c:strRef><c:f>Sheet1!$A$2:$A${last}</c:f>"
        f"<c:strCache>{count}{names}</c:strCache></c:strRef></c:cat>"
        f"<c:val><c:numRef><c:f>Sheet1!${column}$2:${column}${last}</c:f><c:numCache>"
        f"<c:formatCode>General</c:formatCode>{count}{numbers}</c:numCache></c:numRef></c:val>"
        "</c:ser>"
    )


def _axes(tone: Tone, end: float) -> str:
    """The category axis top to bottom; the value axis is hidden, as each bar has its label."""
    line = f'<c:spPr><a:ln w="9525">{fill(tone.line)}</a:ln></c:spPr>'
    return (
        '<c:catAx><c:axId val="1"/><c:scaling><c:orientation val="maxMin"/></c:scaling>'
        '<c:delete val="0"/><c:axPos val="l"/><c:numFmt formatCode="General" sourceLinked="0"/>'
        '<c:majorTickMark val="none"/><c:minorTickMark val="none"/><c:tickLblPos val="nextTo"/>'
        f"{line}{_text_properties(tone.strong)}"
        '<c:crossAx val="2"/><c:crosses val="autoZero"/><c:auto val="0"/><c:lblAlgn val="ctr"/>'
        '<c:lblOffset val="100"/><c:noMultiLvlLbl val="1"/></c:catAx>'
        '<c:valAx><c:axId val="2"/><c:scaling><c:orientation val="minMax"/>'
        f'<c:max val="{exact(end)}"/><c:min val="0"/>'
        '</c:scaling><c:delete val="1"/><c:axPos val="t"/>'
        '<c:numFmt formatCode="General" sourceLinked="0"/><c:majorTickMark val="none"/>'
        '<c:minorTickMark val="none"/><c:tickLblPos val="nextTo"/><c:crossAx val="1"/>'
        '<c:crosses val="autoZero"/><c:crossBetween val="between"/></c:valAx>'
    )


def gap_width(chart: BarChart, cy: int) -> int:
    """The gap between categories, in percent of a bar, that keeps bars slim in *cy*."""
    slot = cy / len(chart.categories)
    return max(40, min(500, round((slot / MAX_BAR - len(chart.series)) * 100)))


def _value_size(chart: BarChart, cy: int) -> int:
    """The largest size at which the values of neighbouring bars do not touch."""
    each = cy / len(chart.categories) / (len(chart.series) + gap_width(chart, cy) / 100)
    return next((size for size in VALUE_SIZES if points(size / 100 * 1.1) <= each), VALUE_SIZES[-1])


def plot_area(chart: BarChart, cx: int, size: int) -> tuple[float, float]:
    """Where the bars start, as a share of *cx*, and the value at the chart's right edge."""
    names = max(measure(name, Style(LABEL_SIZE, "")) for name in chart.categories)
    left = min(names + NAME_GAP, round(cx * NAMES_MAX))
    room, end = cx - left, 0.0
    for index, (_, values) in enumerate(chart.series):
        for row, value in enumerate(values):
            if value is None:
                continue
            label = measure(chart.label(index, row), Style(size, "", bold=True)) + VALUE_GAP
            if label > room * 0.8:
                raise ComponentError(f"the chart is too narrow for '{chart.label(index, row)}'")
            # The longest bar and its label together end at the chart's edge.
            end = max(end, value.number * room / (room - label))
    return left / cx, end or 1.0


def chart_xml(chart: BarChart, box: Box) -> str:
    """The ``ppt/charts/chartN.xml`` part of a chart that fills *box*."""
    size = _value_size(chart, box.cy)
    left, end = plot_area(chart, box.cx, size)
    series = "".join(_series_xml(chart, i, size) for i in range(len(chart.series)))
    layout = (
        '<c:layout><c:manualLayout><c:layoutTarget val="inner"/>'
        '<c:xMode val="edge"/><c:yMode val="edge"/>'
        f'<c:x val="{left:.4f}"/><c:y val="0"/><c:w val="{1 - left:.4f}"/><c:h val="1"/>'
        "</c:manualLayout></c:layout>"
    )
    return (
        f'{XML_HEAD}<c:chartSpace xmlns:c="{CHART_NS}" xmlns:a="{_DRAWING_NS}" '
        f'xmlns:r="{REL_NS}"><c:roundedCorners val="0"/>'
        f'<c:chart><c:autoTitleDeleted val="1"/><c:plotArea>{layout}'
        '<c:barChart><c:barDir val="bar"/><c:grouping val="clustered"/><c:varyColors val="0"/>'
        f'{series}<c:gapWidth val="{gap_width(chart, box.cy)}"/><c:overlap val="-8"/>'
        f'<c:axId val="1"/><c:axId val="2"/></c:barChart>{_axes(chart.tone, end)}</c:plotArea>'
        '<c:plotVisOnly val="1"/><c:dispBlanksAs val="gap"/></c:chart>'
        f"{_text_properties(chart.tone.strong)}"
        '<c:externalData r:id="rId1"><c:autoUpdate val="0"/></c:externalData></c:chartSpace>'
    )


def sheet(chart: BarChart) -> bytes:
    """The chart's table as a workbook."""
    return workbook(
        [
            ("", *chart.categories),
            *((name, *(v and v.number for v in values)) for name, values in chart.series),
        ]
    )


def draw(spec: Spec, box: Box, context: Context) -> Drawn:
    """Add the chart parts to the deck and return the title and the frame that shows them."""
    spec.holds(Table)
    spec.takes("title", "unit", "highlight")
    chart, parts = parse_chart(spec, context.tone), context.parts
    heading, area = draw_heading(chart.title, box, context)
    number = 1 + sum(name.startswith("ppt/charts/chart") for name in parts.added)
    data, part = f"chart{number}.xlsx", f"ppt/charts/chart{number}.xml"
    parts.added[part] = chart_xml(chart, area).encode()
    parts.added[f"ppt/charts/_rels/chart{number}.xml.rels"] = relationships(
        [("package", f"../embeddings/{data}")]
    ).encode()
    parts.added[f"ppt/embeddings/{data}"] = sheet(chart)
    declare_default(parts, "xlsx", f"{SHEET_TYPE}.sheet")
    declare_part(parts, part, _CHART_TYPE)
    rel_id = relate(parts, context.slide, "chart", f"../charts/chart{number}.xml")
    content = f'<c:chart xmlns:c="{CHART_NS}" xmlns:r="{REL_NS}" r:id="{rel_id}"/>'
    name = f"Chart {chart.title or number}"
    frame = graphic_frame(name, chart.alt_text(), area, CHART_NS, content)
    return Drawn([*heading, frame], box.cy)
