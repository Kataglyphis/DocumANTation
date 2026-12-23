"""Stand-ins for ArtCraft and for a film, as CI has neither."""

from __future__ import annotations

import json
import struct
import wave
from collections.abc import Sequence
from pathlib import Path

from pptx_deck import jpeg, png


def mp4(cx: int = 1920, cy: int = 1080, seconds: float = 12.0, *, long: bool = False) -> bytes:
    """The header of a film with a sound track; *long* writes the 64-bit version of its boxes."""

    def box(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I4s", 8 + len(data), kind) + data

    def track(wide: int, high: int) -> bytes:
        times = bytes(32 if long else 20)
        head = bytes([long, 0, 0, 0]) + times + bytes(52)
        return box(b"trak", box(b"tkhd", head + struct.pack(">II", wide << 16, high << 16)))

    length = struct.pack(">IQ" if long else ">II", 1000, round(seconds * 1000))
    movie = box(b"mvhd", bytes([long, 0, 0, 0]) + bytes(16 if long else 8) + length)
    data = b"pictures"
    # A film may give the size of its data in 64 bits.
    large = struct.pack(">I4sQ", 1, b"mdat", 16 + len(data)) + data
    return box(b"ftyp", b"isom") + large + box(b"moov", movie + track(0, 0) + track(cx, cy))


def write_wav(path: Path, seconds: float, loud: float = 0.5, until: float | None = None) -> None:
    """A square wave in 24 bits, silent from second *until* on."""
    rate = 8000
    with wave.open(str(path), "wb") as sound:
        sound.setnchannels(1)
        sound.setsampwidth(3)
        sound.setframerate(rate)
        for frame in range(round(seconds * rate)):
            level = loud if until is None or frame < until * rate else 0
            value = round(level * 0x7FFFFF) * (1 if frame % 20 < 10 else -1)
            sound.writeframesraw(value.to_bytes(3, "little", signed=True))


class FakeArtCraft:
    """Answers like the three programs, writes what they would write, and keeps every command."""

    def __init__(self) -> None:
        self.commands: list[tuple[str, dict]] = []
        self.calls: list[tuple[str, list[str]]] = []
        self.first_track = 1
        self.warning = ""
        self.refused = ""
        self.sound_until: float | None = None
        self._next = 100

    def named(self, name: str) -> list[dict]:
        """The parameters of every command *name*, in order."""
        return [params for id_, params in self.commands if id_ == name]

    def __call__(self, name: str, arguments: Sequence[str | Path]) -> str:
        words = [str(argument) for argument in arguments]
        self.calls.append((name, words))
        return {"FilmCraft": self._film, "PhotoCraft": self._photo, "SoundCraft": self._sound}[
            name
        ](words)

    def _number(self) -> int:
        self._next += 1
        return self._next

    def _film(self, words: list[str]) -> str:
        if "export" in words:
            Path(words[words.index("export") + 1]).write_bytes(mp4())
            return ""
        if "render" in words:
            Path(words[-1]).write_bytes(png(1920, 1080))
            return ""
        if "--save-as" in words:
            Path(words[words.index("--save-as") + 1]).write_text("project", encoding="utf-8")
        out = []
        for line in Path(words[words.index("run") + 1]).read_text("utf-8").splitlines():
            command = json.loads(line)
            self.commands.append((command["id"], command["params"]))
            result = {
                "file.newColorMatte": lambda _: {"item": self._number()},
                "file.import": lambda p: {"items": [self._number() for _ in p["paths"]]},
                "timeline.place": lambda _: {"clips": [self._number()]},
            }.get(command["id"], lambda _: None)(command["params"])
            ok = command["id"] != self.refused
            out.append(json.dumps({"id": command["id"], "ok": ok, "result": result}))
        return "\n".join(out)

    def _photo(self, words: list[str]) -> str:
        out = Path(words[-1])
        out.write_bytes(jpeg(1920, 1080) if out.suffix == ".jpg" else png(1920, 1080))
        lines = []
        for at, word in enumerate(words):
            if word == "--cmd":
                self.commands.append((words[at + 1], json.loads(words[at + 3])))
                answer: dict = {"command": words[at + 1], "result": {}}
                if self.warning and words[at + 1] == "type.create":
                    answer["warnings"] = [self.warning]
                lines.append(json.dumps(answer))
        return "\n".join(lines)

    def _sound(self, words: list[str]) -> str:
        seconds = float(words[words.index("--end") + 1])
        write_wav(Path(words[words.index("--bounce") + 1]), seconds, until=self.sound_until)
        Path(words[words.index("--save") + 1]).write_text("session", encoding="utf-8")
        out, number = [], self.first_track - 1
        for line in Path(words[1]).read_text("utf-8").splitlines():
            name, params = line.split(" ", 1)
            self.commands.append((name, json.loads(params)))
            answer: dict = {}
            if name in ("track.new", "midi.new_clip"):
                number += 1
                answer = {"tracks": [number]} if name == "track.new" else {"clip": number}
            out.append(f"{name}: {json.dumps(answer)}")
        return "\n".join(out)
