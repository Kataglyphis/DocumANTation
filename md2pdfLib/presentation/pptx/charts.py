"""Native PowerPoint bar charts with their embedded workbook, drawn from a Markdown table."""

from __future__ import annotations

import sys
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import NamedTuple
from xml.sax.saxutils import escape, quoteattr

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.content import Item, Spec, Table, plain  # noqa: E402
from md2pdfLib.presentation.pptx.context import Context  # noqa: E402
from md2pdfLib.presentation.pptx.drawing import (  # noqa: E402
    ComponentError,
    Drawn,
    graphic_frame,
    group,
    line,
    rectangle,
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
from md2pdfLib.presentation.pptx.paints import (  # noqa: E402
    Rows,
    base_paint,
    marked_rows,
    second_paint,
)
from md2pdfLib.presentation.pptx.stack import draw_stack_bar  # noqa: E402
from md2pdfLib.presentation.pptx.tones import TONES, Tone, fill  # noqa: E402
from md2pdfLib.presentation.pptx.typeset import (  # noqa: E402
    Paragraph,
    Style,
    largest,
    measure,
    middle_baseline,
    text_at,
    text_box,
    text_height,
)
from md2pdfLib.presentation.pptx.values import (  # noqa: E402
    Value,
    named_value,
    parse_value,
)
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
MAX_BAR = 0.4 * EMU_PER_INCH
# The space between two groups of bars, against one bar.
GAP_MIN, GAP_MAX = 0.6, 1.4
# Values are as large as running text while the bars leave room for it.
VALUE_SIZES = (1400, 1200)
# The names of the rows wrap rather than take more than this share of the chart.
NAMES_MAX = 0.45
NAME_MAX, NAME_MIN, NOTE = 1400, 1100, 1200
# So that a name on one line is not broken by a rounded width.
NAME_SLACK = points(1)
ROW_GAP = points(3)
NAME_GAP, VALUE_GAP = points(12), points(8)
# Over the bars, for the name of a base or a target.
MARK_ROOM, MARK_SIZE = points(20), 1200
# A hair of space between the two bars of one row, against one bar.
BAR_SPACE = 0.08
# Between a series' name and the value on the first bars.
_SEPARATOR = "  "

Series = tuple[str, tuple[Value | None, ...]]


class Mark(NamedTuple):
    """A value that all bars are read against, and its name."""

    value: Value
    name: str

    def text(self, unit: str) -> str:
        """The name and the value; the name alone needs no explanation."""
        return f"{self.name}{_SEPARATOR}{self.value.with_unit(unit)}".strip()


@dataclass(frozen=True)
class BarChart:
    """The parsed table: one category per row, one series per further column."""

    categories: tuple[str, ...]
    series: tuple[Series, ...]
    title: str = ""
    unit: str = ""
    rows: Rows = Rows(TONES["white"])
    """Which rows matter most, and the colours of all."""
    base: Mark | None = None
    """The first part of every bar, which is there before anything happens."""
    target: Mark | None = None
    """The value that every bar should reach."""

    def alt_text(self) -> str:
        """Every value in words, for a reader who cannot see the bars."""
        values = [
            f"{name}, {category}: {value.with_unit(self.unit)}"
            for name, numbers in self.series
            for category, value in zip(self.categories, numbers, strict=True)
            if value is not None
        ]
        marks = [("Base", self.base), ("Target", self.target)]
        values += [f"{what}: {mark.text(self.unit)}" for what, mark in marks if mark]
        return f"Bar chart. {self.title or self.series[0][0]}. {'; '.join(values)}."

    @property
    def tone(self) -> Tone:
        """The colours of the slide."""
        return self.rows.tone

    def label(self, index: int, row: int) -> str:
        """What stands beside the bar of series *index* in *row*, "" at a gap."""
        name, values = self.series[index]
        value = values[row]
        if value is None:
            return ""
        text = value.with_unit(self.unit)
        return f"{name}{_SEPARATOR}{text}" if self.names(index, row) else text

    def names(self, index: int, row: int) -> bool:
        """Whether that bar also carries its series' name, as the first one does."""
        values = self.series[index][1]
        first = next((n for n, value in enumerate(values) if value is not None), None)
        return len(self.series) > 1 and row == first

    def strong(self, row: int) -> bool:
        """Whether *row* is one of those that matter most."""
        return self.categories[row] in self.rows.marked

    def longest(self) -> float:
        """The largest number that the chart shows."""
        shown = [value.number for _, values in self.series for value in values if value]
        return max([*shown, self.target.value.number if self.target else 0.0]) or 1.0


def _has_note(cell: Item) -> bool:
    """Whether the name of a row is its bold head, with a note behind it."""
    return bool(cell.runs and cell.runs[0].bold and cell.body)


def _row_name(cell: Item) -> str:
    return plain(cell.head) if _has_note(cell) else cell.text


def _mark(spec: Spec, key: str) -> Mark | None:
    return Mark(*named_value(spec.attrs[key], key)) if spec.attrs.get(key) else None


def _check_marks(chart: BarChart) -> None:
    """Refuse a base or a target that the bars could not be read against."""
    if not (chart.base or chart.target):
        return
    if len(chart.series) > 1 or (chart.base and chart.target):
        raise ComponentError("base= or target= needs a chart with one series, and only one of them")
    values = zip(chart.categories, chart.series[0][1], strict=True)
    for category, value in values if chart.base else ():
        if value and chart.base and value.number < chart.base.value.number:
            raise ComponentError(f"'{category}' lies below base={chart.base.value.text}")


def parse_chart(spec: Spec, tone: Tone = TONES["white"]) -> BarChart:
    """The chart of a component *spec*, refusing one that could not be read correctly."""
    table = spec.table()
    header, *rows = table.texts()
    names = header[1:]
    if not 1 <= len(names) <= MAX_SERIES:
        raise ComponentError(f"a chart takes 1 or 2 series, not {len(names)}; split it")
    categories = tuple(row[0] for row in rows)
    rows_by_name = {_row_name(row[0]): row[0].text for row in table.rows}
    looks = marked_rows(spec, rows_by_name, tone)
    if (looks.marked or looks.quiet) and len(names) > 1:
        raise ComponentError("highlight= and quiet= need a chart with one series")
    columns = zip(*(row[1:] for row in rows), strict=True)
    series = tuple(
        (name, tuple(parse_value(cell) for cell in column))
        for name, column in zip(names, columns, strict=True)
    )
    for name, values in series:
        if not any(values):
            raise ComponentError(f"the column '{name}' holds no number")
    title, unit = spec.attrs.get("title", ""), spec.attrs.get("unit", "")
    marks = _mark(spec, "base"), _mark(spec, "target")
    chart = BarChart(categories, series, title, unit, looks, *marks)
    _check_marks(chart)
    return chart


# The chart part


def _text_properties(color: str, size: int) -> str:
    """Bold chart text in the theme font, never wrapped as LibreOffice would do with a name."""
    run = f'<a:defRPr sz="{size}" b="1">{fill(color)}<a:latin typeface="+mn-lt"/></a:defRPr>'
    body = f'<a:bodyPr wrap="none"/><a:lstStyle/><a:p><a:pPr>{run}</a:pPr></a:p>'
    return f"<c:txPr>{body}</c:txPr>"


class Look(NamedTuple):
    """How one value label is written; the most common look is that of the whole series."""

    code: str
    color: str
    place: str = "outEnd"
    named: bool = False

    def xml(self, size: int) -> str:
        """What one label or all labels of a series share, in the schema's order."""
        separator = f"<c:separator>{_SEPARATOR}</c:separator>" if self.named else ""
        return (
            f'<c:numFmt formatCode={quoteattr(self.code)} sourceLinked="0"/>'
            "<c:spPr><a:noFill/><a:ln><a:noFill/></a:ln></c:spPr>"
            f"{_text_properties(self.color, size)}"
            f'<c:dLblPos val="{self.place}"/><c:showLegendKey val="0"/><c:showVal val="1"/>'
            f'<c:showCatName val="0"/><c:showSerName val="{int(self.named)}"/>'
            f'<c:showPercent val="0"/><c:showBubbleSize val="0"/>{separator}'
        )


class Plot(NamedTuple):
    """Where the bars stand."""

    frame: Box
    end: float
    """The value at the right edge of *frame*."""
    size: int
    """The size of the values."""

    def at(self, value: float) -> int:
        """The x of *value*."""
        return self.frame.x + round(value / self.end * self.frame.cx)


def _label_width(chart: BarChart, index: int, row: int, size: int) -> int:
    return measure(chart.label(index, row), Style(size, "", bold=True)) + VALUE_GAP


def _look(chart: BarChart, index: int, row: int, plot: Plot) -> Look | None:
    """How the value of one bar is written, None at a gap."""
    value, tone = chart.series[index][1][row], chart.tone
    if value is None:
        return None
    code = value.number_format(chart.unit)
    if chart.target:
        # Beside a bar that stays under its target, the value would stand on the line.
        end, target = plot.at(value.number), plot.at(chart.target.value.number)
        width = _label_width(chart, index, row, plot.size)
        if end <= target and width <= end - plot.frame.x:
            return Look(code, chart.rows.look(chart.categories[row]).ink, "inEnd")
        if end <= target <= end + width:
            raise ComponentError(f"the value of '{chart.categories[row]}' stands on the target")
    return Look(code, tone.strong, named=chart.names(index, row))


def _labels_xml(chart: BarChart, index: int, plot: Plot) -> str:
    """The labels of a series; a point that looks unlike the others is written apart."""
    looks = [_look(chart, index, row, plot) for row in range(len(chart.categories))]
    usual = Counter(look for look in looks if look and not look.named).most_common(1)
    shared = usual[0][0] if usual else next(filter(None, looks))
    apart = "".join(
        f'<c:dLbl><c:idx val="{row}"/>{look.xml(plot.size)}</c:dLbl>'
        for row, look in enumerate(looks)
        if look and look != shared
    )
    return f"<c:dLbls>{apart}{shared.xml(plot.size)}</c:dLbls>"


def _cached(texts: Sequence[str | None]) -> str:
    """The values a renderer shows without opening the workbook."""
    points = "".join(
        f'<c:pt idx="{i}"><c:v>{escape(text)}</c:v></c:pt>'
        for i, text in enumerate(texts)
        if text is not None
    )
    return f'<c:ptCount val="{len(texts)}"/>{points}'


def _series_xml(chart: BarChart, index: int, name: str, paint: str, dressed: str) -> str:
    """One ``<c:ser>``, *dressed* with what stands between its paint and its data."""
    column, last = chr(ord("B") + index), len(chart.categories) + 1
    values = [value and exact(value.number) for value in _columns(chart)[index][1]]
    return (
        f'<c:ser><c:idx val="{index}"/><c:order val="{index}"/>'
        f"<c:tx><c:strRef><c:f>Sheet1!${column}$1</c:f>"
        f"<c:strCache>{_cached([name])}</c:strCache></c:strRef></c:tx>"
        f'<c:spPr>{paint}</c:spPr><c:invertIfNegative val="0"/>{dressed}'
        f"<c:cat><c:strRef><c:f>Sheet1!$A$2:$A${last}</c:f>"
        f"<c:strCache>{_cached(chart.categories)}</c:strCache></c:strRef></c:cat>"
        f"<c:val><c:numRef><c:f>Sheet1!${column}$2:${column}${last}</c:f><c:numCache>"
        f"<c:formatCode>General</c:formatCode>{_cached(values)}</c:numCache></c:numRef></c:val>"
        "</c:ser>"
    )


def _columns(chart: BarChart) -> tuple[Series, ...]:
    """The series of the table, and the base that lies over the start of every bar."""
    if chart.base is None:
        return chart.series
    values = chart.series[0][1]
    return *chart.series, (chart.base.name or "Base", tuple(v and chart.base.value for v in values))


def _all_series(chart: BarChart, plot: Plot) -> str:
    """Every ``<c:ser>`` with its cached values and direct labels."""
    tone, out = chart.tone, []
    for index, (name, _) in enumerate(chart.series):
        paint = second_paint(tone) if index else chart.rows.look().paint
        own = [
            chart.rows.look(category).paint if not index else paint for category in chart.categories
        ]
        marked = "".join(
            f'<c:dPt><c:idx val="{row}"/><c:invertIfNegative val="0"/><c:bubble3D val="0"/>'
            f"<c:spPr>{each}</c:spPr></c:dPt>"
            for row, each in enumerate(own)
            if each != paint
        )
        labels = _labels_xml(chart, index, plot)
        out.append(_series_xml(chart, index, name, paint, marked + labels))
    if chart.base:
        out.append(_series_xml(chart, 1, _columns(chart)[1][0], base_paint(tone), ""))
    return "".join(out)


def _axes(end: float) -> str:
    """Two hidden axes: text boxes name the rows, and every bar has its value."""
    ticks = (
        '<c:numFmt formatCode="General" sourceLinked="0"/><c:majorTickMark val="none"/>'
        '<c:minorTickMark val="none"/><c:tickLblPos val="nextTo"/>'
    )
    return (
        '<c:catAx><c:axId val="1"/><c:scaling><c:orientation val="maxMin"/></c:scaling>'
        f'<c:delete val="1"/><c:axPos val="l"/>{ticks}<c:crossAx val="2"/>'
        '<c:crosses val="autoZero"/><c:auto val="0"/><c:lblAlgn val="ctr"/>'
        '<c:lblOffset val="100"/><c:noMultiLvlLbl val="1"/></c:catAx>'
        '<c:valAx><c:axId val="2"/><c:scaling><c:orientation val="minMax"/>'
        f'<c:max val="{exact(end)}"/><c:min val="0"/></c:scaling>'
        f'<c:delete val="1"/><c:axPos val="t"/>{ticks}<c:crossAx val="1"/>'
        '<c:crosses val="autoZero"/><c:crossBetween val="between"/></c:valAx>'
    )


def used_height(chart: BarChart, cy: int) -> int:
    """How much of *cy* the bars take before they stand too far apart."""
    return min(cy, round(len(chart.categories) * MAX_BAR * (len(chart.series) + GAP_MAX)))


def gap_width(chart: BarChart, cy: int) -> int:
    """The gap between categories, in percent of a bar, that keeps bars slim in *cy*."""
    slot = cy / len(chart.categories)
    return max(round(GAP_MIN * 100), min(500, round((slot / MAX_BAR - len(chart.series)) * 100)))


def _value_size(chart: BarChart, cy: int) -> int:
    """The largest size at which the values of neighbouring bars do not touch."""
    each = cy / len(chart.categories) / (len(chart.series) + gap_width(chart, cy) / 100)
    return next((size for size in VALUE_SIZES if points(size / 100 * 1.1) <= each), VALUE_SIZES[-1])


def plot_bars(chart: BarChart, frame: Box) -> Plot:
    """The scale at which the longest bar ends inside *frame*, with its label behind it."""
    size, end = _value_size(chart, frame.cy), chart.longest()
    for index, (_, values) in enumerate(chart.series):
        for row, value in enumerate(values):
            if value is None:
                continue
            label = _label_width(chart, index, row, size)
            if label > frame.cx * 0.8:
                raise ComponentError(f"the chart is too narrow for '{chart.label(index, row)}'")
            if not chart.target or value.number > chart.target.value.number:
                end = max(end, value.number * frame.cx / (frame.cx - label))
    return Plot(frame, end, size)


def chart_xml(chart: BarChart, plot: Plot) -> str:
    """The ``ppt/charts/chartN.xml`` part of a chart whose bars fill their frame."""
    layout = (
        '<c:layout><c:manualLayout><c:layoutTarget val="inner"/><c:xMode val="edge"/>'
        '<c:yMode val="edge"/><c:x val="0"/><c:y val="0"/><c:w val="1"/><c:h val="1"/>'
        "</c:manualLayout></c:layout>"
    )
    return (
        f'{XML_HEAD}<c:chartSpace xmlns:c="{CHART_NS}" xmlns:a="{_DRAWING_NS}" '
        f'xmlns:r="{REL_NS}"><c:roundedCorners val="0"/>'
        f'<c:chart><c:autoTitleDeleted val="1"/><c:plotArea>{layout}'
        '<c:barChart><c:barDir val="bar"/><c:grouping val="clustered"/><c:varyColors val="0"/>'
        f"{_all_series(chart, plot)}"
        f'<c:gapWidth val="{gap_width(chart, plot.frame.cy)}"/>'
        f'<c:overlap val="{100 if chart.base else -round(BAR_SPACE * 100)}"/>'
        f'<c:axId val="1"/><c:axId val="2"/></c:barChart>{_axes(plot.end)}</c:plotArea>'
        '<c:plotVisOnly val="1"/><c:dispBlanksAs val="gap"/></c:chart>'
        f"{_text_properties(chart.tone.strong, plot.size)}"
        '<c:externalData r:id="rId1"><c:autoUpdate val="0"/></c:externalData></c:chartSpace>'
    )


def sheet(chart: BarChart) -> bytes:
    """The chart's table as a workbook."""
    columns = ((name, *(v and v.number for v in values)) for name, values in _columns(chart))
    return workbook([("", *chart.categories), *columns])


def _add_parts(chart: BarChart, plot: Plot, context: Context) -> str:
    """Put the chart and its workbook into the deck and return the frame that shows them."""
    parts = context.parts
    number = 1 + sum(name.startswith("ppt/charts/chart") for name in parts.added)
    data, part = f"chart{number}.xlsx", f"ppt/charts/chart{number}.xml"
    parts.added[part] = chart_xml(chart, plot).encode()
    parts.added[f"ppt/charts/_rels/chart{number}.xml.rels"] = relationships(
        [("package", f"../embeddings/{data}")]
    ).encode()
    parts.added[f"ppt/embeddings/{data}"] = sheet(chart)
    declare_default(parts, "xlsx", f"{SHEET_TYPE}.sheet")
    declare_part(parts, part, _CHART_TYPE)
    rel_id = relate(parts, context.slide, "chart", f"../charts/chart{number}.xml")
    content = f'<c:chart xmlns:c="{CHART_NS}" xmlns:r="{REL_NS}" r:id="{rel_id}"/>'
    frame = graphic_frame(f"Bars {number}", chart.alt_text(), plot.frame, CHART_NS, content)
    # The lock would keep the chart out of its group.
    return frame.replace('<a:graphicFrameLocks noGrp="1"/>', "")


def _bar(chart: BarChart, index: int, row: int, plot: Plot) -> Box:
    """The place of one bar, where PowerPoint would draw it in the chart."""
    slot, count = plot.frame.cy / len(chart.categories), len(chart.series)
    gap = gap_width(chart, plot.frame.cy) / 100
    thick = slot / (count + BAR_SPACE * (count - 1) + gap)
    top = plot.frame.y + slot * row + thick * (gap / 2 + index * (1 + BAR_SPACE))
    value = chart.series[index][1][row]
    right = plot.at(value.number) if value else plot.frame.x
    return Box(plot.frame.x, round(top), right - plot.frame.x, round(thick))


def _bar_shapes(chart: BarChart, index: int, row: int, plot: Plot) -> list[str]:
    """One bar, the base over its start, and its value; nothing at a gap."""
    look = _look(chart, index, row, plot)
    if look is None:
        return []
    bar, category = _bar(chart, index, row, plot), chart.categories[row]
    paint = second_paint(chart.tone) if index else chart.rows.look(category).paint
    shapes = [_painted(f"Bar {category}", bar, paint)]
    if chart.base:
        base = bar._replace(cx=plot.at(chart.base.value.number) - bar.x)
        shapes.append(_painted(f"Base {category}", base, base_paint(chart.tone)))
    text, style = chart.label(index, row), Style(plot.size, look.color, bold=True)
    inside = look.place == "inEnd"
    start = bar.right - VALUE_GAP // 2 if inside else bar.right + VALUE_GAP // 2
    baseline = middle_baseline(bar.y + bar.cy // 2, plot.size)
    align = "r" if inside else "l"
    shapes.append(text_at(f"Value {category}", start, baseline, text, style, align=align))
    return shapes


def _painted(name: str, box: Box, paint: str) -> str:
    """A rectangle in a *paint* that holds its fill and its line."""
    return rectangle(name, box, paint, "")


def drawn_bars(chart: BarChart, plot: Plot) -> str:
    """The bars as shapes, for programs that show a chart's hidden axes."""
    shapes = [
        each
        for row in range(len(chart.categories))
        for index in range(len(chart.series))
        for each in _bar_shapes(chart, index, row, plot)
    ]
    return group("Bars", plot.frame, shapes, chart.alt_text())


# What stands around the bars


def _name(cell: Item, tone: Tone, size: int, *, strong: bool) -> list[Paragraph]:
    """The name of a row, and small under it what follows its bold head."""
    if _has_note(cell):
        return [
            Paragraph(cell.head, Style(size, tone.strong, bold=True, pitch=1.15)),
            Paragraph(cell.body, Style(min(size, NOTE), tone.muted, pitch=1.2)),
        ]
    return [Paragraph(cell.runs, Style(size, tone.strong, bold=strong, pitch=1.15))]


def _names(chart: BarChart, cells: Sequence[Item], box: Box, cy: int) -> tuple[list[str], int]:
    """The names of the rows at the left of *box*, one in every *cy*, and their width."""

    def named(size: int) -> list[list[Paragraph]]:
        return [
            _name(cell, chart.tone, size, strong=chart.strong(row))
            for row, cell in enumerate(cells)
        ]

    def width(size: int) -> int:
        lines = (measure(runs, style) for texts in named(size) for runs, style, _ in texts)
        return min(max(lines) + NAME_SLACK, round(box.cx * NAMES_MAX))

    def fits(size: int) -> bool:
        needed = [text_height(texts, width(size)) for texts in named(size)]
        return all(each is not None and each + ROW_GAP <= cy for each in needed)

    def on_one_line(size: int) -> bool:
        return all(
            measure(runs, style) <= width(size) for texts in named(size) for runs, style, _ in texts
        ) and fits(size)

    size = largest(NAME_MAX, NOTE, on_one_line) or largest(NAME_MAX, NAME_MIN, fits)
    if size is None:
        longest = max(chart.categories, key=len)
        raise ComponentError(
            f"the name '{longest}' does not fit its row; shorten it or give the chart more height"
        )
    column = Box(box.x, box.y, width(size), cy)
    shapes = [
        text_box(f"Name {plain(cell.runs)}", column._replace(y=box.y + n * cy), text, anchor="ctr")
        for n, (cell, text) in enumerate(zip(cells, named(size), strict=True))
    ]
    return shapes, column.cx


def _marks(chart: BarChart, plot: Plot, area: Box) -> list[str]:
    """The name of the base over its part of the bars, or the target's line with its name."""
    mark = chart.base or chart.target
    if mark is None:
        return []
    tone, style = chart.tone, Style(MARK_SIZE, chart.tone.strong, bold=True, pitch=1.2)
    baseline, text = area.y + style.ascent, mark.text(chart.unit)
    if measure(text, style) > (plot.frame.cx if chart.base else area.cx):
        raise ComponentError(f"'{mark.name}' is wider than the chart; shorten it")
    if chart.base:
        return [text_at("Base", plot.frame.x, baseline, text, style)] if mark.name else []
    x, half = plot.at(mark.value.number), measure(text, style) // 2
    middle = max(area.x + half, min(x, area.right - half))
    ends = (x, plot.frame.y - points(2)), (x, plot.frame.bottom)
    return [
        # A light edge keeps the line visible on a dark bar.
        line("Target edge", *ends, stroke(tone.background, 4)),
        line("Target line", *ends, stroke(tone.strong, 1.8)),
        text_at("Target", middle, baseline, text, style, align="ctr"),
    ]


def draw(spec: Spec, box: Box, context: Context) -> Drawn:
    """The title, and under it the names of the rows beside a native chart."""
    if "stack" in spec.marks:
        return draw_stack_bar(spec, box, context)
    spec.holds(Table)
    spec.takes("title", "unit", "highlight", "quiet", "base", "target", ".stack")
    chart = parse_chart(spec, context.tone)
    heading, area = draw_heading(chart.title, box, context)
    top = MARK_ROOM if chart.target or (chart.base and chart.base.name) else 0
    if area.cy <= 2 * top:
        raise ComponentError("the chart needs more height")
    rows = area._replace(y=area.y + top, cy=used_height(chart, area.cy - top))
    cells = [row[0] for row in spec.table().rows]
    names, cx = _names(chart, cells, rows, rows.cy // len(cells))
    start = cx + NAME_GAP if cx else 0
    plot = plot_bars(chart, rows._replace(x=rows.x + start, cx=rows.cx - start))
    used = area._replace(cy=top + rows.cy)
    bars = drawn_bars(chart, plot) if context.drawn_charts else _add_parts(chart, plot, context)
    shapes = [*names, bars, *_marks(chart, plot, area)]
    figure = group(f"Chart {chart.title}".strip(), used, shapes)
    return Drawn([*heading, figure], used.bottom - box.y)
