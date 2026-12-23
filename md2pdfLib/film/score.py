"""A small score for a film, played by SoundCraft's own synths; every time is in seconds."""

from __future__ import annotations

import wave
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import NamedTuple

from md2pdfLib.film import artcraft
from md2pdfLib.film.artcraft import ArtCraftError, Command

# SoundCraft counts notes in ticks, 960 for each beat of a new session's 120 a minute.
TICKS, SAMPLE_RATE = 1920, 48000
SHORTEST_TICKS = 20
# Shares of full scale: the loudest moment of a score, and the least that a note must reach.
LOUD, AUDIBLE = 0.05, 0.015
_SAW, _SQUARE, _SINE, _TRIANGLE = range(4)
# How long one note of a slur reaches into the next, so that the synth glides between them.
SLUR = 0.03


class Voice(NamedTuple):
    """An instrument of SoundCraft with its settings, its volume in dB and its reverb in %."""

    params: Mapping[str, int]
    db: int
    reverb: int
    instrument: str = "subtractive_synth"


def _synth(one: int, two: int, mix: int, cutoff: int, envelope: Sequence[int], **more: int):
    """The settings of two oscillators, a filter and an attack, decay, sustain, release."""
    names = ("amp_attack", "amp_decay", "amp_sustain", "amp_release")
    waves = {"osc1_wave": one, "osc2_wave": two, "osc_mix": mix, "cutoff": cutoff}
    return waves | dict(zip(names, envelope, strict=True)) | more


VOICES = {
    "bass": Voice(
        _synth(_TRIANGLE, _SINE, 40, 700, (3, 260, 0, 120), resonance=10, filter_env_amount=25),
        12,
        10,
    ),
    "pluck": Voice(
        _synth(
            *(_TRIANGLE, _SQUARE, 22, 1500, (1, 170, 0, 90)),
            osc2_detune=4,
            resonance=12,
            filter_env_amount=35,
            filter_decay=120,
        ),
        9,
        22,
    ),
    "pop": Voice(_synth(_SINE, _SINE, 0, 9000, (1, 90, 0, 40), glide=35), 4, 8),
    "ding": Voice(
        _synth(*(_SINE, _TRIANGLE, 25, 8000, (1, 700, 0, 500)), osc2_semitones=12, osc2_detune=0),
        2,
        28,
    ),
    # The glide makes the whistle and the meow; without it both are plain tunes.
    "whistle": Voice(
        _synth(
            *(_SINE, _TRIANGLE, 25, 9000, (15, 100, 90, 80)),
            osc2_detune=3,
            resonance=0,
            filter_env_amount=0,
            glide=420,
        ),
        2,
        14,
    ),
    "meow": Voice(
        _synth(
            *(_SAW, _SQUARE, 30, 620, (45, 200, 80, 130)),
            osc2_detune=6,
            resonance=55,
            filter_env_amount=45,
            filter_attack=130,
            filter_decay=260,
            filter_sustain=25,
            filter_release=120,
            glide=170,
        ),
        6,
        12,
    ),
    "tick": Voice({"hat_decay": 22}, 1, 4, "drum_synth"),
}


class Note(NamedTuple):
    """One note of a voice; the pitch is a MIDI number, the velocity runs to 127."""

    at: float
    pitch: int
    length: float = 0.12
    velocity: int = 96


