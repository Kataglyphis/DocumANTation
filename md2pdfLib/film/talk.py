"""The clock of a talk that lost its pauses: a second of the recording is a second of the film."""

from __future__ import annotations

import wave
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path
from typing import NamedTuple

from md2pdfLib.film.artcraft import ArtCraftError
from md2pdfLib.film.motion import FPS

# Each piece of the voice comes and goes in this time, or every cut clicks.
CLICK = 0.012


class Cut(NamedTuple):
    """The piece of the recording from *begin* to *end* that starts at film second *at*."""

    at: float
    begin: float
    end: float


@dataclass(frozen=True)
class Talk:
    """The pieces of a recording that are *kept*, in its seconds; the film starts them at *at*."""

    kept: Sequence[tuple[float, float]]
    at: float = 0.0

    def __post_init__(self) -> None:
        if not self.kept:
            raise ArtCraftError("a talk keeps at least one piece of its recording")
        for begin, end in self.kept:
            if not 0 <= begin < end:
                raise ArtCraftError(f"the piece from {begin:g} to {end:g} s runs backwards")
        for (_, end), (begin, _) in pairwise(self.kept):
            if begin < end:
                raise ArtCraftError(f"the piece at {begin:g} s starts before the last one ends")

    @property
    def cuts(self) -> list[Cut]:
        """Every piece with the film second at which it starts."""
        out, at = [], self.at
        for begin, end in self.kept:
            out.append(Cut(at, begin, end))
            at += end - begin
        return out

    @property
    def end(self) -> float:
        """The film second at which the talk is over."""
        last = self.cuts[-1]
        return last.at + last.end - last.begin

    def film(self, recorded: float) -> float:
        """When the film says what the recording says at second *recorded*; a pause moves on."""
        for cut in self.cuts:
            if recorded <= cut.end:
                return cut.at + max(0.0, recorded - cut.begin)
        return self.end

    def words(self, spoken: dict[str, float]) -> dict[str, float]:
        """The film second of every word, from its second in the recording."""
        return {word: self.film(at) for word, at in spoken.items()}

    def frame(self, at: float) -> int:
        """The frame of the recording that film second *at* shows; it rests outside the talk."""
        shown = self.cuts[0]
        for cut in self.cuts:
            if at >= cut.at:
                shown = cut
        inside = min(max(0.0, at - shown.at), shown.end - shown.begin)
        return round((shown.begin + inside) * FPS)

    def cut_voice(self, recording: Path, out: Path, seconds: float | None = None) -> Path:
        """Write the kept pieces of the WAV *recording* to *out*, with silence up to *seconds*."""
        if seconds is not None and seconds < self.end:
            raise ArtCraftError(f"the talk ends at {self.end:g} s, the film at {seconds:g} s")
        with wave.open(str(recording), "rb") as source:
            rate, step = source.getframerate(), source.getsampwidth() * source.getnchannels()
            width, recorded = source.getsampwidth(), source.getnframes() / rate
            if self.kept[-1][1] > recorded + 0.5 / FPS:
                raise ArtCraftError(f"{recording.name} is over at {recorded:.2f} s")
            sound = bytearray(round(self.at * rate) * step)
            for cut in self.cuts:
                # From the film's own clock, so that rounding never adds up over the cuts.
                length = round((cut.at + cut.end - cut.begin) * rate) - len(sound) // step
                source.setpos(round(cut.begin * rate))
                piece = source.readframes(length)
                sound += _faded(piece, width, step, round(CLICK * rate))
                sound += bytes(length * step - len(piece))
            sound += bytes(max(0, round((seconds or 0) * rate) - len(sound) // step) * step)
            with wave.open(str(out), "wb") as film:
                film.setparams((source.getnchannels(), width, rate, 0, "NONE", ""))
                film.writeframes(bytes(sound))
        return out


def _faded(piece: bytes, width: int, step: int, frames: int) -> bytes:
    """*piece* of a sound that rises over its first *frames* and falls over its last ones."""
    if width == 1:
        raise ArtCraftError("the voice has 8 bits; record it with 16 or 24")
    out, count = bytearray(piece), len(piece) // step
    frames = min(frames, count // 2)
    for near in range(frames):
        for frame in (near, count - 1 - near):
            for at in range(frame * step, (frame + 1) * step, width):
                value = int.from_bytes(out[at : at + width], "little", signed=True)
                value = round(value * near / frames)
                out[at : at + width] = value.to_bytes(width, "little", signed=True)
    return bytes(out)
