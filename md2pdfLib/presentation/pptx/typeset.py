"""Measure text in Roboto, set it in boxes, and find the largest size that fits."""

from __future__ import annotations

import functools
import json
import math
import re
import sys
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import NamedTuple
from xml.sax.saxutils import escape

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.content import Run, plain  # noqa: E402
from md2pdfLib.presentation.pptx.drawing import SHAPE_ID, ComponentError  # noqa: E402
from md2pdfLib.presentation.pptx.geometry import EMU_PER_POINT, Box, points  # noqa: E402
from md2pdfLib.presentation.pptx.make_font_widths import WIDTHS  # noqa: E402
from md2pdfLib.presentation.pptx.pptx_common import attribute, shape  # noqa: E402
from md2pdfLib.presentation.pptx.tones import Tone, fill  # noqa: E402

# Measured in a LibreOffice render: a line is 1.2 em high whatever the font file says.
NATURAL_PITCH = 1.2
_ASCENT = 0.997
_TIGHT_ASCENT = 0.955
# How far a renderer's line may differ from the sum of the advances: kerning pulls letters
# together, rounding each glyph pushes them apart.
_NARROWER, _WIDER = 0.985, 1.01
# For a box that settled() cannot adjust: a line this much shorter fits in every renderer.
SAFE = 0.99
# How high a capital letter or a digit stands over its baseline, in em.
CAP_HEIGHT = 0.711
_UNKNOWN_WIDTH = (600, 600)
SIZE_STEP = 50
# Running text below this size is worth a word in the build log.
READABLE = 1400

Text = str | Iterable[Run]


@dataclass(frozen=True)
class Style:
    """How a stretch of text is set; colours are brand hex values from tones.py."""

    size: int
    """In hundredths of a point, as OOXML counts."""
    color: str
    bold: bool = False
    pitch: float = 1.28
    """The distance between two baselines, in em."""
    strong: str = ""
    """The colour of bold words, when it differs from *color*."""
    code: str = ""
    """The colour of code, which is bold too, as a monospaced font may be missing."""

    def at(self, size: int) -> Style:
        """This style at another size."""
        return replace(self, size=size)

    @property
    def line(self) -> int:
        """The distance between two baselines, in EMU."""
        return round(self.size / 100 * self.pitch * EMU_PER_POINT)

    @property
    def ascent(self) -> int:
        """From the top of a text box to its first baseline, in EMU."""
        extra = self.pitch - NATURAL_PITCH
        em = _ASCENT + extra if extra >= 0 else _TIGHT_ASCENT * self.pitch / NATURAL_PITCH
        return round(self.size / 100 * em * EMU_PER_POINT)


def body_style(tone: Tone, size: int = 1400) -> Style:
    """Running text on *tone*, its bold words in the strong colour."""
    return Style(size, tone.body, strong=tone.strong, code=tone.figure)


def head_style(tone: Tone, size: int = 1600) -> Style:
    """The bold head of a text block on *tone*."""
    return Style(size, tone.strong, bold=True, pitch=NATURAL_PITCH, code=tone.figure)


class Paragraph(NamedTuple):
    """Runs in one style, *before* EMU below the paragraph above."""

    runs: tuple[Run, ...]
    style: Style
    before: int = 0


@functools.cache
def _widths() -> dict[int, tuple[int, int]]:
    """Code point to the advance in regular and bold, in thousandths of an em."""
    return {int(code): tuple(pair) for code, pair in json.loads(WIDTHS.read_text("utf-8")).items()}


def as_runs(text: Text) -> tuple[Run, ...]:
    """*text* as runs, whatever it was given as."""
    return (Run(text),) if isinstance(text, str) else tuple(text)


def _advances(text: Text, style: Style) -> list[tuple[str, float]]:
    """Every character of *text* with its width in EMU."""
    table, em = _widths(), style.size / 100 * EMU_PER_POINT / 1000
    return [
        (char, table.get(ord(char), _UNKNOWN_WIDTH)[style.bold or run.bold or run.code] * em)
        for run in as_runs(text)
        for char in run.text
    ]


def measure(text: Text, style: Style) -> int:
    """The width in EMU of *text* on one line."""
    return round(sum(width for _, width in _advances(text, style)))


# A line breaks at a plain space and after a hyphen between letters, nowhere else.
_WORD_RE = re.compile(r"[ ]+|\n|[^ \n]*?[^\W\d_]-(?=[^\W\d_])|[^ \n]+")


class Line(NamedTuple):
    """One line of a wrapped text."""

    start: int
    """The place of its first character in the text."""
    width: float
    full: float = math.inf
    """The width with the word that went to the next line, when it had to go there."""


