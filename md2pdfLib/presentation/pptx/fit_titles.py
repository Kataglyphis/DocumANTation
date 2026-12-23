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
from md2pdfLib.presentation.pptx.geometry import (  # noqa: E402
    CONTENT_BOTTOM,
    LEFT,
    WIDTH,
    Box,
    down,
)
from md2pdfLib.presentation.pptx.pptx_common import TXBODY_RE, sized_runs  # noqa: E402
from md2pdfLib.presentation.pptx.slide_xml import place, recolor, refill  # noqa: E402
from md2pdfLib.presentation.pptx.typeset import (  # noqa: E402
    NATURAL_PITCH,
    Paragraph,
    Style,
    as_runs,
    settled,
    words_on,
    wrap,
)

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
# Beside a picture a title takes a second line before it gets smaller.
_SHORT_BESIDE = TitleSize(3600, 2, 0.136, 0.30)
_BESIDE = (_SIZES[0], TitleSize(3000, 2, 0.115, 0.265), *_SIZES[2:])
NO_TITLE_TOP = 0.08
# make_reference.py starts plain text and pictures here, under a title on one line.
PLAIN_TOP = down(0.20)


def title_style(size: int) -> Style:
    """The master's title style at *size*; its colour comes from the slide."""
    return Style(size, "", bold=True, pitch=TITLE_PITCH)


def title_size(text: str, cx: int = WIDTH) -> TitleSize:
    """The largest setting whose lines hold *text* in the width *cx*."""
    short, sizes = ((_SHORT,), _SIZES) if cx == WIDTH else ((_SHORT, _SHORT_BESIDE), _BESIDE)
    for setting in (*short, *sizes) if len(text) <= SHORT_TITLE else sizes:
        lines = wrap(text, title_style(setting.size), cx)
        if lines is not None and len(lines) <= setting.lines:
            return setting
    raise ComponentError("the title needs more than two lines; shorten it")


def title_box(setting: TitleSize, x: int = LEFT, cx: int = WIDTH) -> Box:
    """The placeholder that puts a title's first baseline where *setting* wants it."""
    style = title_style(setting.size)
    tail = round((NATURAL_PITCH - TITLE_PITCH) * style.line / TITLE_PITCH)
    return Box(x, down(setting.baseline) - style.ascent, cx, setting.lines * style.line + tail)


def set_title(sp: str, setting: TitleSize, color: str = "", x: int = LEFT, cx: int = WIDTH) -> str:
    """Title placeholder *sp* at *setting*; *color* replaces the one the slide would give it."""
    body = TXBODY_RE.search(sp)
    if body is None:
        return sp
    runs = sized_runs(body.group(2), setting.size)
    title = Paragraph(as_runs(slide_text(sp)), title_style(setting.size))
    box = title_box(setting, x)._replace(cx=settled([title], cx))
    return place(refill(sp, recolor(runs, color) if color else runs), box)


def fit_title(xml: str, sp: str | None, color: str = "", x: int = LEFT, cx: int = WIDTH) -> str:
    """*xml* with its title placeholder *sp* set at the size its text allows in *cx*."""
    if sp is None or not slide_text(sp).strip():
        return xml
    return xml.replace(sp, set_title(sp, title_size(slide_text(sp), cx), color, x, cx), 1)


def title_words(sp: str | None, x: int = LEFT, cx: int = WIDTH) -> Box:
    """What the words of title placeholder *sp* cover of the slide."""
    text = slide_text(sp).strip() if sp else ""
    if not text:
        return Box(0, 0, 0, 0)
    setting = title_size(text, cx)
    words = Paragraph(as_runs(text), title_style(setting.size))
    return words_on(title_box(setting, x, cx), [words])


def content_top(sp: str | None, cx: int = WIDTH) -> int:
    """The y at which the content under title placeholder *sp*, *cx* wide, starts."""
    text = slide_text(sp).strip() if sp else ""
    return down(title_size(text, cx).top if text else NO_TITLE_TOP)


def below_title(box: Box, sp: str | None) -> Box:
    """Layout box *box*, lower when title placeholder *sp* takes a second line."""
    y = box.y + max(0, content_top(sp) - PLAIN_TOP)
    return box._replace(y=y, cy=min(box.cy, max(box.bottom, CONTENT_BOTTOM) - y))
