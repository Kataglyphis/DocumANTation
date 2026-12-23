"""Draw a Markdown table as a native PowerPoint table in the brand's colours."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.content import Item, Spec, Table  # noqa: E402
from md2pdfLib.presentation.pptx.context import Context  # noqa: E402
from md2pdfLib.presentation.pptx.drawing import (  # noqa: E402
    ComponentError,
    Drawn,
    graphic_frame,
    positive,
    stroke,
)
from md2pdfLib.presentation.pptx.geometry import Box, points  # noqa: E402
from md2pdfLib.presentation.pptx.tones import Tone  # noqa: E402
from md2pdfLib.presentation.pptx.typeset import (  # noqa: E402
    SIZE_STEP,
    Paragraph,
    Style,
    body_style,
    set_text,
    small_text,
    wrap,
)

TABLE_NS = "http://schemas.openxmlformats.org/drawingml/2006/table"
CELL_X, CELL_Y = points(12), points(4)
TEXT_MAX, TEXT_MIN = 1400, 1050
MAX_ROW_GROWTH = 1.5
RULE = 0.75


def column_widths(texts: Sequence[Sequence[str]], cx: int, given: str = "") -> list[int]:
    """Column widths from *given* weights, else from each column's longest cell."""
    if given:
        weights = [positive({"widths": part}, "widths") for part in given.split(",")]
        if len(weights) != len(texts[0]):
            raise ComponentError(f"widths={given} does not name {len(texts[0])} columns")
    else:
        weights = [max(8, min(40, max(map(len, column)))) for column in zip(*texts, strict=True)]
    return [int(cx * weight / sum(weights)) for weight in weights]


def cell_style(tone: Tone, size: int, row: int, column: int) -> Style:
    """Quiet heads, a bold first column, plain values."""
    if row == 0:
        return Style(min(size, 1200), tone.muted, pitch=1.2, code=tone.muted)
    style = body_style(tone, size)
    return Style(size, tone.strong, bold=column == 0, pitch=1.2, code=style.code)


Rows = Sequence[Sequence[Item]]


def _row_heights(
    rows: Rows, widths: list[int], tone: Tone, size: int, first: int
) -> list[int] | None:
    """The height every row needs at *size*, or None when a word would break."""
    heights: list[int] = []
    for number, row in enumerate(rows, first):
        tallest = 0
        for column, (cell, cx) in enumerate(zip(row, widths, strict=True)):
            style = cell_style(tone, size, number, column)
            lines = wrap(cell.runs, style, cx - CELL_X)
            if lines is None:
                return None
            tallest = max(tallest, max(1, len(lines)) * style.line)
        heights.append(tallest + 2 * CELL_Y)
    return heights


def fit_table(
    rows: Rows, widths: list[int], tone: Tone, cy: int, *, first: int = 0
) -> tuple[int, list[int]]:
    """(text size, row heights) of the largest text that fits *cy*; row 0 is the head.

    A table without a head has 1 as its *first* row.
    """
    for size in range(TEXT_MAX, TEXT_MIN - 1, -SIZE_STEP):
        heights = _row_heights(rows, widths, tone, size, first)
        if heights is not None and sum(heights) <= cy:
            growth = min(MAX_ROW_GROWTH, cy / sum(heights))
            return size, [round(height * growth) for height in heights]
    name = rows[0][0].text
    raise ComponentError(f"the table '{name}' does not fit; use fewer rows or shorter cells")


def cell_properties(tone: Tone, right: int, *, above: bool, below: bool) -> str:
    """A cell without a fill, with a hairline *above* and *below* it where another row is."""
    # Neighbouring cells both describe their common edge, and an empty one hides the other's line.
    sides = {"lnL": False, "lnR": False, "lnT": above, "lnB": below}
    borders = "".join(
        stroke(tone.line, RULE).replace("a:ln ", f"a:{side} ").replace("</a:ln>", f"</a:{side}>")
        if ruled
        else f"<a:{side}><a:noFill/></a:{side}>"
        for side, ruled in sides.items()
    )
    margins = f'marL="0" marR="{right}" marT="{CELL_Y}" marB="{CELL_Y}"'
    return f'<a:tcPr {margins} anchor="ctr">{borders}<a:noFill/></a:tcPr>'


def _cell(cell: Item, cx: int, style: Style, tone: Tone, *, above: bool, below: bool) -> str:
    """One cell of a column *cx* wide."""
    text, used = set_text([Paragraph(cell.runs, style)], cx - CELL_X)
    properties = cell_properties(tone, max(0, cx - used), above=above, below=below)
    return f"<a:tc><a:txBody><a:bodyPr/><a:lstStyle/>{text}</a:txBody>{properties}</a:tc>"


def draw(spec: Spec, box: Box, context: Context) -> Drawn:
    """Rows between hairlines, the first column bold."""
    spec.holds(Table)
    spec.takes("widths")
    table, tone = spec.table(), context.tone
    rows = [table.header, *table.rows]
    widths = column_widths(table.texts(), box.cx, spec.attrs.get("widths", ""))
    size, heights = fit_table(rows, widths, tone, box.cy)

    def row_xml(number: int) -> str:
        cells = "".join(
            _cell(
                cell,
                cx,
                cell_style(tone, size, number, column),
                tone,
                above=number > 0,
                below=number < len(rows) - 1,
            )
            for column, (cell, cx) in enumerate(zip(rows[number], widths, strict=True))
        )
        return f'<a:tr h="{heights[number]}">{cells}</a:tr>'

    grid = "".join(f'<a:gridCol w="{width}"/>' for width in widths)
    body = "".join(map(row_xml, range(len(rows))))
    content = f'<a:tbl><a:tblPr firstRow="1"/><a:tblGrid>{grid}</a:tblGrid>{body}</a:tbl>'
    used = sum(heights)
    alt = f"Table with the columns {', '.join(cell.text for cell in table.header if cell.text)}"
    frame = graphic_frame("Table", alt, box._replace(cy=used), TABLE_NS, content)
    return Drawn([frame], used, notes=small_text(size))
