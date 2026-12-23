"""The workbook behind a chart: what PowerPoint opens for Edit Data."""

from __future__ import annotations

import io
import sys
import zipfile
from collections.abc import Sequence
from pathlib import Path
from xml.sax.saxutils import escape

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.package import REL_NS  # noqa: E402
from md2pdfLib.presentation.pptx.pptx_common import CONTENT_TYPES  # noqa: E402

_PACKAGE_NS = "http://schemas.openxmlformats.org/package/2006"
_SHEET_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
SHEET_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml"
XML_HEAD = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'

Cell = str | float | None


def exact(value: float) -> str:
    """*value* with all its digits, and without the noise of binary fractions."""
    return f"{value:.15g}"


def relationships(entries: Sequence[tuple[str, str]]) -> str:
    """A ``.rels`` part from (type, target) pairs, numbered from rId1."""
    rels = "".join(
        f'<Relationship Id="rId{i}" Type="{REL_NS}/{kind}" Target="{target}"/>'
        for i, (kind, target) in enumerate(entries, 1)
    )
    return f'{XML_HEAD}<Relationships xmlns="{_PACKAGE_NS}/relationships">{rels}</Relationships>'


def _cell(ref: str, value: Cell) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return f'<c r="{ref}" t="inlineStr"><is><t>{escape(value)}</t></is></c>'
    return f'<c r="{ref}"><v>{exact(value)}</v></c>'


def workbook(columns: Sequence[Sequence[Cell]]) -> bytes:
    """The smallest workbook PowerPoint opens, *columns* side by side on its one sheet."""
    rows = "".join(
        f'<row r="{r}">{"".join(_cell(f"{chr(65 + c)}{r}", v) for c, v in enumerate(row))}</row>'
        for r, row in enumerate(zip(*columns, strict=True), 1)
    )
    types = (
        f'{XML_HEAD}<Types xmlns="{_PACKAGE_NS}/content-types">'
        '<Default Extension="rels" '
        'ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        f'<Override PartName="/xl/workbook.xml" ContentType="{SHEET_TYPE}.sheet.main+xml"/>'
        '<Override PartName="/xl/worksheets/sheet1.xml" '
        f'ContentType="{SHEET_TYPE}.worksheet+xml"/>'
        "</Types>"
    )
    parts = {
        CONTENT_TYPES: types,
        "_rels/.rels": relationships([("officeDocument", "xl/workbook.xml")]),
        "xl/workbook.xml": (
            f'{XML_HEAD}<workbook xmlns="{_SHEET_NS}" xmlns:r="{REL_NS}"><sheets>'
            '<sheet name="Sheet1" sheetId="1" r:id="rId1"/></sheets></workbook>'
        ),
        "xl/_rels/workbook.xml.rels": relationships([("worksheet", "worksheets/sheet1.xml")]),
        "xl/worksheets/sheet1.xml": (
            f'{XML_HEAD}<worksheet xmlns="{_SHEET_NS}"><sheetData>{rows}</sheetData></worksheet>'
        ),
    }
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, payload in parts.items():
            archive.writestr(name, payload)
    return buffer.getvalue()
