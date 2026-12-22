"""Draw a Markdown table as a native PowerPoint table in the brand's colours."""

from __future__ import annotations

import sys
from pathlib import Path

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.drawing import (  # noqa: E402
    BOLD_ADVANCE,
    SIZE_STEP,
    TEXT_ADVANCE,
    Box,
    ComponentError,
    Drawn,
    Run,
    graphic_frame,
    line_height,
    paragraph,
    positive,
    runs_xml,
    scheme_fill,
    wrapped_lines,
)

TABLE_NS = "http://schemas.openxmlformats.org/drawingml/2006/table"
CELL_X, CELL_Y = 91440, 45720
TEXT_MAX, TEXT_MIN = 1400, 1050
MAX_ROW_GROWTH = 1.35


def column_widths(spec: dict, cx: int) -> list[int]:
    """Column widths from ``widths=``, else from each column's longest cell."""
    table = [spec["header"], *spec["rows"]]
    if given := spec["attrs"].get("widths"):
        weights = [positive({"widths": part}, "widths") for part in given.split(",")]
        if len(weights) != len(spec["header"]):
            raise ComponentError(f"widths={given} does not name {len(spec['header'])} columns")
    else:
        weights = [max(8, min(40, max(map(len, column)))) for column in zip(*table, strict=True)]
    return [int(cx * weight / sum(weights)) for weight in weights]


def _row_heights(table: list[list[str]], widths: list[int], size: int) -> list[int] | None:
    """The height every row needs at *size*, or None when a word would break."""
    heights: list[int] = []
    for number, row in enumerate(table):
        lines = [
            wrapped_lines(
                cell, size, cx - 2 * CELL_X, TEXT_ADVANCE if number and column else BOLD_ADVANCE
            )
            for column, (cell, cx) in enumerate(zip(row, widths, strict=True))
        ]
        if None in lines:
            return None
        heights.append(max([1, *filter(None, lines)]) * line_height(size) + 2 * CELL_Y)
    return heights


def fit_table(table: list[list[str]], widths: list[int], cy: int) -> tuple[int, list[int]]:
    """(text size, row heights) of the largest text that fits *cy*."""
    for size in range(TEXT_MAX, TEXT_MIN - 1, -SIZE_STEP):
        heights = _row_heights(table, widths, size)
        if heights is not None and sum(heights) <= cy:
            growth = min(MAX_ROW_GROWTH, cy / sum(heights))
            return size, [round(height * growth) for height in heights]
    raise ComponentError(f"the table '{table[0][0]}' does not fit; use fewer rows or shorter cells")


def _cell(text: str, size: int, *, head: bool, first: bool, fill: str) -> str:
    """One cell; the header is white on dark, the first column bold."""
    color = "lt1" if head else "dk1"
    runs = runs_xml([Run(text, bold=head or first)], size, color, color) if text else ""
    borders = "".join(f"<a:{side}><a:noFill/></a:{side}>" for side in ("lnL", "lnR", "lnT", "lnB"))
    margins = f'marL="{CELL_X}" marR="{CELL_X}" marT="{CELL_Y}" marB="{CELL_Y}"'
    return (
        f"<a:tc><a:txBody><a:bodyPr/><a:lstStyle/>{paragraph(runs)}</a:txBody>"
        f'<a:tcPr {margins} anchor="ctr">{borders}{fill}</a:tcPr></a:tc>'
    )


def draw_table(spec: dict, box: Box) -> Drawn:
    """A header row on the deep accent, then rows striped in the soft one."""
    table = [spec["header"], *spec["rows"]]
    widths = column_widths(spec, box.cx)
    size, heights = fit_table(table, widths, box.cy)
    rows: list[str] = []
    for number, (row, height) in enumerate(zip(table, heights, strict=True)):
        stripe = "accent6" if number % 2 else "lt1"
        fill = scheme_fill("accent3" if number == 0 else stripe)
        cells = "".join(
            _cell(text, size, head=number == 0, first=column == 0, fill=fill)
            for column, text in enumerate(row)
        )
        rows.append(f'<a:tr h="{height}">{cells}</a:tr>')
    grid = "".join(f'<a:gridCol w="{width}"/>' for width in widths)
    content = (
        f'<a:tbl><a:tblPr firstRow="1" bandRow="1"/><a:tblGrid>{grid}</a:tblGrid>'
        f"{''.join(rows)}</a:tbl>"
    )
    used = sum(heights)
    alt = f"Table with the columns {', '.join(filter(None, spec['header']))}"
    frame = graphic_frame("Table", alt, box._replace(cy=used), TABLE_NS, content)
    return Drawn([frame], used)
