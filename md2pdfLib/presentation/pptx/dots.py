"""``::: dots``: counted things as counted dots, in rows, on one line, as shares or as a field."""

from __future__ import annotations

import itertools
import math
import re
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import NamedTuple

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.content import Bullets, Item, Run, Spec, Table, plain, sentence  # noqa: E402
from md2pdfLib.presentation.pptx.context import Context  # noqa: E402
from md2pdfLib.presentation.pptx.dot_marks import FILLED, Field, dots  # noqa: E402
from md2pdfLib.presentation.pptx.drawing import (  # noqa: E402
    ComponentError,
    Drawn,
    group,
    line,
    stroke,
)
from md2pdfLib.presentation.pptx.geometry import EMU_PER_INCH, Box, points  # noqa: E402
from md2pdfLib.presentation.pptx.headings import draw_heading  # noqa: E402
from md2pdfLib.presentation.pptx.tones import Tone  # noqa: E402
from md2pdfLib.presentation.pptx.typeset import (  # noqa: E402
    Paragraph,
    Style,
    body_style,
    largest,
    measure,
    middle_baseline,
    text_at,
    text_box,
    text_height,
)
from md2pdfLib.presentation.pptx.values import chosen, parse_value  # noqa: E402

MAX_DOTS = 120
# Dots closer than the least blur on a phone; from the good pitch on they can be counted.
PITCH_MIN, PITCH_GOOD, PITCH_MAX = (round(share * EMU_PER_INCH) for share in (0.07, 0.15, 0.27))
FIELD_PITCH_MAX = round(0.42 * EMU_PER_INCH)
LINE_PITCH_MAX = round(0.55 * EMU_PER_INCH)
FIELD_SIDE, BRACKET = 0.3, points(12)
NAME, COUNT, TEXT = 1600, 2800, 1400
SPACE = points(12)
WORD_SPACE = points(5)
HEAD_GAP = points(5)
ROW_SPACE, ROW_SPACE_MAX = points(12), points(30)


def _whole(cell: str, name: str) -> int:
    """The count that *cell* holds."""
    value = parse_value(cell)
    if value is None or value.number != int(value.number):
        raise ComponentError(f"'{name}' needs a whole number to count, not '{cell}'")
    return int(value.number)


# Rows


class Row(NamedTuple):
    """So many of so many, and what the author adds to it."""

    name: str
    count: int
    total: int
    note: str = ""

    def words(self, tone: Tone) -> list[tuple[str, Style]]:
        """The count in large type and what it is a part of."""
        small = Style(TEXT, tone.body, pitch=1.2)
        parts = [
            (str(self.count), Style(COUNT, tone.figure, bold=True, pitch=1.1)),
            (f"of {self.total}", small),
            (self.note, Style(TEXT, tone.muted, pitch=1.2)),
        ]
        return [(text, style) for text, style in parts if text]


def _parse_rows(spec: Spec) -> list[Row]:
    header, *cells = spec.table().texts()
    if len(header) not in (3, 4):
        raise ComponentError("needs the columns name, count, all and perhaps a note")
    rows = [Row(name, _whole(n, name), _whole(all_, name), *note) for name, n, all_, *note in cells]
    for row in rows:
        if not 0 < row.total <= MAX_DOTS or row.count > row.total:
            raise ComponentError(
                f"'{row.name}' has {row.count} of {row.total}; a row holds at most {MAX_DOTS} dots"
            )
    return rows


def _advances(words: Sequence[tuple[str, Style]]) -> list[int]:
    """From the start of each word group to the next; what is said last keeps apart."""
    spaces = [WORD_SPACE, SPACE][: len(words) - 1]
    widths = [measure(text, style) for text, style in words]
    return [cx + space for cx, space in zip(widths, [*spaces, 0], strict=True)]


def _write(name: str, words: Sequence[tuple[str, Style]], x: int, baseline: int) -> list[str]:
    """*words* behind each other on *baseline*, each in its own style."""
    out = []
    for (text, style), advance in zip(words, _advances(words), strict=True):
        out.append(text_at(f"{name} {text}", x, baseline, text, style))
        x += advance
    return out


def _row_dots(row: Row, field: Field, state: str, tone: Tone) -> list[str]:
    """The counted dots first, then the open rest."""
    return [
        *field.dots(f"{row.name}: {row.count}", range(row.count), state, tone),
        *field.dots(f"{row.name}: rest", range(row.count, row.total), "open", tone),
    ]