def lines_of(text: Text, style: Style, cx: float) -> list[Line] | None:
    """The lines of *text* in a box *cx* wide; None when a word would break."""
    advances = _advances(text, style)
    lines: list[Line] = []
    start, used, space, at = 0, 0.0, 0.0, 0
    for word in _WORD_RE.findall("".join(char for char, _ in advances)):
        width = sum(advance for _, advance in advances[at : at + len(word)])
        if word == "\n":
            lines.append(Line(start, used))
            start, used, space = at + 1, 0.0, 0.0
        elif word.isspace():
            space = width
        elif width > cx:
            return None
        elif used and used + space + width > cx:
            lines.append(Line(start, used, used + space + width))
            start, used, space = at, width, 0.0
        else:
            used, space = used + space + width, 0.0
        at += len(word)
    return [*lines, Line(start, used)] if advances else []


def wrap(text: Text, style: Style, cx: float) -> list[int] | None:
    """The width of every line of *text* in a box *cx* wide; None when a word would break."""
    lines = lines_of(text, style, cx)
    return None if lines is None else [round(line.width) for line in lines]


def settled(paragraphs: Iterable[Paragraph], cx: int) -> int:
    """The width near *cx* at which a renderer breaks *paragraphs* exactly where wrap() does."""
    lines = [line for runs, style, _ in paragraphs for line in lines_of(runs, style, cx) or ()]
    if not lines:
        return cx
    widest, full = max(line.width for line in lines), min(line.full for line in lines)
    least, most = widest * _WIDER, full * _NARROWER
    # No width is safe when both are close, so take the middle of the two.
    return round((widest + full) / 2 if least > most else min(max(cx, least), most))


def _broken_before_links(paragraph: Paragraph, cx: int) -> Paragraph:
    """*paragraph* with a real break where a link starts a line, as LibreOffice splits words."""
    lines = lines_of(paragraph.runs, paragraph.style, cx) or []
    before = {line.start - 1 for line in lines[1:]}
    linked = [bool(run.link) for run in paragraph.runs for _ in run.text]
    out, at = [], 0
    for run in paragraph.runs:
        text = "".join(
            "\n" if char == " " and n in before and linked[n + 1] else char
            for n, char in enumerate(run.text, at)
        )
        out.append(run._replace(text=text))
        at += len(run.text)
    return paragraph._replace(runs=tuple(out))


def set_text(paragraphs: Sequence[Paragraph], cx: int, align: str = "l") -> tuple[str, int]:
    """The XML of *paragraphs* for a box *cx* wide, and the width that box must really have."""
    ready = [_broken_before_links(paragraph, cx) for paragraph in paragraphs]
    return "".join(paragraph_xml(each, align) for each in ready), settled(ready, cx)


def text_height(paragraphs: Iterable[Paragraph], cx: int) -> int | None:
    """The height *paragraphs* need in a box *cx* wide; None when a word would break."""
    total = 0
    for number, (runs, style, before) in enumerate(paragraphs):
        lines = wrap(runs, style, cx)
        if lines is None:
            return None
        total += len(lines) * style.line + (before if number else 0)
    return total


def height_of(paragraphs: Sequence[Paragraph], cx: int) -> int:
    """text_height(), refusing a text with a word that is wider than *cx*."""
    cy = text_height(paragraphs, cx)
    if cy is None:
        text = next(plain(runs) for runs, style, _ in paragraphs if wrap(runs, style, cx) is None)
        raise ComponentError(f"a word of '{text[:40]}' is too wide for its column")
    return cy


def words_on(box: Box, paragraphs: Sequence[Paragraph]) -> Box:
    """The part of *box* that *paragraphs* cover, from its top left."""
    lines = [width for runs, style, _ in paragraphs for width in wrap(runs, style, box.cx) or ()]
    return box._replace(cx=max(lines, default=0), cy=height_of(paragraphs, box.cx))


def em(size: int, share: float = 1) -> int:
    """A *share* of the type size, in EMU."""
    return points(size / 100 * share)


def middle_baseline(y: int, size: int) -> int:
    """The baseline that puts the middle of digits and capitals of *size* at *y*."""
    return y + em(size, CAP_HEIGHT / 2)


def largest(biggest: int, smallest: int, fits: Callable[[int], bool]) -> int | None:
    """The largest size from *biggest* down to *smallest* that *fits*, else None."""
    return next(filter(fits, range(biggest, smallest - 1, -SIZE_STEP)), None)


def fit(text: Text, style: Style, cx: int, *, smallest: int, lines: int = 1) -> Style:
    """*style* at the largest size that sets *text* in *lines* lines, refusing a smaller one."""

    def fits(size: int) -> bool:
        wrapped = wrap(text, style.at(size), cx)
        return wrapped is not None and len(wrapped) <= lines

    size = largest(style.size, smallest, fits)
    if size is None:
        raise ComponentError(f"'{plain(as_runs(text))}' does not fit at {smallest / 100:g} pt")
    return style.at(size)


def small_text(size: int) -> tuple[str, ...]:
    """What the build log says about running text set at *size*, nothing when it is large enough."""
    if size >= READABLE:
        return ()
    return (f"text at {size / 100:g} pt, which is hard to read from the back of a room",)


