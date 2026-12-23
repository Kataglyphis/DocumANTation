"""What a component may know about the slide it is drawn on."""

from __future__ import annotations

import sys
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace
from pathlib import Path

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.content import Spec  # noqa: E402
from md2pdfLib.presentation.pptx.drawing import Drawn  # noqa: E402
from md2pdfLib.presentation.pptx.films import film_shape  # noqa: E402
from md2pdfLib.presentation.pptx.geometry import SLIDE, Box  # noqa: E402
from md2pdfLib.presentation.pptx.pictures import Picture, Placement, embed  # noqa: E402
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
    drawn_charts: bool = False
    """Whether bars are shapes, which look the same in every program, and no Excel chart."""
    heading: int = 0
    """The room that ``title=`` takes in this row, whoever has the longest one."""
    sizes: Mapping[str, int] = field(default_factory=dict)
    """The largest size of each kind of large type that suits all neighbours in this row."""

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

    def sized(self, sizes: Mapping[str, int]) -> Context:
        """The context for components of a row whose large type is no larger than *sizes*."""
        return replace(self, sizes=sizes)

    def picture(self, path: str) -> Picture:
        """The picture file *path*, embedded in the deck once."""
        return embed(self.parts, self.slide, self.folder, path)

    def film(self, path: str, still: Placement, alt: str) -> str:
        """The film *path* on the place of its *still*, which it shows until somebody clicks it."""
        return film_shape(self.parts, self.slide, self.folder, path, still, alt)


Draw = Callable[[Spec, Box, Context], Drawn]
