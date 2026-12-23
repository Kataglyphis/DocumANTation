"""Texts, frames and question marks as transparent pictures of the film's size, by PhotoCraft."""

from __future__ import annotations

import re
from collections.abc import Mapping
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from md2pdfLib.film import artcraft
from md2pdfLib.film.artcraft import ArtCraftError, Command
from md2pdfLib.film.motion import SIZE, Box
from md2pdfLib.presentation.pptx.geometry import EMU_PER_POINT
from md2pdfLib.presentation.pptx.pptx_common import brand_tokens
from md2pdfLib.presentation.pptx.tones import ACCENT, INK, NIGHT, PALE
from md2pdfLib.presentation.pptx.typeset import Style, measure

# What a phone still shows, and what a reader still reads there.
MARGIN, SMALLEST = 60, 34
LEADING = 1.12
FRAME_LINE, TAG_SIZE, TAG_PADDING, TAG_HEIGHT = 6, 34, 16, 1.35
_ACCENTED_RE = re.compile(r"\*([^*]+)\*")


def css(color: str) -> str:
    """A bare brand colour as ArtCraft reads it."""
    return f"#{color.lower()}"


def width(text: str, size: float) -> float:
    """The width of bold *text* in pixels at *size* pixels."""
    # The plates have 72 pixels an inch, so a point is a pixel.
    return measure(text, Style(round(size * 100), INK, bold=True)) / EMU_PER_POINT


def _type(text: str, x: float, y: float, size: float, color: str, **more: object) -> Command:
    params = {"x": x, "y": y, "text": text, "size": size, "color": css(color)}
    font = {"font": brand_tokens()["fonts"]["main"], "fontStyle": "Bold"}
    return Command("type.create", params | font | more)


@dataclass(frozen=True)
class Text:
    """One or more *lines* from the first baseline at *at*; ``*stars*`` set words in the accent."""

    lines: tuple[str, ...]
    at: tuple[float, float]
    size: float = 84

    @property
    def words(self) -> str:
        """What the text says."""
        return _ACCENTED_RE.sub(r"\1", " ".join(self.lines))

    def commands(self) -> list[Command]:
        """What draws the text, refused when it is too small or leaves the safe area."""
        if self.size < SMALLEST:
            raise ArtCraftError(f"'{self.words}' at {self.size:g} pixels is under {SMALLEST}")
        x, y = self.at
        out = []
        for line in self.lines:
            said = _ACCENTED_RE.sub(r"\1", line)
            if x < MARGIN or x + width(said, self.size) > SIZE[0] - MARGIN:
                raise ArtCraftError(f"'{said}' does not fit beside the {MARGIN} pixel margin")
            if y - self.size * 0.72 < MARGIN or y > SIZE[1] - MARGIN:
                raise ArtCraftError(f"'{said}' is not {MARGIN} pixels off the upper and lower edge")
            out.append(_type(said, x, y, self.size, PALE, name=said))
            for order, found in enumerate(_ACCENTED_RE.finditer(line)):
                # Every pair of stars before a word shifts it by two characters.
                start = found.start() - 2 * order
                span = [start, start + len(found.group(1))]
                out.append(Command("type.setStyle", {"range": span, "color": css(ACCENT)}))
            y += self.size * LEADING
        return out


@dataclass(frozen=True)
class Frame:
    """The detector's frame on *box* (left, top, right, bottom), with a name *tag*."""

    box: Box
    tag: str = ""

    @property
    def words(self) -> str:
        """The tag, or that there is none."""
        return self.tag or "a frame without a tag"

    @property
    def middle(self) -> tuple[float, float]:
        """The point that the frame closes in on."""
        left, top, right, bottom = self.box
        return (left + right) / 2, (top + bottom) / 2

    def commands(self) -> list[Command]:
        """What draws the frame and its tag, the tag inside where the picture ends above it."""
        left, top, right, bottom = self.box
        if not (0 <= left < right and 0 <= top < bottom):
            raise ArtCraftError(f"the frame '{self.words}' has no box: left, top, right, bottom")
        stroke = {"width": FRAME_LINE, "color": css(ACCENT), "align": "inside"}
        rect = [left, top, right - left, bottom - top]
        out = [Command("shape.create", {"rect": rect, "fill": None, "stroke": stroke})]
        if self.tag:
            high = round(TAG_SIZE * TAG_HEIGHT)
            above = top - high if top >= high else top
            plate = [left, above, width(self.tag, TAG_SIZE) + 2 * TAG_PADDING, high + 1]
            baseline = above + high / 2 + TAG_SIZE * 0.36
            out += [
                Command("shape.create", {"rect": plate, "fill": css(ACCENT)}),
                _type(self.tag, left + TAG_PADDING, baseline, TAG_SIZE, NIGHT),
            ]
        return out


@dataclass(frozen=True)
class Question:
    """A tilted question mark whose middle is *at*: somebody is puzzled."""

    at: tuple[float, float]
    size: float = 300
    tilt: float = -12
    edge: str = NIGHT
    """The colour of its rim, which keeps it readable on a picture."""

    words = "?"

    def commands(self) -> list[Command]:
        """What draws the mark."""
        x, y = self.at
        rim = {"size": round(self.size * 0.045), "position": "outside", "color": css(self.edge)}
        # A mark stands on its baseline, so its middle is half a capital above it.
        return [
            _type("?", x, y + self.size * 0.36, self.size, ACCENT, align="center"),
            Command("layer.layerStyle.stroke", rim),
            Command("edit.transform", {"rotate": self.tilt, "reference": [x, y]}),
        ]


Plate = Text | Frame | Question


def draw_plate(plate: Plate, out: Path) -> Path:
    """Draw *plate* to the PNG *out*, with a ``.pcraft`` beside it whose text stays editable."""
    new = {"width": SIZE[0], "height": SIZE[1], "resolution": 72, "background": "transparent"}
    editable = out.with_suffix(".pcraft")
    artcraft.photo(plate.commands(), editable, new=new)
    return artcraft.photo_convert(editable, out)


def draw_plates(plates: Mapping[Path, Plate]) -> None:
    """Draw every plate to its file, a few at a time."""
    with ThreadPoolExecutor(artcraft.MAX_PROGRAMS) as pool:
        list(pool.map(draw_plate, plates.values(), plates))
