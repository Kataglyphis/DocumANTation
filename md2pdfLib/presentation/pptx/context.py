"""What a component may know about the slide it is drawn on."""

from __future__ import annotations

import sys
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.content import Spec  # noqa: E402
from md2pdfLib.presentation.pptx.drawing import Drawn  # noqa: E402
from md2pdfLib.presentation.pptx.geometry import SLIDE, Box  # noqa: E402
from md2pdfLib.presentation.pptx.pictures import Picture, embed  # noqa: E402
from md2pdfLib.presentation.pptx.pptx_common import DeckParts  # noqa: E402
from md2pdfLib.presentation.pptx.tones import Tone  # noqa: E402


@dataclass(frozen=True)
class Context:
    """The slide a component is drawn on, and the services it may use."""

    parts: DeckParts
    slide: str
    """The slide's part name in the package."""
    tone: Tone
    bleed: Box
    """The area a component may paint up to the slide's edges; its text stays in its box."""
    folder: Path
    """The deck's directory, where its pictures lie."""
    draw: Callable[[Spec, Box, Context], Drawn]
    """Draws a nested component."""
    heading: int = 0
    """The room that ``title=`` takes in this row, whoever has the longest one."""

    @property
    def full(self) -> bool:
        """Whether the component has the whole slide to itself."""
        return self.bleed == SLIDE

    def on(self, tone: Tone) -> Context:
        """The context for children that stand on another tone."""
        return replace(self, tone=tone)

    def within(self, bleed: Box) -> Context:
        """The context for a child that may paint no further than *bleed*."""
        return replace(self, bleed=bleed, heading=0)

    def headed(self, heading: int) -> Context:
        """The context for a neighbour of components whose titles take *heading*."""
        return replace(self, heading=heading)

    def picture(self, path: str) -> Picture:
        """The picture file *path*, embedded in the deck once."""
        return embed(self.parts, self.slide, self.folder, path)


Draw = Callable[[Spec, Box, Context], Drawn]
