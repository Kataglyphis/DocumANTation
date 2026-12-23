"""``::: wall``: names in large type, one group of them per row."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import NamedTuple

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.content import Bullets, Item, Run, Spec, plain  # noqa: E402
from md2pdfLib.presentation.pptx.context import Context  # noqa: E402
from md2pdfLib.presentation.pptx.drawing import (  # noqa: E402
    ComponentError,
    Drawn,
    group,
)
from md2pdfLib.presentation.pptx.geometry import Box, across, down, points  # noqa: E402
from md2pdfLib.presentation.pptx.tones import Tone  # noqa: E402
from md2pdfLib.presentation.pptx.typeset import (  # noqa: E402
    Style,
    largest,
    measure,
    text_at,
    wrap,
)

MIN_ROWS, MAX_ROWS = 2, 5
SIZE_MAX, SIZE_MIN = 4000, 2000
# The distance of two rows: at most this far, and at least this many em of the names.
PITCH_MAX, TIGHTEST = down(0.115), 1.3
# A wall alone on its slide spreads its rows this far.
PITCH_ALONE = down(0.16)
# The room over the first baseline and under the last one, in em.
ABOVE, BELOW = 0.76, 0.25
LABEL_CX, NAMES_X, LABEL_LINES = across(0.12), across(0.131), 2
GAP = across(0.024)

Name = tuple[Run, ...]


class Row(NamedTuple):
    """What a group is called and the names in it."""

    label: tuple[Run, ...]
    names: tuple[Name, ...]

    def width(self, size: int) -> int:
        """How wide the names are at *size*."""
        gaps = GAP * (len(self.names) - 1)
        return sum(measure(name, Style(size, "")) for name in self.names) + gaps


def _names(runs: tuple[Run, ...]) -> tuple[Name, ...]:
    """The names between the commas of *runs*, in bold where they are not ``.light``."""
    names: list[list[Run]] = [[]]
    for run in runs:
        for number, part in enumerate(run.text.split(",")):
            if number:
                names.append([])
            text = part if names[-1] else part.lstrip()
            if text:
                names[-1].append(run._replace(text=text, bold="light" not in run.marks))
    return tuple(tuple(name) for name in names if name)


def _row(item: Item) -> Row:
    row = Row(item.head, _names(item.body))
    if not row.label or not row.names:
        raise ComponentError(f"'{item.text[:40]}' is not a bold group and the names in it")
    return row


def _em(size: int, share: float) -> int:
    return points(size / 100 * share)


def _label(row: Row, x: int, baseline: int, tone: Tone) -> str:
    """The group's name, its last line on the baseline of its row."""
    style = Style(1200, tone.muted, pitch=1.23)
    lines = wrap(row.label, style, LABEL_CX)
    if lines is None or len(lines) > LABEL_LINES:
        raise ComponentError(f"the group '{plain(row.label)}' needs more than two short lines")
    # The label is quiet, and its row is what the eye should meet first.
    quiet = tuple(run._replace(bold=False) for run in row.label)
    first = baseline - (len(lines) - 1) * style.line
    return text_at(f"Group {plain(row.label)}", x, first, quiet, style, cx=LABEL_CX)


def draw(spec: Spec, box: Box, context: Context) -> Drawn:
    """All names in one size: the largest at which the longest row and all rows fit."""
    spec.holds(Bullets)
    spec.takes()
    rows, tone = [_row(item) for item in spec.items(inner=(".light",))], context.tone
    if not MIN_ROWS <= len(rows) <= MAX_ROWS:
        raise ComponentError(f"holds {MIN_ROWS} to {MAX_ROWS} groups, not {len(rows)}")

    def pitch(size: int) -> int:
        free = box.cy - _em(size, ABOVE + BELOW)
        return min(PITCH_ALONE if context.full else PITCH_MAX, free // (len(rows) - 1))

    def fits(size: int) -> bool:
        widest = max(row.width(size) for row in rows)
        return widest <= box.cx - NAMES_X and pitch(size) >= _em(size, TIGHTEST)

    size = largest(SIZE_MAX, SIZE_MIN, fits)
    if size is None:
        longest = plain(max(rows, key=lambda row: row.width(SIZE_MIN)).label)
        raise ComponentError(
            f"the names do not fit at {SIZE_MIN / 100:g} pt; split the row '{longest}' "
            "or give the wall more height"
        )
    style, shapes = Style(size, tone.figure), []
    for number, row in enumerate(rows):
        baseline, x = box.y + _em(size, ABOVE) + number * pitch(size), box.x + NAMES_X
        shapes.append(_label(row, box.x, baseline, tone))
        for name in row.names:
            shapes.append(text_at(plain(name), x, baseline, name, style))
            x += measure(name, style) + GAP
    used = _em(size, ABOVE + BELOW) + (len(rows) - 1) * pitch(size)
    alt = " ".join(f"{plain(row.label)}: {', '.join(map(plain, row.names))}." for row in rows)
    return Drawn([group("Wall", box._replace(cy=used), shapes, alt=alt)], used)
