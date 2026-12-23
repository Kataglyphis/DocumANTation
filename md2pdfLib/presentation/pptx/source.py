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
    SLIDE,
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


def source_box(clear: Box = SLIDE) -> Box:
    """Where a source line stands in the part *clear* of the slide, off the page number."""
    x = max(LEFT, clear.x)
    return SLIDE._replace(x=x, cx=min(LEFT + SOURCE_CX, clear.right) - x)


def source_top(spec: Spec, tone: Tone, cx: int = SOURCE_CX) -> int:
    """The y above which a slide's content must end; the line grows upwards."""
    spec.holds(Prose)
    spec.takes()
    style = _style(tone)
    lines = wrap(spec.runs(), style, cx)
    if lines is None or len(lines) > MAX_LINES:
        raise ComponentError(
            f"the source '{plain(spec.runs())[:40]}…' needs more than {MAX_LINES} lines"
        )
    return FOOT_BASELINE - (len(lines) - 1) * style.line - style.ascent


def draw(spec: Spec, box: Box, context: Context) -> Drawn:
    """The line at the slide's foot, in the columns of *box* that source_box() names."""
    style, foot = _style(context.tone), source_box(box)
    baseline = source_top(spec, context.tone, foot.cx) + style.ascent
    text = text_at("Source", foot.x, baseline, spec.runs(), style, cx=foot.cx)
    return Drawn([text], 0)
