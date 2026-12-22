"""Boxes, text fitting and themed shapes shared by the deck components."""

from __future__ import annotations

import sys
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import NamedTuple
from xml.sax.saxutils import escape, quoteattr

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.style_code import EMU_PER_POINT  # noqa: E402

EMU_PER_INCH = 914400
GAP = 109728  # 0.12in between neighbours

# Per-character advance of Roboto in em, rounded up so an estimate errs towards a smaller size.
TEXT_ADVANCE = 0.52
BOLD_ADVANCE = 0.56
LINE_HEIGHT = 1.2
SIZE_STEP = 50

# dedupe_shape_ids() renumbers repeats, so every added shape may start from one id.
SHAPE_ID = 9700


class ComponentError(Exception):
    """Raised when a component is malformed or its text does not fit its box."""


class Box(NamedTuple):
    """A rectangle on the slide, in EMU."""

    x: int
    y: int
    cx: int
    cy: int

    def columns(self, weights: Sequence[float], gap: int = GAP) -> list[Box]:
        """Split into side-by-side boxes in proportion to *weights*."""
        usable = self.cx - gap * (len(weights) - 1)
        boxes: list[Box] = []
        x = self.x
        for weight in weights:
            cx = int(usable * weight / sum(weights))
            boxes.append(Box(x, self.y, cx, self.cy))
            x += cx + gap
        return boxes


class Run(NamedTuple):
    """A stretch of text in one style."""

    text: str
    bold: bool = False
    code: bool = False


class Drawn(NamedTuple):
    """A component's shapes and the height they took."""

    shapes: list[str]
    cy: int


def positive(attrs: Mapping[str, str], key: str, default: float = 1) -> float:
    """The number a div's attribute *key* holds, refusing one no layout can use."""
    raw = attrs.get(key) or default
    try:
        value = float(raw)
    except ValueError as exc:
        raise ComponentError(f"{key}={raw} is no number") from exc
    if value <= 0:
        raise ComponentError(f"{key}={raw} must be above zero")
    return value


def scheme_fill(slot: str, alpha: int | None = None) -> str:
    """A solid fill from theme colour *slot*, with *alpha* in 1/1000 of a percent."""
    if alpha is None:
        return f'<a:solidFill><a:schemeClr val="{slot}"/></a:solidFill>'
    tint = f'<a:schemeClr val="{slot}"><a:alpha val="{alpha}"/></a:schemeClr>'
    return f"<a:solidFill>{tint}</a:solidFill>"


def parse_runs(raw: Iterable[dict]) -> tuple[Run, ...]:
    """The runs components.lua wrote as JSON objects."""
    return tuple(Run(r["text"], bool(r.get("bold")), bool(r.get("code"))) for r in raw)


def plain(runs: Iterable[Run]) -> str:
    """The text of *runs* without its styling."""
    return "".join(run.text for run in runs)


def text_width(text: str, size: int, advance: float = TEXT_ADVANCE) -> float:
    """Estimated width in EMU of *text* on one line at *size* hundredths of a point."""
    return len(text) * size / 100 * advance * EMU_PER_POINT


def line_height(size: int) -> int:
    """The height in EMU of one line at *size*."""
    return round(size / 100 * LINE_HEIGHT * EMU_PER_POINT)


def wrapped_lines(text: str, size: int, cx: int, advance: float = TEXT_ADVANCE) -> int | None:
    """Lines *text* takes in a box *cx* wide; None when a word would break across lines."""
    lines, used = 1, 0.0
    space = text_width(" ", size, advance)
    # Only a plain space breaks a line; str.split() would also cut at a non-breaking one.
    for word in filter(None, text.split(" ")):
        width = text_width(word, size, advance)
        if width > cx:
            return None
        if used and used + space + width > cx:
            lines, used = lines + 1, width
        else:
            used += width + (space if used else 0)
    return lines if text.strip() else 0


def runs_xml(runs: Iterable[Run], size: int, color: str, code_color: str) -> str:
    """The ``<a:r>`` elements of *runs*; code takes a colour, as its font may be missing."""
    out: list[str] = []
    for run in runs:
        weight = ' b="1"' if run.bold or run.code else ""
        fill = scheme_fill(code_color if run.code else color)
        out.append(
            f'<a:r><a:rPr lang="en-US" sz="{size}"{weight}>{fill}</a:rPr>'
            f"<a:t>{escape(run.text)}</a:t></a:r>"
        )
    return "".join(out)


def paragraph(content: str, *, align: str = "l", space_before: int = 0) -> str:
    """One paragraph without a bullet, *space_before* in hundredths of a point."""
    return (
        f'<a:p><a:pPr marL="0" indent="0" algn="{align}">'
        f'<a:lnSpc><a:spcPct val="100000"/></a:lnSpc>'
        f'<a:spcBef><a:spcPts val="{space_before}"/></a:spcBef><a:buNone/></a:pPr>{content}</a:p>'
    )


def body_properties(padding: int, anchor: str = "t") -> str:
    """Body properties with equal *padding* on every side and no automatic resizing."""
    insets = " ".join(f'{side}Ins="{padding}"' for side in "ltrb")
    return f'<a:bodyPr wrap="square" {insets} anchor="{anchor}"><a:noAutofit/></a:bodyPr>'


def group(name: str, box: Box, shapes: Iterable[str]) -> str:
    """Wrap *shapes* so they move as one object in PowerPoint."""
    frame = f'x="{box.x}" y="{box.y}"', f'cx="{box.cx}" cy="{box.cy}"'
    return (
        f'<p:grpSp><p:nvGrpSpPr><p:cNvPr id="{SHAPE_ID}" name={quoteattr(name)}/>'
        "<p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr><a:xfrm>"
        f"<a:off {frame[0]}/><a:ext {frame[1]}/><a:chOff {frame[0]}/><a:chExt {frame[1]}/>"
        f"</a:xfrm></p:grpSpPr>{''.join(shapes)}</p:grpSp>"
    )


def graphic_frame(name: str, alt: str, box: Box, uri: str, content: str) -> str:
    """A ``<p:graphicFrame>`` holding a chart or a table, with *alt* for screen readers."""
    return (
        f'<p:graphicFrame><p:nvGraphicFramePr><p:cNvPr id="{SHAPE_ID}" name={quoteattr(name)} '
        f"descr={quoteattr(alt)}/><p:cNvGraphicFramePr>"
        '<a:graphicFrameLocks noGrp="1"/></p:cNvGraphicFramePr><p:nvPr/></p:nvGraphicFramePr>'
        f'<p:xfrm><a:off x="{box.x}" y="{box.y}"/><a:ext cx="{box.cx}" cy="{box.cy}"/></p:xfrm>'
        f'<a:graphic><a:graphicData uri="{uri}">{content}</a:graphicData></a:graphic>'
        "</p:graphicFrame>"
    )
