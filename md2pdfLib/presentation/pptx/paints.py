"""How the parts of a figure are filled: one meaning, one look, in every component."""

from __future__ import annotations

import sys
from pathlib import Path

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.drawing import stroke  # noqa: E402
from md2pdfLib.presentation.pptx.pptx_common import NO_LINE  # noqa: E402
from md2pdfLib.presentation.pptx.tones import (  # noqa: E402
    FOREST,
    MINT,
    MIST,
    STRONG,
    Tone,
    fill,
)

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
