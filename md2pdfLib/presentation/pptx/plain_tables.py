"""Give a Markdown table that stands outside ``::: table`` the same quiet look."""

from __future__ import annotations

import re
import sys
from pathlib import Path

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.content import Item, Run  # noqa: E402
from md2pdfLib.presentation.pptx.geometry import Box  # noqa: E402
from md2pdfLib.presentation.pptx.plain_text import P_RE, text_runs  # noqa: E402
from md2pdfLib.presentation.pptx.pptx_common import RPR_RE, sized_runs  # noqa: E402
from md2pdfLib.presentation.pptx.slide_xml import recolor  # noqa: E402
from md2pdfLib.presentation.pptx.tables import (  # noqa: E402
    CELL_X,
    cell_properties,
    cell_style,
    column_widths,
    fit_table,
)
from md2pdfLib.presentation.pptx.tones import Tone  # noqa: E402
from md2pdfLib.presentation.pptx.typeset import Paragraph, Style, settled  # noqa: E402

_ROW_RE = re.compile(r"<a:tr\b[^>]*>(.*?)</a:tr>", re.S)
_CELL_RE = re.compile(r"<a:tc>(.*?)</a:tc>", re.S)
_TABLE_RE = re.compile(r"<a:tbl>.*?</a:tbl>", re.S)
_FRAME_RE = re.compile(r"<p:xfrm>.*?</p:xfrm>", re.S)


def _item(cell: str) -> Item:
    """The text of one ``<a:tc>``, each paragraph on a line of its own."""
    runs: list[Run] = []
    for paragraph in P_RE.findall(cell):
        runs += [Run("\n"), *text_runs(paragraph)] if runs else text_runs(paragraph)
    return Item(tuple(runs))


def _bold(text: str) -> str:
    """Every run of *text* bold."""
    return RPR_RE.sub(
        lambda m: m.group(0) if ' b="' in m.group(1) else f'<a:rPr{m.group(1)} b="1"{m.group(2)}>',
        text,
    )


def _cell(cell: str, cx: int, style: Style, tone: Tone, *, above: bool, below: bool) -> str:
    """One cell of a column *cx* wide, its text and links as pandoc wrote them."""
    text = "".join(P_RE.findall(cell)) or "<a:p/>"
    text = recolor(sized_runs(_bold(text) if style.bold else text, style.size), style.color)
    right = CELL_X
    if 'algn="r"' not in text and 'algn="ctr"' not in text:
        used = settled([Paragraph(_item(cell).runs, style)], cx - CELL_X)
        right = max(0, cx - used)
    properties = cell_properties(tone, right, above=above, below=below)
    return f"<a:tc><a:txBody><a:bodyPr/><a:lstStyle/>{text}</a:txBody>{properties}</a:tc>"


def set_table(frame: str, box: Box, tone: Tone) -> tuple[str, int]:
    """Table *frame* at the top of *box* in the look of ``::: table``, and its height."""
    cells = [_CELL_RE.findall(row) for row in _ROW_RE.findall(frame)]
    rows = [[_item(cell) for cell in row] for row in cells]
    # Without a head the first row is a row like the others.
    first = 0 if 'firstRow="1"' in frame else 1
    widths = column_widths([[item.text for item in row] for row in rows], box.cx)
    size, heights = fit_table(rows, widths, tone, box.cy, first=first)
    body = "".join(
        f'<a:tr h="{height}">'
        + "".join(
            _cell(
                cell,
                cx,
                cell_style(tone, size, number + first, column, rows[number][column]),
                tone,
                above=number > 0,
                below=number < len(rows) - 1,
            )
            for column, (cell, cx) in enumerate(zip(row, widths, strict=True))
        )
        + "</a:tr>"
        for number, (row, height) in enumerate(zip(cells, heights, strict=True))
    )
    grid = "".join(f'<a:gridCol w="{width}"/>' for width in widths)
    head = 1 - first
    table = f'<a:tbl><a:tblPr firstRow="{head}"/><a:tblGrid>{grid}</a:tblGrid>{body}</a:tbl>'
    used = sum(heights)
    placed = (
        f'<p:xfrm><a:off x="{box.x}" y="{box.y}"/><a:ext cx="{sum(widths)}" cy="{used}"/></p:xfrm>'
    )
    # Literal, as re.sub would read a backslash in the text.
    return _FRAME_RE.sub(placed, _TABLE_RE.sub(lambda _: table, frame, count=1), count=1), used
