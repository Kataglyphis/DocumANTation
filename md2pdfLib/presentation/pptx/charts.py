"""Native PowerPoint bar charts with their embedded workbook, drawn from a Markdown table."""

from __future__ import annotations

import io
import sys
import zipfile
from dataclasses import dataclass
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.drawing import (  # noqa: E402
    EMU_PER_INCH,
    Box,
    ComponentError,
    Drawn,
    graphic_frame,
    scheme_fill,
)
from md2pdfLib.presentation.pptx.pptx_common import (  # noqa: E402
    CONTENT_TYPES,
    DeckParts,
    declare_extension,
)

CHART_NS = "http://schemas.openxmlformats.org/drawingml/2006/chart"
_DRAWING_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
_REL_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_PACKAGE_NS = "http://schemas.openxmlformats.org/package/2006"
_SHEET_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
_CHART_TYPE = "application/vnd.openxmlformats-officedocument.drawingml.chart+xml"
_SHEET_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml"
_XML = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'

# Only two brand hues stay apart for colour-blind readers, so a third series needs its own chart.
SERIES_COLORS = ("accent2", "accent4")
_CONTEXT_FILL = (
    '<a:solidFill><a:schemeClr val="tx1"><a:lumMod val="40000"/><a:lumOff val="60000"/>'
    "</a:schemeClr></a:solidFill>"
)
MAX_BAR = 0.3 * EMU_PER_INCH
LABEL_SIZE = 1200
_BLANK = {"", "-", "–", "—", "n/a"}


@dataclass(frozen=True)
class BarChart:
    """The parsed table: one category per row, one series per further column."""

    categories: tuple[str, ...]
    series: tuple[tuple[str, tuple[float | None, ...]], ...]
    title: str = ""
    unit: str = ""
    highlight: frozenset[str] = frozenset()

    @property
    def number_format(self) -> str:
        """The Excel number format that puts the unit behind the value."""
        return f'General" {self.unit}"' if self.unit else "General"

    def alt_text(self) -> str:
        """Every value in words, for a reader who cannot see the bars."""
        values = [
            f"{name}, {category}: {value:g} {self.unit}".rstrip()
            for name, numbers in self.series
            for category, value in zip(self.categories, numbers, strict=True)
            if value is not None
        ]
        return f"Bar chart. {self.title or self.series[0][0]}. {'; '.join(values)}."


def _number(cell: str) -> float | None:
    """A table cell as a number, or None for a gap."""
    if cell.strip().lower() in _BLANK:
        return None
    try:
        return float(cell.replace(",", ""))
    except ValueError as exc:
        raise ComponentError(f"chart cell '{cell}' is no number; put the unit in unit=") from exc


def parse_chart(spec: dict) -> BarChart:
    """The chart of a component *spec*, refusing one that could not be read correctly."""
    attrs = spec["attrs"]
    names = spec["header"][1:]
    if not 1 <= len(names) <= len(SERIES_COLORS):
        raise ComponentError(f"a chart takes 1 or 2 series, not {len(names)}; split it")
    categories = tuple(row[0] for row in spec["rows"])
    highlight = frozenset(n.strip() for n in attrs.get("highlight", "").split(",") if n.strip())
    if unknown := highlight - set(categories):
        raise ComponentError(f"highlight names no row of the chart: {', '.join(sorted(unknown))}")
    if highlight and len(names) > 1:
        raise ComponentError("highlight needs a chart with one series")
    columns = zip(*(row[1:] for row in spec["rows"]), strict=True)
    series = tuple(
        (name, tuple(_number(cell) for cell in column))
        for name, column in zip(names, columns, strict=True)
    )
    return BarChart(categories, series, attrs.get("title", ""), attrs.get("unit", ""), highlight)


def _text_properties(size: int, *, bold: bool = False) -> str:
    """Chart text in the theme font and text colour."""
    weight = 1 if bold else 0
    run = f'<a:defRPr sz="{size}" b="{weight}">{scheme_fill("tx1")}<a:latin typeface="+mn-lt"/>'
    return f"<a:bodyPr/><a:lstStyle/><a:p><a:pPr>{run}</a:defRPr></a:pPr>"


def _title(text: str) -> str:
    """The small caption above the bars, or the marker that there is none."""
    if not text:
        return '<c:autoTitleDeleted val="1"/>'
    run = f'<a:r><a:rPr lang="en-US" sz="{LABEL_SIZE}" b="0"/><a:t>{escape(text)}</a:t></a:r></a:p>'
    rich = f"<c:rich>{_text_properties(LABEL_SIZE)}{run}</c:rich>"
    return (
        f'<c:title><c:tx>{rich}</c:tx><c:overlay val="0"/></c:title><c:autoTitleDeleted val="0"/>'
    )


