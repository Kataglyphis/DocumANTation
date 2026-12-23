"""Columns as wide as their texts need, so that all of them end on about the same line."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.geometry import points  # noqa: E402
from md2pdfLib.presentation.pptx.typeset import Paragraph, measure, wrap  # noqa: E402

MAX_LINES = 14
_STEP = points(1)


def _narrowest(text: Sequence[Paragraph], lines: int, head_lines: int) -> int:
    """The width in which no body of *text* takes more than *lines*, no bold head *head_lines*."""

    def fits(cx: int) -> bool:
        wrapped = [(wrap(runs, style, cx), style.bold) for runs, style, _ in text]
        return all(
            found is not None and len(found) <= (head_lines if head else lines)
            for found, head in wrapped
        )

    # On one line each, everything fits.
    low, high = 0, max((measure(runs, style) for runs, style, _ in text), default=0) + _STEP
    while high - low > _STEP:
        middle = (low + high) // 2
        low, high = (low, middle) if fits(middle) else (middle, high)
    return high


def _shortened(
    texts: Sequence[Sequence[Paragraph]], widths: list[int], lines: int, heads: int, spare: int
) -> list[int]:
    """*widths*, wider by at most *spare* in all, so that single texts take fewer than *lines*."""
    for fewer in range(lines - 1, 1, -1):
        wanted = [
            max(cx, _narrowest(text, fewer, heads)) for text, cx in zip(texts, widths, strict=True)
        ]
        for n in sorted(range(len(texts)), key=lambda n: wanted[n] - widths[n]):
            if (extra := wanted[n] - widths[n]) <= spare:
                widths[n], spare = wanted[n], spare - extra
    return widths


def text_columns(texts: Sequence[Sequence[Paragraph]], cx: int) -> list[int] | None:
    """The widths, *cx* together, on which the longest of *texts* takes the fewest lines.

    A head stays on one line where it can. None means that the texts need more room.
    """
    for heads in (1, 2, 3):
        for lines in range(1, MAX_LINES + 1):
            widths = [_narrowest(text, lines, heads) for text in texts]
            if sum(widths) <= cx:
                widths = _shortened(texts, widths, lines, heads, cx - sum(widths))
                return [width + (cx - sum(widths)) // len(widths) for width in widths]
    return None