def _beside(rows: Sequence[Row], states: Sequence[str], box: Box, tone: Tone) -> Drawn | None:
    """Name, dots and count on one line, None when the dots would be too small for it."""
    head = Style(NAME, tone.strong, bold=True)
    names = max(measure(row.name, head) for row in rows) + SPACE
    counts = max(sum(_advances(row.words(tone))) for row in rows) + SPACE
    most = max(row.total for row in rows)
    pitch = min(PITCH_MAX, (box.cx - names - counts) // most)
    each = box.cy // len(rows)
    if pitch < PITCH_GOOD or each < pitch * 1.6:
        return None
    each = min(each, points(COUNT / 100) + ROW_SPACE_MAX)
    shapes = []
    for number, (row, state) in enumerate(zip(rows, states, strict=True)):
        middle = box.y + number * each + each // 2
        field = Field(box.x + names, 0, pitch, row.total)
        field = field._replace(y=middle - field.diameter // 2)
        baseline = middle_baseline(middle, NAME)
        shapes.append(text_at(f"Name {row.name}", box.x, baseline, row.name, head))
        shapes += _row_dots(row, field, state, tone)
        x = box.x + names + most * pitch + SPACE
        shapes += _write(row.name, row.words(tone), x, middle_baseline(middle, COUNT))
    return Drawn(shapes, each * len(rows))


def _field(rows: Sequence[Row], box: Box, each: int) -> tuple[int, int]:
    """(pitch, dots on a line): the fewest lines on which the dots are large enough to count."""
    most, best = max(row.total for row in rows), (0, 1)
    for lines in range(1, 7):
        across = math.ceil(most / lines)
        pitch = min(PITCH_MAX, box.cx // across, round(each / (lines - 1 + FILLED)))
        # One line reads best, so another one has to make the dots clearly larger.
        if pitch > best[0] * 1.25:
            best = pitch, across
        if pitch >= PITCH_GOOD:
            break
    return best


def _under(rows: Sequence[Row], states: Sequence[str], box: Box, tone: Tone) -> Drawn:
    """Name and count on one line, the dots under them."""
    head, count = Style(NAME, tone.strong, bold=True), Style(COUNT, "", pitch=1.1)
    top = count.line + HEAD_GAP
    room = (box.cy - (len(rows) - 1) * ROW_SPACE) // len(rows) - top
    pitch, across = _field(rows, box, room)
    if pitch < PITCH_MIN:
        raise ComponentError("the dots would be too small to count; give it more room")
    field = Field(box.x, box.y, pitch, across)
    words = max(measure(row.name, head) + SPACE + sum(_advances(row.words(tone))) for row in rows)
    right = box.x + max(field.width(), words)
    if right > box.right:
        raise ComponentError("a name and its count need more width; shorten the name")
    # Two figures side by side get the same rows, however large their dots are.
    tallest = top + max(2 * PITCH_MAX, *(field.height(row.total) for row in rows))
    step = min((box.cy + ROW_SPACE) // len(rows), tallest + ROW_SPACE_MAX)
    shapes = []
    for y, row, state in zip(itertools.count(box.y, step), rows, states, strict=False):
        baseline = y + count.ascent
        shapes.append(text_at(f"Name {row.name}", box.x, baseline, row.name, head))
        shapes += _write(
            row.name, row.words(tone), right - sum(_advances(row.words(tone))), baseline
        )
        shapes += _row_dots(row, field._replace(y=y + top), state, tone)
    return Drawn(shapes, (len(rows) - 1) * step + top + field.height(rows[-1].total))


def _draw_rows(spec: Spec, box: Box, tone: Tone) -> tuple[Drawn, str]:
    """One row of dots for every row of the table."""
    spec.holds(Table)
    spec.takes("style", "title", "highlight")
    rows = _parse_rows(spec)
    highlight = chosen(spec.attrs.get("highlight", ""), [row.name for row in rows])
    states = ["near" if highlight and row.name not in highlight else "on" for row in rows]
    drawn = _beside(rows, states, box, tone) or _under(rows, states, box, tone)
    alt = "; ".join(f"{row.name}: {row.count} of {row.total} {row.note}".strip() for row in rows)
    return drawn, alt


# One line


def _legend(items: Sequence[Item], box: Box, tone: Tone) -> tuple[list[str], int]:
    """A sample dot, the number and its words for every group, and the height they take."""
    style = Style(TEXT, tone.body, strong=tone.strong)
    dot, shapes = points(TEXT / 100 * 0.7), []
    x, y, lines = box.x, box.y, 1
    # The middle of a sample dot stands where that of a capital letter does.
    drop = style.ascent - middle_baseline(0, TEXT)
    for item in items:
        runs = (Run(plain(item.head), bold=True), Run(f" {plain(item.body)}"))
        # A little more than measured, so that a rounded width breaks no word.
        cx = measure(runs, style) + points(1)
        if x > box.x and x + dot + WORD_SPACE + cx > box.right:
            x, y, lines = box.x, y + lines * style.line, 1
        words = Box(x + dot + WORD_SPACE, y, min(cx, box.right - x - dot - WORD_SPACE), 0)
        cy = text_height([Paragraph(runs, style)], words.cx)
        if cy is None:
            raise ComponentError(f"a word of '{item.text}' is wider than the figure; shorten it")
        lines = max(lines, cy // style.line)
        shapes += dots(
            f"Sample {plain(item.head)}", [(x + dot // 2, y + drop)], dot, item.mark or "on", tone
        )
        shapes.append(
            text_box(f"Group {item.text}", words._replace(cy=cy), [Paragraph(runs, style)])
        )
        x = words.right + 2 * SPACE
    return shapes, y + lines * style.line - box.y


def _draw_line(spec: Spec, box: Box, tone: Tone) -> tuple[Drawn, str]:
    """All dots on one line, group after group, and above it what every group is."""
    spec.holds(Bullets)
    spec.takes("style", "title", "all")
    items = spec.items(".key", ".key-open", ".open", ".idle")
    counts = [_whole(plain(item.head), item.text) for item in items]
    total = sum(counts)
    if "all" in spec.attrs and spec.count("all") != total:
        raise ComponentError(f"all={spec.attrs['all']}, but the groups add up to {total}")
    pitch = min(LINE_PITCH_MAX, box.cx // max(1, total))
    if pitch < PITCH_MIN:
        raise ComponentError(f"{total} dots do not fit on one line; use ::: chart or ::: area")
    shapes, cy = ([], 0)
    if any(item.body for item in items) or not spec.attrs.get("title"):
        shapes, cy = _legend(items, box, tone)
        cy += HEAD_GAP
    field = Field(box.x, box.y + cy, pitch, total)
    if cy + field.diameter > box.cy:
        raise ComponentError("the words of the groups need more room; shorten them")
    ends = list(itertools.accumulate(counts, initial=0))
    for item, (start, end) in zip(items, itertools.pairwise(ends), strict=True):
        shapes += field.dots(f"Dots {item.text}", range(start, end), item.mark or "on", tone)
    alt = f"{total} dots: " + "; ".join(item.text for item in items)
    return Drawn(shapes, cy + field.diameter), alt


# A share as a square of a hundred dots

SIDE = 10
SQUARE_MIN, SQUARE_MAX = round(0.8 * EMU_PER_INCH), round(2.2 * EMU_PER_INCH)
CELL_GAP, GROUP_GAP = points(14), points(16)
VALUE = 2400
_SHARE_RE = re.compile(r"(\d+(?:\.\d+)?)(?:\s*(?:to|-|–)\s*(\d+(?:\.\d+)?))?\s*%")


class Share(NamedTuple):
    """One cell of the table: a percentage, perhaps a range, and whose it is."""

    text: str
    low: float
    high: float
    name: str
    group: str


def _parse_shares(spec: Spec) -> list[list[Share]]:
    """The shares of every column of the table."""
    header, *rows = spec.table().texts()
    groups = []
    for column, group_name in enumerate(header[1:], 1):
        shares = []
        for row in rows:
            found = _SHARE_RE.fullmatch(row[column].strip())
            low = float(found.group(1)) if found else -1
            high = float(found.group(2) or low) if found else -1
            if not 0 <= low <= high <= 100:
                raise ComponentError(f"'{row[column]}' is no share; write '49 %' or '18 to 19 %'")
            shares.append(Share(row[column].strip(), low, high, row[0], group_name))
        groups.append(shares)
    if not groups:
        raise ComponentError("needs a column of names and one or more columns of shares")
    return groups


def _square(share: Share, box: Box, tone: Tone) -> list[str]:
    """A hundred dots, filled from the lowest line up; the part of a range that varies is pale."""
    pitch = round(box.cx / (SIDE - 1 + FILLED))
    field = Field(box.x, box.y, pitch, SIDE)

    def center(place: int) -> tuple[int, int]:
        row, column = divmod(place, SIDE)
        return field.center((SIDE - 1 - row) * SIDE + column)

    def filled(start: float, end: float, state: str) -> list[str]:
        places = range(math.floor(start), math.ceil(end))
        part = end - math.floor(end) or 1
        name = f"{share.group} {share.name} {state}".strip()
        return dots(name, [center(n) for n in places], field.diameter, state, tone, part)

    rest = range(math.floor(share.high), SIDE * SIDE)
    return [
        *dots("Rest", [center(place) for place in rest], field.diameter, "open", tone),
        *(filled(share.low, share.high, "near") if share.high > share.low else []),
        *filled(0, share.low, "on"),
    ]


class Column(NamedTuple):
    """A square and the words under it, which may use most of the gap to the next square."""

    share: Share
    square: Box
    text: list[Paragraph]
    cx: int


class Squares(NamedTuple):
    """All squares and words at one size, every place counted from the top left of the figure."""

    heads: list[Column]
    columns: list[Column]
    top: int
    cy: int


def _columns(shares: Sequence[Share], lefts: Sequence[int], side: int, right: int) -> list[Column]:
    """*shares* at *lefts*, without their words."""
    ends = [*(left - WORD_SPACE for left in lefts[1:]), right]
    return [
        Column(share, Box(x, 0, side, side), [], end - x)
        for share, x, end in zip(shares, lefts, ends, strict=True)
    ]


def _worded(column: Column, size: int, tone: Tone) -> Column:
    """*column* with its share in large type and what it is a share of."""
    value = Style(size, tone.figure, bold=True, pitch=1.2)
    share, name = (Run(column.share.text),), (Run(column.share.name),)
    return column._replace(text=[Paragraph(share, value), Paragraph(name, body_style(tone))])


def _tallest(columns: Sequence[Column]) -> int:
    """The height of the longest words, refusing a word that is wider than its place."""
    out = 0
    for column in columns:
        cy = text_height(column.text, column.cx)
        if cy is None:
            words = " ".join(plain(each.runs) for each in column.text)
            raise ComponentError(f"a word of '{words}' is wider than its squares; shorten it")
        out = max(out, cy)
    return out


def _squares(groups: Sequence[Sequence[Share]], side: int, cx: int, tone: Tone) -> Squares:
    """Squares of *side* from the left, their words under them and the groups' names above."""
    pitch, step = side + CELL_GAP, len(groups[0]) * (side + CELL_GAP) + GROUP_GAP
    every = [share for shares in groups for share in shares]
    lefts = [g * step + n * pitch for g, shares in enumerate(groups) for n in range(len(shares))]
    plain_columns = _columns(every, lefts, side, cx)

    def fits(size: int) -> bool:
        worded = (_worded(column, size, tone) for column in plain_columns)
        return all(measure(*column.text[0][:2]) <= column.cx for column in worded)

    size = largest(VALUE, TEXT, fits)
    if size is None:
        raise ComponentError(f"{len(every)} squares side by side need more width")
    columns = [_worded(column, size, tone) for column in plain_columns]
    style = Style(NAME, tone.strong, bold=True, pitch=1.2)
    heads = [
        head._replace(text=[Paragraph((Run(head.share.group),), style)])
        for head in _columns([shares[0] for shares in groups], lefts[:: len(groups[0])], side, cx)
    ]
    top = _tallest(heads) + HEAD_GAP
    return Squares(heads, columns, top, top + side + HEAD_GAP + _tallest(columns))


def _draw_squares(spec: Spec, box: Box, tone: Tone) -> tuple[Drawn, str]:
    """One square per cell of the table, all in one line, grouped by the columns."""
    spec.holds(Table)
    spec.takes("style", "title")
    groups = _parse_shares(spec)
    count = len(groups) * len(groups[0])
    widest = (box.cx - (count - 1) * CELL_GAP - (len(groups) - 1) * GROUP_GAP) // count
    if widest < SQUARE_MIN:
        raise ComponentError(f"{count} squares side by side need more width")
    for side in range(min(widest, SQUARE_MAX), SQUARE_MIN - 1, -points(1)):
        found = _squares(groups, side, box.cx, tone)
        if found.cy <= box.cy:
            break
    else:
        raise ComponentError("the squares and their words need more height; set a larger height=")
    shapes, top = [], box.y + found.top
    for share, square, text, cx in found.heads:
        # Names of one line and of two all stand on their squares.
        place = Box(box.x + square.x, box.y, cx, found.top - HEAD_GAP)
        shapes.append(text_box(f"Name {share.group}", place, text, anchor="b"))
    for share, square, text, cx in found.columns:
        shapes += _square(share, square._replace(x=box.x + square.x, y=top), tone)
        under = Box(box.x + square.x, top + square.cy + HEAD_GAP, cx, _tallest(found.columns))
        shapes.append(text_box(f"{share.group} {share.name}", under, text))
    alt = "; ".join(
        f"{one.share.group}, {one.share.name}: {one.share.text}" for one in found.columns
    )
    return Drawn(shapes, found.cy), alt


# Two counts that span a field


def _parse_field(spec: Spec) -> tuple[Sequence[Item], int, int]:
    """Both items, how many dots stand below each other and how many side by side."""
    items = spec.items()
    if len(items) != 2:
        raise ComponentError("style=field needs two items: how many down, how many across")
    down, across = (_whole(plain(item.head), item.text) for item in items)
    if not (1 < down <= across and down * across <= MAX_DOTS):
        raise ComponentError(f"{down} down and {across} across is no field of at most {MAX_DOTS}")
    return items, down, across


def _draw_field(spec: Spec, box: Box, tone: Tone) -> tuple[Drawn, str]:
    """The first count goes down, the second across, each with its words at that side."""
    spec.holds(Bullets)
    spec.takes("style", "title")
    items, down, across = _parse_field(spec)
    number, words = Style(COUNT, tone.figure, bold=True, pitch=1.1), body_style(tone)
    side = round(box.cx * FIELD_SIDE)
    label = [
        [Paragraph((Run(plain(item.head)),), number), Paragraph((Run(plain(item.body)),), words)]
        for item in items
    ]
    taken = text_height(label[0], side)
    top = number.line + HEAD_GAP + BRACKET
    pitch = min(
        FIELD_PITCH_MAX,
        round((box.cx - side - SPACE - BRACKET) / (across - 1 + FILLED)),
        round((box.cy - top) / (down - 1 + FILLED)),
    )
    if pitch < PITCH_GOOD or taken is None:
        raise ComponentError("the field needs more room; give it a larger width or height")
    field = Field(box.x + side + SPACE + BRACKET, box.y + top, pitch, across)
    cy, ink = field.height(down * across), stroke(tone.muted, 1)
    if taken > cy + top:
        raise ComponentError(f"'{items[0].text}' is too long to stand beside the dots; shorten it")
    runs = (Run(plain(items[1].head), bold=True), Run(f" {plain(items[1].body)}"))
    if measure(runs[1:], words) + measure(runs[:1], number) > field.width():
        raise ComponentError(f"'{items[1].text}' is too long to stand above the dots; shorten it")
    baseline = box.y + number.ascent
    x, y = field.x - SPACE // 2, field.y - BRACKET // 2
    y_text = max(box.y, field.y + (cy - taken) // 2)
    shapes = [
        text_box("Down", Box(box.x, y_text, side, taken), label[0]),
        *_write(
            "Across", [(runs[0].text, number), (runs[1].text.strip(), words)], field.x, baseline
        ),
        line("Span down", (x, field.y), (x, field.y + cy), ink),
        line("Span across", (field.x, y), (field.x + field.width(), y), ink),
        *field.dots("Field", range(down * across), "on", tone),
    ]
    return Drawn(shapes, field.y + cy - box.y), "; ".join(item.text for item in items)


STYLES = {"rows": _draw_rows, "line": _draw_line, "square": _draw_squares, "field": _draw_field}


def draw(spec: Spec, box: Box, context: Context) -> Drawn:
    """The figure in its style, under its title."""
    style = spec.choice("style", STYLES)
    heading, area = draw_heading(spec.attrs.get("title", ""), box, context)
    drawn, alt = STYLES[style](spec, area, context.tone)
    figure = group("Dots", area._replace(cy=drawn.cy), drawn.shapes, alt=f"Dots. {sentence(alt)}")
    return Drawn([*heading, figure], area.y - box.y + drawn.cy)
