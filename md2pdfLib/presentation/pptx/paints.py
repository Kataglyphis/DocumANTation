"""How the parts of a figure are filled: one meaning, one look, in every component."""

from __future__ import annotations

import sys
from collections.abc import Mapping
from pathlib import Path
from typing import NamedTuple

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.content import Spec  # noqa: E402
from md2pdfLib.presentation.pptx.drawing import ComponentError, stroke  # noqa: E402
from md2pdfLib.presentation.pptx.pptx_common import NO_LINE  # noqa: E402
from md2pdfLib.presentation.pptx.tones import (  # noqa: E402
    FOREST,
    INK,
    MINT,
    MIST,
    STRONG,
    Tone,
    fill,
)
from md2pdfLib.presentation.pptx.values import chosen  # noqa: E402

EDGE = 0.75


def bar_paint(tone: Tone) -> str:
    """The parts that matter: the first series, or the highlighted ones."""
    return f"{fill(tone.mark)}{NO_LINE}"


def second_paint(tone: Tone) -> str:
    """The second series, in the colour that the X100 cores have in every figure."""
    return fill(MIST) + (NO_LINE if tone.dark else stroke(tone.outline, EDGE))


def quiet_paint(tone: Tone) -> str:
    """The parts around a highlight, never in the colour of the second series."""
    if not tone.dark:
        return fill(MINT) + stroke(tone.outline, EDGE)
    return fill(FOREST if tone.name == "deep" else tone.idle) + stroke(MIST, EDGE)


def near_paint(tone: Tone) -> str:
    """Parts of the same kind as the highlighted one, a step quieter than it."""
    return fill(STRONG) + (NO_LINE if tone.dark else stroke(tone.outline, EDGE))


def base_paint(tone: Tone) -> str:
    """What was there before: empty, so that the filled rest of a bar is what came on top."""
    return fill(tone.background) + stroke(tone.outline, EDGE)


class Look(NamedTuple):
    """How a row of a figure is filled, and the colour of words on it."""

    paint: str
    ink: str


class Rows(NamedTuple):
    """Which rows of a figure matter most, and which ones they are compared with."""

    tone: Tone
    marked: frozenset[str] = frozenset()
    quiet: frozenset[str] = frozenset()

    def look(self, name: str = "") -> Look:
        """How the row *name* looks, or without a name a row that is neither of both."""
        tone = self.tone
        if name in self.quiet:
            return Look(second_paint(tone), INK)
        if name in self.marked or not self.marked:
            return Look(bar_paint(tone), tone.background)
        # Beside a row in the colour of the X100 cores, pale green would look like a third kind.
        return Look(near_paint(tone), INK) if self.quiet else Look(quiet_paint(tone), tone.strong)


def marked_rows(spec: Spec, names: Mapping[str, str], tone: Tone) -> Rows:
    """The rows that ``highlight=`` and ``quiet=`` name; *names* leads from a name to its row."""
    marked, quiet = (
        frozenset(names[name] for name in chosen(spec.attrs.get(key, ""), tuple(names), key))
        for key in ("highlight", "quiet")
    )
    if marked & quiet:
        raise ComponentError(f"'{min(marked & quiet)}' stands in highlight= and in quiet=")
    return Rows(tone, marked, quiet)