class Score:
    """The notes of every voice for a film of so many *seconds*."""

    def __init__(self, seconds: float) -> None:
        self.seconds = seconds
        self.notes: dict[str, list[Note]] = {voice: [] for voice in VOICES}

    def note(
        self, voice: str, at: float, pitch: int, length: float = 0.12, velocity: int = 96
    ) -> None:
        """Play one note, which must lie inside the film."""
        if voice not in VOICES:
            raise ArtCraftError(f"no voice {voice}; use {', '.join(VOICES)}")
        if at < 0 or at + length > self.seconds:
            raise ArtCraftError(
                f"a {voice} from {at:.2f} to {at + length:.2f} s leaves the {self.seconds:g} s film"
            )
        self.notes[voice].append(Note(at, pitch, length, max(1, min(127, velocity))))

    def glide(
        self, voice: str, at: float, steps: Sequence[tuple[int, float]], velocity: int = 100
    ) -> None:
        """One slurred sound of (pitch, seconds) steps, whose overlap makes the synth glide."""
        for number, (pitch, length) in enumerate(steps, 1):
            slur = SLUR if number < len(steps) else 0
            self.note(voice, at, pitch, length + slur, velocity)
            at += length

    def pop(self, at: float, pitch: int = 76) -> None:
        """Something appears."""
        self.glide("pop", at, [(pitch, 0.03), (pitch + 12, 0.07)])

    def ding(self, at: float, *pitches: int) -> None:
        """Something is right."""
        for number, pitch in enumerate(pitches or (79, 84)):
            self.note("ding", at + number * 0.11, pitch, 0.5, 92)

    def typing(self, start: float, end: float) -> None:
        """Somebody types, in an uneven rhythm that is the same in every build."""
        at, key = start, 0
        while at < end:
            self.note("tick", at, 42, 0.02, 60 + key * 37 % 45)
            at += 0.075 + 0.045 * (key * 7 % 5) / 4
            key += 1

    def huh(self, at: float, up: int = 0) -> None:
        """A puzzled animal asks; *up* moves it by so many semitones."""
        steps = ((66, 0.10), (72, 0.20), (69, 0.13), (79, 0.26))
        self.glide("meow", at, [(pitch + up, length) for pitch, length in steps])

    def turn(self, at: float) -> None:
        """Something falls over: a whistle down and a thump."""
        self.glide("whistle", at, [(91, 0.06), (67, 0.62)])
        self.note("bass", at + 0.72, 33, 0.3, 120)
        self.note("bass", at + 0.74, 45, 0.3, 110)

    def sneak(self, start: float, end: float, soft: float = 1.0, *, melody: bool = True) -> None:
        """The bed under a scene: a tiptoeing bass and short plucks, two steps a second."""
        tune = (0, 76, 75, 76, 0, 72, 0, 69, 0, 74, 73, 74, 0, 71, 68, 0)
        for step in range(int((end - start - 0.3) * 2) + 1):
            at, root = start + step / 2, (45, 41, 38, 40)[step // 8 % 4]
            self.note("bass", at, root + 7 * (step % 2), 0.2, int(80 * soft))
            if step % 2:
                for third in (12, 16 if root == 41 else 15):
                    self.note("pluck", at + 0.25, root + third + 7, 0.1, int(58 * soft))
            if melody and step // 16 % 2 and tune[step % 16]:
                self.note("pluck", at, tune[step % 16], 0.14, int(88 * soft))

    def finish(self, at: float) -> None:
        """The last picture stands: a chord upwards and a bell; it takes 1.2 s."""
        for number, pitch in enumerate((57, 64, 69, 72)):
            self.note("pluck", at + number * 0.12, pitch, 0.2, 90)
        self.note("bass", at + 0.5, 33, 0.5, 105)
        self.ding(at + 0.62, 81)

    def commands(self, name: str) -> list[Command]:
        """What makes SoundCraft play this score in a session called *name*."""
        out = [Command("session.new", {"name": name})]
        for number, voice in enumerate(filter(self.notes.get, VOICES)):
            # The engine numbers tracks and clips in one row, and each voice has one of both.
            track, clip = 2 * number + 1, 2 * number + 2
            params, db, reverb, instrument = VOICES[voice]
            room = {"mix": reverb, "decay": 0.9, "low_cut": 180}
            new = {"kind": "instrument", "name": voice, "instrument": instrument}
            # A clip's length is in samples; one in seconds ends the sound after the first moment.
            length = round(self.seconds * SAMPLE_RATE)
            insert = {"track": track, "slot": 0, "plugin": "room_reverb", "params": room}
            out += [
                Command("track.new", new),
                Command(
                    "mix.instrument", {"track": track, "plugin": instrument, "params": dict(params)}
                ),
                Command("mix.volume", {"tracks": [track], "db": db}),
                Command("mix.insert", insert),
                Command("midi.new_clip", {"track": track, "start": 0, "length": length}),
            ]
            out += [
                Command(
                    "midi.note_add",
                    {
                        "clip": clip,
                        "pitch": note.pitch,
                        "start_ticks": round(note.at * TICKS),
                        "length_ticks": max(SHORTEST_TICKS, round(note.length * TICKS)),
                        "velocity": note.velocity,
                    },
                )
                for note in sorted(self.notes[voice])
            ]
        return out

    def save(self, folder: Path, name: str) -> Path:
        """Write the editable ``<name>.scraft`` and return the ``<name>.wav`` beside it."""
        moments = [note.at for notes in self.notes.values() for note in notes]
        if not moments:
            raise ArtCraftError(f"the score {name} has no notes")
        folder.mkdir(parents=True, exist_ok=True)
        bounce, commands = folder / f"{name}.wav", self.commands(name)
        answers = artcraft.sound(commands, folder / f"{name}.scraft", bounce, self.seconds)
        _check_numbers(commands, answers)
        check_audible(bounce, moments)
        return bounce


def _check_numbers(commands: Iterable[Command], answers: Iterable[artcraft.Result]) -> None:
    """Refuse a session whose tracks and clips have other numbers than the notes were sent to."""
    made = []
    for command, answer in zip(commands, answers, strict=True):
        if command.id == "track.new":
            made.append(answer["tracks"][0])
        elif command.id == "midi.new_clip":
            made.append(answer["clip"])
    if made != list(range(1, len(made) + 1)):
        raise ArtCraftError(f"SoundCraft numbered its tracks and clips {made}, not in one row")


def check_audible(path: Path, moments: Iterable[float]) -> None:
    """Refuse a wav that is too quiet as a whole, or silent at one of *moments*."""
    with wave.open(str(path), "rb") as sound:
        width, frame = sound.getsampwidth(), sound.getsampwidth() * sound.getnchannels()
        rate, data = sound.getframerate(), sound.readframes(sound.getnframes())
    if width not in (2, 3, 4):
        raise ArtCraftError(f"{path.name} has {width * 8} bits a sample; use 16, 24 or 32")
    # The top byte of a little-endian sample tells its loudness well enough, and quickly.
    high = memoryview(data[width - 1 :: width]).cast("b")

    def peak(start: int = 0, end: int = len(high)) -> float:
        part = high[start:end]
        return max(max(part), -min(part) - 1) / 128 if len(part) else 0.0

    if peak() < LOUD:
        raise ArtCraftError(f"{path.name} is too quiet: its loudest moment is {peak():.3f}")
    channels = frame // width
    for moment in sorted(set(moments)):
        start = round(moment * rate) * channels
        if peak(start, start + round(0.4 * rate) * channels) < AUDIBLE:
            raise ArtCraftError(f"{path.name} is silent at {moment:.2f} s, where a note plays")
