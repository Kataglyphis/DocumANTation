"""The small line at the foot of a slide that says where its facts come from."""

from __future__ import annotations

import sys
from pathlib import Path

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.content import Prose, Spec, plain  # noqa: E402
from md2pdfLib.presentation.pptx.context import Context  # noqa: E402
from md2pdfLib.presentation.pptx.drawing import ComponentError, Drawn  # noqa: E402
from md2pdfLib.presentation.pptx.geometry import (  # noqa: E402
    FOOT_BASELINE,
    LEFT,
    Box,
    across,
)
from md2pdfLib.presentation.pptx.tones import Tone  # noqa: E402
from md2pdfLib.presentation.pptx.typeset import Style, text_at, wrap  # noqa: E402

SIZE = 1100
MAX_LINES = 2
SOURCE_CX = across(0.845)


def _style(tone: Tone) -> Style:
    return Style(SIZE, tone.muted, pitch=1.23, code=tone.muted)


def source_lines(spec: Spec, tone: Tone) -> list[int]:
    """The width of every line of the source."""
    lines = wrap(spec.runs(), _style(tone), SOURCE_CX)
    if lines is None or len(lines) > MAX_LINES:
        raise ComponentError(
            f"the source '{plain(spec.runs())[:40]}…' needs more than {MAX_LINES} lines"
        )
    return lines


def source_top(spec: Spec, tone: Tone) -> int:
    """The y above which a slide's content must end; the line grows upwards."""
    spec.holds(Prose)
    spec.takes()
    style, lines = _style(tone), source_lines(spec, tone)
    return FOOT_BASELINE - (len(lines) - 1) * style.line - style.ascent


def draw(spec: Spec, box: Box, context: Context) -> Drawn:
    """The line at the slide's foot, whatever *box* a component would have."""
    style = _style(context.tone)
    baseline = source_top(spec, context.tone) + style.ascent
    text = text_at("Source", LEFT, baseline, spec.runs(), style, cx=SOURCE_CX)
    return Drawn([text], 0)