def _series_xml(chart: BarChart, index: int) -> str:
    """One ``<c:ser>`` with its cached values and direct labels."""
    name, values = chart.series[index]
    column = chr(ord("B") + index)
    last = len(chart.categories) + 1
    fill = _CONTEXT_FILL if chart.highlight else scheme_fill(SERIES_COLORS[index])
    points = "".join(
        f'<c:dPt><c:idx val="{i}"/><c:invertIfNegative val="0"/><c:bubble3D val="0"/>'
        f"<c:spPr>{scheme_fill(SERIES_COLORS[0])}</c:spPr></c:dPt>"
        for i, category in enumerate(chart.categories)
        if category in chart.highlight
    )
    labels = "".join(
        f'<c:pt idx="{i}"><c:v>{escape(c)}</c:v></c:pt>' for i, c in enumerate(chart.categories)
    )
    numbers = "".join(
        f'<c:pt idx="{i}"><c:v>{v:g}</c:v></c:pt>' for i, v in enumerate(values) if v is not None
    )
    count = f'<c:ptCount val="{len(chart.categories)}"/>'
    code = quoteattr(chart.number_format)
    return (
        f'<c:ser><c:idx val="{index}"/><c:order val="{index}"/>'
        f"<c:tx><c:strRef><c:f>Sheet1!${column}$1</c:f><c:strCache>"
        f'<c:ptCount val="1"/><c:pt idx="0"><c:v>{escape(name)}</c:v></c:pt>'
        "</c:strCache></c:strRef></c:tx>"
        f'<c:spPr>{fill}</c:spPr><c:invertIfNegative val="0"/>{points}'
        f'<c:dLbls><c:numFmt formatCode={code} sourceLinked="0"/>'
        f"<c:spPr><a:noFill/><a:ln><a:noFill/></a:ln></c:spPr>"
        f"<c:txPr>{_text_properties(LABEL_SIZE, bold=True)}</a:p></c:txPr>"
        '<c:dLblPos val="outEnd"/><c:showLegendKey val="0"/><c:showVal val="1"/>'
        '<c:showCatName val="0"/><c:showSerName val="0"/><c:showPercent val="0"/>'
        '<c:showBubbleSize val="0"/></c:dLbls>'
        f"<c:cat><c:strRef><c:f>Sheet1!$A$2:$A${last}</c:f>"
        f"<c:strCache>{count}{labels}</c:strCache></c:strRef></c:cat>"
        f"<c:val><c:numRef><c:f>Sheet1!${column}$2:${column}${last}</c:f><c:numCache>"
        f"<c:formatCode>General</c:formatCode>{count}{numbers}</c:numCache></c:numRef></c:val>"
        "</c:ser>"
    )


def _axes() -> str:
    """The category axis top to bottom; the value axis is hidden, as each bar has its label."""
    line = f'<c:spPr><a:ln w="9525">{_CONTEXT_FILL}</a:ln></c:spPr>'
    return (
        '<c:catAx><c:axId val="1"/><c:scaling><c:orientation val="maxMin"/></c:scaling>'
        '<c:delete val="0"/><c:axPos val="l"/><c:numFmt formatCode="General" sourceLinked="0"/>'
        '<c:majorTickMark val="none"/><c:minorTickMark val="none"/><c:tickLblPos val="nextTo"/>'
        f"{line}<c:txPr>{_text_properties(LABEL_SIZE)}</a:p></c:txPr>"
        '<c:crossAx val="2"/><c:crosses val="autoZero"/><c:auto val="0"/><c:lblAlgn val="ctr"/>'
        '<c:lblOffset val="100"/><c:noMultiLvlLbl val="1"/></c:catAx>'
        '<c:valAx><c:axId val="2"/><c:scaling><c:orientation val="minMax"/><c:min val="0"/>'
        '</c:scaling><c:delete val="1"/><c:axPos val="t"/>'
        '<c:numFmt formatCode="General" sourceLinked="0"/><c:majorTickMark val="none"/>'
        '<c:minorTickMark val="none"/><c:tickLblPos val="nextTo"/><c:crossAx val="1"/>'
        '<c:crosses val="autoZero"/><c:crossBetween val="between"/></c:valAx>'
    )


def gap_width(chart: BarChart, cy: int) -> int:
    """The gap between categories, in percent of a bar, that keeps bars slim in *cy*."""
    slot = cy * 0.8 / len(chart.categories)
    return max(40, min(500, round((slot / MAX_BAR - len(chart.series)) * 100)))


def chart_xml(chart: BarChart, cy: int) -> str:
    """The ``ppt/charts/chartN.xml`` part."""
    series = "".join(_series_xml(chart, i) for i in range(len(chart.series)))
    legend = (
        f'<c:legend><c:legendPos val="b"/><c:overlay val="0"/>'
        f"<c:txPr>{_text_properties(LABEL_SIZE)}</a:p></c:txPr></c:legend>"
        if len(chart.series) > 1
        else ""
    )
    return (
        f'{_XML}<c:chartSpace xmlns:c="{CHART_NS}" xmlns:a="{_DRAWING_NS}" xmlns:r="{_REL_NS}">'
        f'<c:roundedCorners val="0"/><c:chart>{_title(chart.title)}<c:plotArea><c:layout/>'
        '<c:barChart><c:barDir val="bar"/><c:grouping val="clustered"/><c:varyColors val="0"/>'
        f'{series}<c:gapWidth val="{gap_width(chart, cy)}"/><c:overlap val="-8"/>'
        f'<c:axId val="1"/><c:axId val="2"/></c:barChart>{_axes()}</c:plotArea>{legend}'
        '<c:plotVisOnly val="1"/><c:dispBlanksAs val="gap"/></c:chart>'
        f"<c:txPr>{_text_properties(LABEL_SIZE)}</a:p></c:txPr>"
        '<c:externalData r:id="rId1"><c:autoUpdate val="0"/></c:externalData></c:chartSpace>'
    )


