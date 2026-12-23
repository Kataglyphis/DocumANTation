"""What the whole deck says about itself: its metadata, its chapters and its slides' attributes."""

from __future__ import annotations

import json
import re
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import NamedTuple
from xml.sax.saxutils import unescape

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.drawing import ComponentError  # noqa: E402
from md2pdfLib.presentation.pptx.pptx_common import (  # noqa: E402
    MD2PDF_ROOT,
    SP_RE,
    TEXT_RE,
    DeckParts,
)
from md2pdfLib.presentation.pptx.tones import TONES, Tone  # noqa: E402

PRESENTATION_METADATA = MD2PDF_ROOT / "presentation/pandoc/metadata.yml"
PRESENTATION_FOLDER = MD2PDF_ROOT.parent / "data/presentation"
_SHARED_KEYS = ("author", "title", "subtitle")
_DECK_KEYS = (
    *_SHARED_KEYS, "date", "toc-title",
    "cover", "cover-alt", "cover-box", "cover-focus", "cover-tag", "cover-text",
)  # fmt: skip

_SLIDE_MARKER_RE = re.compile(r"<!--Brand Slide (\{.*?\})-->", re.S)
_ENTITIES = {"&quot;": '"', "&apos;": "'"}

SECTION_LAYOUT = "Section Header"
TITLE_LAYOUT = "Title Slide"


def read_metadata(deck_yml: Path | None = None) -> dict[str, str]:
    """The template's single-line keys from *deck_yml* over the shared file, or from that alone."""
    out: dict[str, str] = {}
    shared = _SHARED_KEYS if deck_yml else _DECK_KEYS
    for source, keys in ((PRESENTATION_METADATA, shared), (deck_yml, _DECK_KEYS)):
        if source is None or not source.is_file():
            continue
        text = source.read_text("utf-8")
        for key in keys:
            if m := re.search(rf"^{key}:[ \t]*([\"']?)(.*?)\1[ \t]*$", text, re.M):
                out[key] = m.group(2)
    if out.get("date") == "\\today":
        today = date.today()
        out["date"] = f"{today:%B} {today.day}, {today.year}"
    return {key: value for key, value in out.items() if value}


class Chapter(NamedTuple):
    """A section of the deck."""

    number: int
    title: str
    start: int
    """The position of its section slide in the deck, counted from 1."""
    slides: int
    """How many slides it has, the section slide included."""


def position(slide: str) -> int:
    """The number in a slide part's name, which is its place in a deck pandoc wrote."""
    return int(re.sub(r"\D", "", slide.rsplit("/", 1)[-1]))


def slide_text(sp: str) -> str:
    """The text of one shape as a reader sees it."""
    return "".join(unescape(text, _ENTITIES) for text in TEXT_RE.findall(sp))


def title_shape(xml: str) -> str | None:
    """The slide's title placeholder."""
    return next((sp for sp in SP_RE.findall(xml) if '"title"' in sp or '"ctrTitle"' in sp), None)


def slide_title(xml: str) -> str:
    """The slide's title, which names it in an error."""
    title = title_shape(xml)
    return slide_text(title) if title else "without a title"


@dataclass(frozen=True)
class Deck:
    """What a slide needs to know about the deck around it."""

    meta: Mapping[str, str]
    folder: Path
    chapters: tuple[Chapter, ...]

    def chapter_at(self, slide: str) -> Chapter:
        """The chapter that section slide *slide* opens."""
        return next(chapter for chapter in self.chapters if chapter.start == position(slide))


def read_deck(parts: DeckParts, metadata: Path | None = None) -> Deck:
    """The deck's metadata and chapters; its pictures lie beside *metadata*."""
    starts = sorted(
        (position(name), slide_title(parts.read(name)))
        for name in parts.slides
        if parts.layout_name(name) == SECTION_LAYOUT
    )
    # One end more than there are starts, so a deck without sections has no chapter.
    bounds = [start for start, _ in starts] + [len(parts.slides) + 1]
    chapters = tuple(
        Chapter(number, title, start, bounds[number] - start)
        for number, (start, title) in enumerate(starts, 1)
    )
    folder = metadata.parent if metadata else PRESENTATION_FOLDER
    return Deck(read_metadata(metadata), folder, chapters)


def take_attributes(xml: str) -> tuple[str, dict[str, str]]:
    """A slide without the attribute comments of components.lua, and what the first one says."""
    found = _SLIDE_MARKER_RE.search(xml)
    return _SLIDE_MARKER_RE.sub("", xml), json.loads(found.group(1)) if found else {}


def named_tone(attrs: Mapping[str, str], default: str = "white") -> Tone:
    """The tone that a slide's ``tone=`` names."""
    name = attrs.get("tone") or default
    if name not in TONES:
        raise ComponentError(f"tone={name} is unknown; use one of {', '.join(TONES)}")
    return TONES[name]
