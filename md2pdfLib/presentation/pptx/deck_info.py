"""What the whole deck says about itself: its metadata, its chapters and its slides' attributes."""

from __future__ import annotations

import json
import re
import sys
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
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
    ENTITIES,
    MD2PDF_ROOT,
    SP_RE,
    DeckParts,
    rels_part,
)
from md2pdfLib.presentation.pptx.tones import TONES, Tone  # noqa: E402

PRESENTATION_METADATA = MD2PDF_ROOT / "presentation/pandoc/metadata.yml"
PRESENTATION_FOLDER = MD2PDF_ROOT.parent / "data/presentation"
_SHARED_KEYS = ("author", "title", "subtitle")
_DECK_KEYS = (
    *_SHARED_KEYS, "date", "toc-title",
    "cover", "cover-alt", "cover-box", "cover-focus", "cover-tag", "cover-text",
    "opening", "opening-alt", "opening-still", "charts",
)  # fmt: skip

_SLIDE_MARKER_RE = re.compile(r"<!--Brand Slide (\{.*?\})-->", re.S)
# A slide's text and its line breaks, in reading order.
_READ_RE = re.compile(r"<a:t>(.*?)</a:t>|<a:br\b", re.S)
_JUMP_RE = re.compile(r'<a:hlinkClick r:id="([^"]+)" action="ppaction://hlinksldjump"')
_SLIDE_TARGET_RE = re.compile(r'Id="([^"]+)"[^>]*Target="(slide\d+\.xml)"')

SECTION_LAYOUT = "Section Header"
TITLE_LAYOUT = "Title Slide"


def _scalar(raw: str) -> str:
    """The text of a one-line YAML value, without its quotes or its comment."""
    raw = raw.strip()
    if found := re.match(r'"(?:[^"\\]|\\.)*"', raw):
        try:
            return json.loads(found.group(0))
        except ValueError as exc:
            raise ComponentError(f"deck.yml: cannot read {found.group(0)}") from exc
    if found := re.match(r"'((?:[^']|'')*)'", raw):
        return found.group(1).replace("''", "'")
    return re.split(r"(?:^|\s)#", raw, maxsplit=1)[0].strip()


def _values(path: Path | None, keys: Iterable[str]) -> dict[str, str]:
    """Those of *keys* that the YAML file at *path* sets, a list joined by commas."""
    text = path.read_text("utf-8") if path and path.is_file() else ""
    out: dict[str, str] = {}
    for key in keys:
        if found := re.search(rf"^{key}:(.*)((?:\n[ \t]*-[ \t].*)*)", text, re.M):
            entries = [line.strip()[1:] for line in found.group(2).split("\n") if line.strip()]
            out[key] = ", ".join(map(_scalar, entries or [found.group(1)]))
    return out


def read_metadata(deck_yml: Path | None = None) -> dict[str, str]:
    """The template's keys from *deck_yml* over the shared file's, or from the shared one alone."""
    shared = _SHARED_KEYS if deck_yml else _DECK_KEYS
    values = _values(PRESENTATION_METADATA, shared) | _values(deck_yml, _DECK_KEYS)
    if values.get("date") == "\\today":
        today = date.today()
        values["date"] = f"{today:%B} {today.day}, {today.year}"
    return {key: value for key, value in values.items() if value}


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
    """The text of one shape as a reader sees it, a line break as a newline."""
    return "".join(
        unescape(found.group(1), ENTITIES) if found.group(1) is not None else "\n"
        for found in _READ_RE.finditer(sp)
    )


def title_shape(xml: str) -> str | None:
    """The slide's title placeholder."""
    return next((sp for sp in SP_RE.findall(xml) if '"title"' in sp or '"ctrTitle"' in sp), None)


def slide_title(xml: str) -> str:
    """The slide's title on one line, which names it in an error and in the contents."""
    title = title_shape(xml)
    return slide_text(title).replace("\n", " ") if title else "without a title"


@dataclass(frozen=True)
class Deck:
    """What a slide needs to know about the deck around it."""

    meta: Mapping[str, str]
    folder: Path
    chapters: tuple[Chapter, ...]
    contents: str = ""
    """The slide part that pandoc wrote for ``--toc``, "" when the deck has none."""
    anchors: Mapping[str, str] = field(default_factory=dict)
    """A heading's identifier to the file name of its slide."""

    @property
    def drawn_charts(self) -> bool:
        """Whether ``charts: shapes`` asks for bars that look the same in every program."""
        kind = self.meta.get("charts", "excel")
        if kind not in ("excel", "shapes"):
            raise ComponentError(f"charts: {kind} is unknown in deck.yml; use excel or shapes")
        return kind == "shapes"

    def chapter_at(self, slide: str) -> Chapter:
        """The chapter that section slide *slide* opens."""
        return next(chapter for chapter in self.chapters if chapter.start == position(slide))


def _jumps(parts: DeckParts, slide: str) -> list[int]:
    """The positions of the slides that the links on *slide* lead to, in reading order."""
    targets = dict(_SLIDE_TARGET_RE.findall(parts.read(rels_part(slide))))
    ids = _JUMP_RE.findall(parts.read(slide))
    return [position(targets[rel_id]) for rel_id in ids if rel_id in targets]


def _contents(parts: DeckParts, chapters: tuple[Chapter, ...]) -> str:
    """The slide of ``--toc``: right behind the title slide, one link to each chapter in turn."""
    slides = sorted(parts.slides, key=position)
    behind = 1 if slides and parts.layout_name(slides[0]) == TITLE_LAYOUT else 0
    if len(slides) <= behind:
        return ""
    slide = slides[behind]
    if chapters:
        return slide if _jumps(parts, slide) == [chapter.start for chapter in chapters] else ""
    # Without a chapter it is known by its title, the only one that components.lua did not mark.
    title = title_shape(parts.read(slide))
    return slide if title and not _SLIDE_MARKER_RE.search(title) else ""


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
    anchors = {
        attrs["id"]: name.rsplit("/", 1)[-1]
        for name in parts.slides
        if "id" in (attrs := take_attributes(parts.read(name))[1])
    }
    folder = metadata.parent if metadata else PRESENTATION_FOLDER
    contents = _contents(parts, chapters)
    return Deck(read_metadata(metadata), folder, chapters, contents, anchors)


def take_attributes(xml: str) -> tuple[str, dict[str, str]]:
    """A slide without the comments of components.lua, and what the one in its title says."""
    # The contents slide repeats the headings of all chapters, comments included.
    found = _SLIDE_MARKER_RE.search(title_shape(xml) or "")
    return _SLIDE_MARKER_RE.sub("", xml), json.loads(found.group(1)) if found else {}


def named_tone(attrs: Mapping[str, str], default: str = "white") -> Tone:
    """The tone that a slide's ``tone=`` names."""
    name = attrs.get("tone") or default
    if name not in TONES:
        raise ComponentError(f"tone={name} is unknown; use one of {', '.join(TONES)}")
    return TONES[name]
