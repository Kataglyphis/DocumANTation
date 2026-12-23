"""The plan of a film: which picture, text, frame and mark is on screen when."""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from md2pdfLib.film import motion
from md2pdfLib.film.artcraft import ArtCraftError
from md2pdfLib.film.motion import FPS, MIDDLE, SIZE, Key, View, on_frame
from md2pdfLib.film.mp4 import read_film
from md2pdfLib.film.plates import Frame, Plate, Question, Text
from md2pdfLib.presentation.pptx.pictures import pixel_size

# A text stands this long, and longer for each word, or nobody can read it.
READ, READ_WORD = 1.0, 0.3
STILLS, FILMS = (".png", ".jpg", ".jpeg"), (".mp4", ".mov")
# The kinds from the lowest track to the highest.
_LAYERS = ("picture", "frame", "text", "mark")


@dataclass(frozen=True)
class Clip:
    """One file on the timeline from *start* to *end*, with the keys that move it."""

    kind: str
    name: str
    file: Path
    start: float
    end: float
    keys: tuple[Key, ...] = ()
    plate: Plate | None = None
    """What draws the file, for a clip that is not there yet."""
    source_start: float = 0.0
    """The second of a film at which the clip starts."""


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40] or "plate"


@dataclass
class Plan:
    """A film of *seconds* called *name*; its plates are drawn into *folder*."""

    name: str
    seconds: float
    folder: Path
    sound: Path | None = None
    clips: list[Clip] = field(default_factory=list)

    def picture(
        self,
        file: Path,
        start: float,
        end: float,
        views: Sequence[View] = (),
        *,
        source_start: float = 0.0,
        up: float = 0.0,
        down: float = 0.0,
    ) -> None:
        """Show a still or a film, filling the frame or as the camera's *views* say.

        *up* and *down* are the seconds of its fades. A film plays in its own speed.
        """
        if not file.is_file():
            raise ArtCraftError(f"no picture {file}")
        if file.suffix.lower() in STILLS:
            _, cx, cy = pixel_size(file.read_bytes())
        elif file.suffix.lower() in FILMS:
            cx, cy, seconds = read_film(file)
            if source_start + end - start > seconds + 0.5 / FPS:
                raise ArtCraftError(
                    f"{file.name} has {seconds:.2f} s, too few for {start:g} to {end:g} s"
                )
        else:
            raise ArtCraftError(f"{file.name} is none of {', '.join(STILLS + FILMS)}")
        whole = View(start, cx / 2, cy / 2, max(SIZE[0] / cx, SIZE[1] / cy))
        keys = motion.camera(tuple(views) or (whole,), start, end)
        keys += motion.fade(start, end, up, down)
        self._add(Clip("picture", file.stem, file, start, end, tuple(keys), None, source_start))

    def text(self, text: Text, start: float, end: float) -> None:
        """Show a text; it drifts in and fades out, unless the film ends with it."""
        needed = READ + READ_WORD * len(text.words.split())
        if end - start < needed - 0.5 / FPS:
            raise ArtCraftError(f"'{text.words}' needs {needed:.1f} s to be read")
        self._plate("text", text, start, end, motion.drift(start, MIDDLE))

    def frame(self, frame: Frame, start: float, end: float) -> None:
        """Snap a frame on what matters."""
        middle = frame.middle
        hold = [Key("motion", param, start, middle) for param in ("anchor", "position")]
        self._plate("frame", frame, start, end, [*hold, *motion.snap(start)])

    def mark(self, mark: Question, start: float, end: float) -> None:
        """Pop up a question mark that sways."""
        self._plate("mark", mark, start, end, motion.wobble(start, end, MIDDLE))

    def _plate(self, kind: str, plate: Plate, start: float, end: float, keys: list[Key]) -> None:
        down = 0.0 if end >= self.seconds - 0.5 / FPS else motion.POP_OUT
        keys = [*keys, *motion.fade(start, end, down=down)]
        number = 1 + sum(clip.plate is not None for clip in self.clips)
        file = self.folder / f"{number:02d}-{kind}-{_slug(plate.words)}.png"
        self._add(Clip(kind, plate.words, file, start, end, tuple(keys), plate))

    def _add(self, clip: Clip) -> None:
        if not 0 <= clip.start < clip.end <= self.seconds + 0.5 / FPS:
            raise ArtCraftError(
                f"'{clip.name}' from {clip.start:g} to {clip.end:g} s leaves the "
                f"{self.seconds:g} s film"
            )
        self.clips.append(clip)

    def tracks(self) -> list[tuple[int, Clip]]:
        """Every clip with its video track; what comes later in a layer lies above."""
        out: list[tuple[int, Clip]] = []
        # Track 1 holds the matte in the ground's colour.
        base = 1
        for kind in _LAYERS:
            placed: list[tuple[int, Clip]] = []
            for clip in sorted((c for c in self.clips if c.kind == kind), key=lambda c: c.start):
                below = [track for track, other in placed if _overlap(clip, other)]
                placed.append((max(below, default=base) + 1, clip))
            base = max((track for track, _ in placed), default=base)
            out += placed
        return out

    def cues(self) -> str:
        """The film as a Markdown table, for the speaker and for the score."""
        rows = [
            f"| {clip.start:.2f} | {clip.end:.2f} | {clip.kind} | {clip.name} |"
            for clip in sorted(self.clips, key=lambda clip: (clip.start, clip.end))
        ]
        return "\n".join(
            ["| Start | End | What | It says |", "| --- | --- | --- | --- |", *rows, ""]
        )


def _overlap(one: Clip, other: Clip) -> bool:
    return on_frame(one.start) < on_frame(other.end) and on_frame(other.start) < on_frame(one.end)


def plates(clips: Iterable[Clip]) -> dict[Path, Plate]:
    """The plates that have to be drawn for *clips*."""
    return {clip.file: clip.plate for clip in clips if clip.plate}
