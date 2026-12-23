"""Draw a Markdown table as a native PowerPoint table in the brand's colours."""

from __future__ import annotations

import sys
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
    paragraph_xml,
    wrap,
)

TABLE_NS = "http://schemas.openxmlformats.org/drawingml/2006/table"
CELL_X, CELL_Y = points(12), points(4)
TEXT_MAX, TEXT_MIN = 1400, 1050
MAX_ROW_GROWTH = 1.5


def column_widths(spec: Spec, cx: int) -> list[int]:
    """Column widths from ``widths=``, else from each column's longest cell."""
    table = spec.table().texts()
    if given := spec.attrs.get("widths"):
        weights = [positive({"widths": part}, "widths") for part in given.split(",")]
        if len(weights) != len(table[0]):
            raise ComponentError(f"widths={given} does not name {len(table[0])} columns")
    else:
        weights = [max(8, min(40, max(map(len, column)))) for column in zip(*table, strict=True)]
    return [int(cx * weight / sum(weights)) for weight in weights]


def _style(tone: Tone, size: int, row: int, column: int) -> Style:
    """Quiet heads, a bold first column, plain values."""
    if row == 0:
        return Style(min(size, 1200), tone.muted, pitch=1.2, code=tone.muted)
    style = body_style(tone, size)
    return Style(size, tone.strong, bold=column == 0, pitch=1.2, code=style.code)


Rows = list[tuple[Item, ...]]


def _row_heights(rows: Rows, widths: list[int], tone: Tone, size: int) -> list[int] | None:
    """The height every row needs at *size*, or None when a word would break."""
    heights: list[int] = []
    for number, row in enumerate(rows):
        tallest = 0
        for column, (cell, cx) in enumerate(zip(row, widths, strict=True)):
            style = _style(tone, size, number, column)
            lines = wrap(cell.runs, style, cx - CELL_X)
            if lines is None:
                return None
            tallest = max(tallest, max(1, len(lines)) * style.line)
        heights.append(tallest + 2 * CELL_Y)
    return heights


def fit_table(rows: Rows, widths: list[int], tone: Tone, cy: int) -> tuple[int, list[int]]:
    """(text size, row heights) of the largest text that fits *cy*."""
    for size in range(TEXT_MAX, TEXT_MIN - 1, -SIZE_STEP):
        heights = _row_heights(rows, widths, tone, size)
        if heights is not None and sum(heights) <= cy:
            growth = min(MAX_ROW_GROWTH, cy / sum(heights))
            return size, [round(height * growth) for height in heights]
    name = rows[0][0].text
    raise ComponentError(f"the table '{name}' does not fit; use fewer rows or shorter cells")


def _cell(cell: Item, style: Style, tone: Tone, *, ruled: bool) -> str:
    """One cell without a fill, with a hairline under it but in the last row."""
    text = paragraph_xml(Paragraph(cell.runs, style))
    rule = stroke(tone.line, 1).replace("a:ln ", "a:lnB ").replace("</a:ln>", "</a:lnB>")
    sides = "".join(f"<a:{side}><a:noFill/></a:{side}>" for side in ("lnL", "lnR", "lnT"))
    borders = sides + (rule if ruled else "<a:lnB><a:noFill/></a:lnB>")
    margins = f'marL="0" marR="{CELL_X}" marT="{CELL_Y}" marB="{CELL_Y}"'
    return (
        f"<a:tc><a:txBody><a:bodyPr/><a:lstStyle/>{text}</a:txBody>"
        f'<a:tcPr {margins} anchor="ctr">{borders}<a:noFill/></a:tcPr></a:tc>'
    )


def draw(spec: Spec, box: Box, context: Context) -> Drawn:
    """Rows between hairlines, the first column bold."""
    spec.holds(Table)
    spec.takes("widths")
    table = spec.table()
    rows = [table.header, *table.rows]
    widths = column_widths(spec, box.cx)
    size, heights = fit_table(rows, widths, context.tone, box.cy)
    body = "".join(
        f'<a:tr h="{height}">'
        + "".join(
            _cell(
                cell,
                _style(context.tone, size, number, column),
                context.tone,
                ruled=number < len(rows) - 1,
            )
            for column, cell in enumerate(row)
        )
        + "</a:tr>"
        for number, (row, height) in enumerate(zip(rows, heights, strict=True))
    )
    grid = "".join(f'<a:gridCol w="{width}"/>' for width in widths)
    content = f'<a:tbl><a:tblPr firstRow="1"/><a:tblGrid>{grid}</a:tblGrid>{body}</a:tbl>'
    used = sum(heights)
    alt = f"Table with the columns {', '.join(cell.text for cell in table.header if cell.text)}"
    frame = graphic_frame("Table", alt, box._replace(cy=used), TABLE_NS, content)
    return Drawn([frame], used)
