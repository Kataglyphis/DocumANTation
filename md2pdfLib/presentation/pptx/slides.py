"""Give every slide that pandoc wrote the deck's look; see docs/deck-components.md."""

from __future__ import annotations

import sys
from pathlib import Path

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.content_slide import draw_content  # noqa: E402
from md2pdfLib.presentation.pptx.contents_slide import draw_contents, is_contents  # noqa: E402
from md2pdfLib.presentation.pptx.deck_info import (  # noqa: E402
    SECTION_LAYOUT,
    TITLE_LAYOUT,
    Deck,
    read_deck,
    slide_title,
    take_attributes,
)
from md2pdfLib.presentation.pptx.drawing import ComponentError  # noqa: E402
from md2pdfLib.presentation.pptx.package import relate_links  # noqa: E402
from md2pdfLib.presentation.pptx.pptx_common import DeckParts, edit_slides  # noqa: E402
from md2pdfLib.presentation.pptx.section_slide import draw_section  # noqa: E402
from md2pdfLib.presentation.pptx.title_slide import draw_title  # noqa: E402


def draw_slide(xml: str, parts: DeckParts, slide: str, deck: Deck) -> str:
    """One slide, drawn by what pandoc made it for."""
    xml, attrs = take_attributes(xml)
    layout = parts.layout_name(slide)
    if layout == TITLE_LAYOUT:
        return draw_title(xml, parts, slide, deck)
    if layout == SECTION_LAYOUT:
        return draw_section(xml, attrs, parts, slide, deck)
    if is_contents(xml, deck.chapters):
        return draw_contents(xml, parts, slide, deck)
    return draw_content(xml, attrs, parts, slide, deck)


def draw_slides(path: Path, metadata: Path | None = None) -> int:
    """Draw every slide of the deck at *path*; *metadata* is its deck.yml."""
    deck: Deck | None = None

    def transform(parts: DeckParts, slide: str, xml: str) -> str:
        nonlocal deck
        deck = deck or read_deck(parts, metadata)
        try:
            return relate_links(parts, slide, draw_slide(xml, parts, slide, deck))
        except ComponentError as exc:
            raise ComponentError(f"slide '{slide_title(xml)}': {exc}") from exc

    return edit_slides(path, transform)
