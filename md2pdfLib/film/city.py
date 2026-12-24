"""A flight over a city that looks like a chip, one district for each topic of a talk."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import asdict, dataclass, field
from itertools import pairwise
from pathlib import Path

from md2pdfLib.film.artcraft import ArtCraftError
from md2pdfLib.film.board import HIGH, KINDS, WIDE, Area, Lights, Pen, district, ground
from md2pdfLib.film.browser import render
from md2pdfLib.film.ffmpeg import film_of
from md2pdfLib.film.motion import FPS
from md2pdfLib.film.plates import css
from md2pdfLib.film.talk import Talk
from md2pdfLib.presentation.pptx.tones import ACCENT, GOLD

# From the board's edge to the first district, and the width of a street.
EDGE, STREET = 8.0, 4.0
MOST = 12
# How much of the board a kind takes beside its neighbours.
_WIDTHS = {"arrows": 1.2, "blocks": 1.15, "cat": 1.3, "graph": 1.35, "bars": 0.8, "network": 0.85}


@dataclass(frozen=True)
class District:
    """One topic: its *name* in the script, the *label* on the board, and what it looks like."""

    name: str
    label: str
    kind: str


@dataclass(frozen=True)
class City:
    """One to twelve *districts*, laid out in rows."""

    districts: Sequence[District]
    lights: Lights = field(default_factory=Lights)

    def __post_init__(self) -> None:
        names = [topic.name for topic in self.districts]
        if not 1 <= len(names) <= MOST:
            raise ArtCraftError(f"a city has 1 to {MOST} districts, not {len(names)}")
        if len(set(names)) < len(names):
            raise ArtCraftError("two districts of the city have one name")
        for topic in self.districts:
            if topic.kind not in KINDS:
                raise ArtCraftError(f"no district looks like '{topic.kind}': {', '.join(KINDS)}")

    @property
    def rows(self) -> list[list[District]]:
        """The districts in one, two or three rows."""
        count = 1 + (len(self.districts) > 2) + (len(self.districts) > 6)
        short, longer = divmod(len(self.districts), count)
        out, at = [], 0
        for row in range(count):
            size = short + (row < longer)
            out.append(list(self.districts[at : at + size]))
            at += size
        return out

    def areas(self) -> dict[str, Area]:
        """Where each district lies on the board."""
        out: dict[str, Area] = {}
        high = (HIGH - 2 * EDGE - (len(self.rows) - 1) * STREET) / len(self.rows)
        for number, row in enumerate(self.rows):
            shares = [_WIDTHS.get(topic.kind, 1.0) for topic in row]
            room = WIDE - 2 * EDGE - (len(row) - 1) * STREET
            x, y = EDGE, EDGE + number * (high + STREET)
            for topic, share in zip(row, shares, strict=True):
                wide = room * share / sum(shares)
                out[topic.name] = Area(x, y, wide, high)
                x += wide + STREET
        return out

    def streets(self) -> tuple[list[Area], list[Area]]:
        """The streets across the board, and the ones down between neighbours."""
        areas, across, down = self.areas(), [], []
        for number, row in enumerate(self.rows):
            first = areas[row[0].name]
            if number:
                across.append(Area(4, first.y - STREET, WIDE - 8, STREET))
            for left, right in pairwise(areas[topic.name] for topic in row):
                x = left.x + left.wide
                down.append(Area(x, left.y - STREET / 2, right.x - x, left.high + STREET))
        # The board's own edge carries wires too, so that a single row has a street.
        return [Area(4, EDGE - 3.4, WIDE - 8, 3), *across, Area(4, HIGH - 7.6, WIDE - 8, 3)], down

    def sheets(self, font: Path) -> dict[str, str]:
        """The drawings of the board, for the renderer."""
        pen, areas = Pen(self.lights), self.areas()
        ground(pen, *self.streets())
        for topic in self.districts:
            district(pen, areas[topic.name], topic.kind, topic.label)
        return pen.sheets(font)


@dataclass(frozen=True)
class Camera:
    """A place to look at on the board, and how; angles in radians, shifts in half frames."""

    x: float
    y: float
    dist: float
    z: float = 1.2
    yaw: float = 0.0
    elev: float = 0.88
    """How steep the camera looks down; 0 lies on the street."""
    right: float = 0.0
    """How far the place moves right of the middle; a speaker on the right needs about -0.4."""
    up: float = 0.0
    zoom: float = 3.0
    blur: float = 0.4
    """How soft everything outside the focus is."""
    focus: float = 1.0


@dataclass(frozen=True)
class Speaker:
    """A person cut out of a recording, at the lower right in front of the city."""

    frames: Path
    """A folder with one transparent picture for each frame, as ``person.cut_person`` writes it."""
    talk: Talk
    size: float = 1.0
    zooms: Sequence[float] = (1.0, 1.09)
    """The size changes with every cut of the talk, or the jump shows."""
    glow: str = GOLD
    """The colour of the light that the city throws on the person."""


@dataclass
class Flight:
    """The camera's way over a *city* in *seconds*, and what lights up on it."""

    city: City
    seconds: float
    speaker: Speaker | None = None
    keys: list[tuple[float, float, Camera]] = field(default_factory=list)
    lit: dict[str, float] = field(default_factory=dict)
    all_lit: float | None = None
    turned: tuple[float, str] | None = None
    dark: list[tuple[float, float, float]] = field(default_factory=list)
    rings: list[tuple[float, float, float]] = field(default_factory=list)

    def look(self, camera: Camera, at: float, travel: float = 1.2) -> None:
        """Arrive at *camera* at second *at*, after *travel* seconds."""
        if not 0 <= at <= self.seconds or travel <= 0:
            raise ArtCraftError(f"the camera arrives at {at:g} s of a {self.seconds:g} s film")
        if self.keys and at <= self.keys[-1][0]:
            raise ArtCraftError(f"the camera cannot arrive at {at:g} s, it is further already")
        self.keys.append((at, travel, camera))

    def street(self, at: float, travel: float = 1.5, number: int = 0) -> None:
        """Look along a street from just above the ground."""
        street = self.city.streets()[0][number]
        camera = Camera(street.x + 22, street.middle[1], 13, yaw=1.45, elev=0.3, up=-0.1, zoom=2.3)
        self.look(camera, at, travel)

    def wide(self, at: float, travel: float = 1.7, *, yaw: float = 0.12) -> None:
        """Look at the whole city; what is said over it stands in the dark above."""
        right = -0.3 if self.speaker else 0.0
        camera = Camera(WIDE / 2, HIGH / 2 + 2, 150, yaw=yaw, elev=0.7, right=right, blur=1.4)
        self.look(camera, at, travel)

    def visit(self, name: str, at: float, travel: float = 0.8) -> None:
        """Fly to the district *name* and light it when it is spoken of, at second *at*."""
        areas = self.city.areas()
        if name not in areas:
            raise ArtCraftError(f"the city has no district '{name}': {', '.join(areas)}")
        area = areas[name]
        (x, y), right = area.middle, -0.44 if self.speaker else 0.0
        # A little turn, each time to the other side, or the flight looks like a slide show.
        yaw = 0.14 if len(self.keys) % 2 else -0.12
        dist = max(area.wide, area.high * 1.35) * 1.75
        self.look(Camera(x, y + 0.5, dist, yaw=yaw, right=right, up=0.05), at, travel)
        self.lit.setdefault(name, at)

    def light_all(self, at: float) -> None:
        """Light every district from second *at* on."""
        self.all_lit = at

    def turn(self, at: float, color: str = ACCENT) -> None:
        """Turn all light to one *color*, for the last part of a talk."""
        self.turned = at, color

    def dim(self, start: float, end: float, reach: float = 0.5) -> None:
        """Darken the upper *reach* of the city, never the speaker, so that a text can be read."""
        if not start < end:
            raise ArtCraftError(f"the city cannot be dark from {start:g} to {end:g} s")
        self.dark.append((start, end, reach))

    def ring(self, at: float, name: str) -> None:
        """Send a ring of light over the city from the district *name*, for a click or a hit."""
        self.rings.append((at, *self.city.areas()[name].middle))

    def scene(self) -> dict[str, object]:
        """Everything the renderer has to know, as plain values."""
        if not self.keys:
            raise ArtCraftError("the flight goes nowhere: give it a look, a street or a visit")
        across, down = self.city.streets()
        scene: dict[str, object] = {
            "fps": FPS,
            "seconds": self.seconds,
            "areas": self.city.areas(),
            "streets": {"across": across, "down": down},
            "keys": [{"at": at, "travel": go} | asdict(camera) for at, go, camera in self.keys],
            "lit": self.lit,
            "allLit": self.all_lit,
            "turned": self.turned and {"at": self.turned[0], "color": css(self.turned[1])},
            "dark": self.dark,
            "rings": self.rings,
            "pulse": css(self.city.lights.bright),
        }
        if self.speaker:
            talk = self.speaker.talk
            scene["speaker"] = {
                "cuts": talk.cuts,
                "end": talk.end,
                "frames": [talk.frame(at / FPS) for at in range(round(self.seconds * FPS))],
                "size": self.speaker.size,
                "zooms": list(self.speaker.zooms),
                "glow": css(self.speaker.glow),
            }
        return scene

    def film(self, out: Path, *, quality: int = 24) -> Path:
        """Render the flight to the MP4 *out*; its single pictures stay in a folder beside it.

        *quality* is the number of looks that make one picture; four are enough for a draft.
        """
        frames = out.with_suffix("")
        count = round(self.seconds * FPS)
        render(self, frames, range(count), quality=quality)
        return film_of(frames, count, out)

    def still(self, at: float, out: Path) -> Path:
        """Render only the frame at second *at* to the JPEG *out*."""
        frame = round(at * FPS)
        folder = out.with_suffix("")
        render(self, folder, range(frame, frame + 1), quality=24)
        (folder / f"{frame:04d}.jpg").replace(out)
        folder.rmdir()
        return out
