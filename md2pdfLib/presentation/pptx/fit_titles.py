"""Set a slide's title: large when short, on two lines when long."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import NamedTuple

# Import as a package module even when run by path, or sibling modules load twice.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.deck_info import slide_text  # noqa: E402
from md2pdfLib.presentation.pptx.drawing import ComponentError  # noqa: E402
from md2pdfLib.presentation.pptx.geometry import LEFT, WIDTH, Box, down  # noqa: E402
from md2pdfLib.presentation.pptx.pptx_common import TXBODY_RE, sized_runs  # noqa: E402
from md2pdfLib.presentation.pptx.slide_xml import place, recolor, refill  # noqa: E402
from md2pdfLib.presentation.pptx.typeset import NATURAL_PITCH, Style, wrap  # noqa: E402

SHORT_TITLE = 34
# make_reference.py writes this pitch into the master's title style.
TITLE_PITCH = 1.1
TITLE_SIZE = 3000


class TitleSize(NamedTuple):
    """One way to set a title."""

    size: int
    lines: int
    baseline: float
    top: float
    """Where the content under it starts, as a share of the slide's height."""


# From the best to the smallest that still outranks the body.
_SIZES = (
    TitleSize(3000, 1, 0.115, 0.18),
    TitleSize(2600, 1, 0.107, 0.18),
    TitleSize(2600, 2, 0.107, 0.26),
    TitleSize(2400, 2, 0.103, 0.25),
    TitleSize(2200, 2, 0.099, 0.24),
)
_SHORT = TitleSize(3600, 1, 0.136, 0.20)
NO_TITLE_TOP = 0.08


def title_style(size: int) -> Style:
    """The master's title style at *size*; its colour comes from the slide."""
    return Style(size, "", bold=True, pitch=TITLE_PITCH)


def title_size(text: str) -> TitleSize:
    """The largest setting whose lines hold *text*."""
    for setting in (_SHORT, *_SIZES) if len(text) <= SHORT_TITLE else _SIZES:
        lines = wrap(text, title_style(setting.size), WIDTH)
        if lines is not None and len(lines) <= setting.lines:
            return setting
    raise ComponentError("the title needs more than two lines; shorten it")


def title_box(setting: TitleSize) -> Box:
    """The placeholder that puts a title's first baseline where *setting* wants it."""
    style = title_style(setting.size)
    tail = round((NATURAL_PITCH - TITLE_PITCH) * style.line / TITLE_PITCH)
    return Box(
        LEFT, down(setting.baseline) - style.ascent, WIDTH, setting.lines * style.line + tail
    )


def set_title(sp: str, setting: TitleSize, color: str = "") -> str:
    """Title placeholder *sp* at *setting*; *color* replaces the one the slide would give it."""
    body = TXBODY_RE.search(sp)
    if body is None:
        return sp
    text = sized_runs(body.group(2), setting.size)
    return place(refill(sp, recolor(text, color) if color else text), title_box(setting))


def fit_title(xml: str, sp: str | None, color: str = "") -> str:
    """*xml* with its title placeholder *sp* set at the size its text allows."""
    if sp is None or not slide_text(sp).strip():
        return xml
    return xml.replace(sp, set_title(sp, title_size(slide_text(sp)), color), 1)


def content_top(sp: str | None) -> int:
    """The y at which the content of a slide with title placeholder *sp* starts."""
    text = slide_text(sp).strip() if sp else ""
    return down(title_size(text).top if text else NO_TITLE_TOP)