def _relationships(entries: list[tuple[str, str]]) -> str:
    """A ``.rels`` part from (type, target) pairs, numbered from rId1."""
    rels = "".join(
        f'<Relationship Id="rId{i}" Type="{_REL_NS}/{kind}" Target="{target}"/>'
        for i, (kind, target) in enumerate(entries, 1)
    )
    return f'{_XML}<Relationships xmlns="{_PACKAGE_NS}/relationships">{rels}</Relationships>'


def workbook(chart: BarChart) -> bytes:
    """The smallest workbook PowerPoint's Edit Data opens, holding the chart's table."""

    def cell(ref: str, value: str | float | None) -> str:
        if value is None:
            return ""
        if isinstance(value, str):
            return f'<c r="{ref}" t="inlineStr"><is><t>{escape(value)}</t></is></c>'
        return f'<c r="{ref}"><v>{value:g}</v></c>'

    columns = [("", *chart.categories), *((name, *values) for name, values in chart.series)]
    rows = "".join(
        f'<row r="{r}">{"".join(cell(f"{chr(65 + c)}{r}", v) for c, v in enumerate(row))}</row>'
        for r, row in enumerate(zip(*columns, strict=True), 1)
    )
    types = (
        f'{_XML}<Types xmlns="{_PACKAGE_NS}/content-types">'
        '<Default Extension="rels" '
        'ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        f'<Override PartName="/xl/workbook.xml" ContentType="{_SHEET_TYPE}.sheet.main+xml"/>'
        '<Override PartName="/xl/worksheets/sheet1.xml" '
        f'ContentType="{_SHEET_TYPE}.worksheet+xml"/>'
        "</Types>"
    )
    parts = {
        CONTENT_TYPES: types,
        "_rels/.rels": _relationships([("officeDocument", "xl/workbook.xml")]),
        "xl/workbook.xml": (
            f'{_XML}<workbook xmlns="{_SHEET_NS}" xmlns:r="{_REL_NS}"><sheets>'
            '<sheet name="Sheet1" sheetId="1" r:id="rId1"/></sheets></workbook>'
        ),
        "xl/_rels/workbook.xml.rels": _relationships([("worksheet", "worksheets/sheet1.xml")]),
        "xl/worksheets/sheet1.xml": (
            f'{_XML}<worksheet xmlns="{_SHEET_NS}"><sheetData>{rows}</sheetData></worksheet>'
        ),
    }
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, payload in parts.items():
            archive.writestr(name, payload)
    return buffer.getvalue()


def _register(parts: DeckParts, slide: str, number: int) -> str:
    """Declare chart *number* and relate it to *slide*; return the relationship id."""
    types = declare_extension(parts.read(CONTENT_TYPES), "xlsx", f"{_SHEET_TYPE}.sheet")
    override = f'<Override PartName="/ppt/charts/chart{number}.xml" ContentType="{_CHART_TYPE}"/>'
    parts.added[CONTENT_TYPES] = types.replace("</Types>", f"{override}</Types>").encode()

    rel_id = f"rIdBrandChart{number}"
    rels = f"ppt/slides/_rels/{slide.rsplit('/', 1)[-1]}.rels"
    relation = (
        f'<Relationship Id="{rel_id}" Type="{_REL_NS}/chart" Target="../charts/chart{number}.xml"/>'
    )
    parts.added[rels] = (
        parts.read(rels).replace("</Relationships>", f"{relation}</Relationships>").encode()
    )
    return rel_id


def draw_chart(spec: dict, box: Box, parts: DeckParts, slide: str) -> Drawn:
    """Add the chart parts to the deck and return the frame that shows them."""
    chart = parse_chart(spec)
    number = 1 + sum(name.startswith("ppt/charts/chart") for name in parts.added)
    sheet = f"chart{number}.xlsx"
    parts.added[f"ppt/charts/chart{number}.xml"] = chart_xml(chart, box.cy).encode()
    parts.added[f"ppt/charts/_rels/chart{number}.xml.rels"] = _relationships(
        [("package", f"../embeddings/{sheet}")]
    ).encode()
    parts.added[f"ppt/embeddings/{sheet}"] = workbook(chart)
    rel_id = _register(parts, slide, number)
    content = f'<c:chart xmlns:c="{CHART_NS}" xmlns:r="{_REL_NS}" r:id="{rel_id}"/>'
    name = f"Chart {chart.title or number}"
    return Drawn([graphic_frame(name, chart.alt_text(), box, CHART_NS, content)], box.cy)