def block(head: Text, body: Text, tone: Tone, size: int = 1400) -> list[Paragraph]:
    """A bold head over running text, without the part that is empty."""
    parts = [
        Paragraph(as_runs(head), head_style(tone, size + 200)),
        Paragraph(as_runs(body), body_style(tone, size), before=points(size * 0.0013)),
    ]
    return [part for part in parts if plain(part.runs)]


# Writing text

_LINK_COLOR = (
    '<a:extLst><a:ext uri="{A12FA001-AC4F-418D-AE19-62706E023703}">'
    '<ahyp:hlinkClr xmlns:ahyp="http://schemas.microsoft.com/office/drawing/2018/hyperlinkcolor" '
    'val="tx"/></a:ext></a:extLst>'
)
# package.py turns the address into a relationship once the slide is complete.
LINK_PREFIX = "link:"


def _run_xml(run: Run, style: Style) -> str:
    """The ``<a:r>`` elements of one run, a newline in it becoming a line break."""
    bold = style.bold or run.bold or run.code
    color = run.color or (
        (style.code if run.code else "") or (style.strong if bold else "") or style.color
    )
    flags = (
        (' b="1"' if bold else "")
        + (' i="1"' if run.italic else "")
        + (' strike="sngStrike"' if run.strike else "")
    )
    target = attribute(LINK_PREFIX + run.link)
    link = f'<a:hlinkClick r:id="{target}">{_LINK_COLOR}</a:hlinkClick>' if run.link else ""
    properties = f'lang="en-US" sz="{style.size}"{flags}'
    broken = f"<a:br><a:rPr {properties}/></a:br>"
    return broken.join(
        f"<a:r><a:rPr {properties}>{fill(color)}{link}</a:rPr><a:t>{escape(line)}</a:t></a:r>"
        for line in run.text.split("\n")
    )


def paragraph_xml(paragraph: Paragraph, align: str = "l") -> str:
    """One paragraph without a bullet."""
    runs, style, before = paragraph
    return (
        f'<a:p><a:pPr marL="0" indent="0" algn="{align}">'
        f'<a:lnSpc><a:spcPct val="{round(style.pitch / NATURAL_PITCH * 100000)}"/></a:lnSpc>'
        f'<a:spcBef><a:spcPts val="{round(before / EMU_PER_POINT * 100)}"/></a:spcBef>'
        f"<a:buNone/></a:pPr>{''.join(_run_xml(run, style) for run in runs)}</a:p>"
    )


def text_box(
    name: str,
    box: Box,
    paragraphs: Sequence[Paragraph],
    *,
    align: str = "l",
    anchor: str = "t",
    wrapped: bool = True,
) -> str:
    """A text box without insets; its first baseline is ``style.ascent`` below the top.

    Its width may differ from *box* by a hair, so that every renderer breaks the same lines.
    """
    body, cx = set_text(paragraphs, box.cx, align) if wrapped else ("", box.cx)
    if not wrapped:
        body = "".join(paragraph_xml(paragraph, align) for paragraph in paragraphs)
    x = box.x + {"l": 0, "ctr": (box.cx - cx) // 2, "r": box.cx - cx}[align]
    return shape(
        shape_id=SHAPE_ID,
        name=name,
        x=x,
        y=box.y,
        cx=cx,
        cy=box.cy,
        cnv_sp_pr='<p:cNvSpPr txBox="1"/>',
        body_pr=body_properties(0, anchor, wrapped=wrapped),
        body=body or "<a:p/>",
    )


def body_properties(padding: int = 0, anchor: str = "t", *, wrapped: bool = True) -> str:
    """Body properties with equal *padding* on every side and no automatic resizing."""
    insets = " ".join(f'{side}Ins="{padding}"' for side in "ltrb")
    square = "square" if wrapped else "none"
    return f'<a:bodyPr wrap="{square}" {insets} anchor="{anchor}"><a:noAutofit/></a:bodyPr>'


def text_at(
    name: str,
    x: int,
    baseline: int,
    text: Text,
    style: Style,
    *,
    cx: int | None = None,
    align: str = "l",
) -> str:
    """Text whose first baseline is at *baseline*; *x* is its left, right or middle by *align*.

    Without *cx* it stays on one line.
    """
    runs = as_runs(text)
    wide = cx if cx is not None else measure(runs, style)
    lines = wrap(runs, style, wide) if cx is not None else [wide]
    if lines is None:
        raise ComponentError(f"a word of '{plain(runs)}' is wider than its box")
    left = {"l": x, "r": x - wide, "ctr": x - wide // 2}[align]
    # The last line keeps its natural height, or its descenders leave the box.
    tail = max(0, round((NATURAL_PITCH - style.pitch) * style.size / 100 * EMU_PER_POINT))
    box = Box(left, baseline - style.ascent, wide, max(1, len(lines)) * style.line + tail)
    paragraphs = [Paragraph(runs, style)]
    return text_box(name, box, paragraphs, align=align, wrapped=cx is not None)
