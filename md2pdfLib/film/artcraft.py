"""Run lists of commands in ArtCraft's command-line programs, and fail on the first refused one."""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any, NamedTuple

from md2pdfLib.pandoc_builder import BuildError

# Where the programs are, and a folder with the brand font's TTF files when it is not installed.
PROGRAMS_VARIABLE, FONTS_VARIABLE = "ARTCRAFT_DIR", "BRAND_FONT_DIR"
DEFAULT_PROGRAMS = Path("C:/Program Files/ArtCraft")
# The folder ArtCraft reads its own downloaded fonts from; PhotoCraft honours it, FilmCraft not.
_FONT_STORE = "CRAFT_FONT_STORE"
# Each program runs on several cores by itself.
MAX_PROGRAMS = 3
Result = dict[str, Any]


class ArtCraftError(BuildError):
    """Raised when a program is missing or refuses a command."""


class Command(NamedTuple):
    """One engine command, such as ``timeline.place``, with its parameters."""

    id: str
    params: Mapping[str, object] = {}


def program(name: str) -> Path:
    """The command-line program of the ArtCraft app *name*, such as ``FilmCraft``."""
    folder = Path(os.environ.get(PROGRAMS_VARIABLE) or DEFAULT_PROGRAMS)
    for suffix in (".exe", ""):
        path = folder / name / f"{name.lower()}-cli{suffix}"
        if path.is_file():
            return path
    raise ArtCraftError(
        f"{name} is not in {folder}: install ArtCraft, or name its folder in {PROGRAMS_VARIABLE}"
    )


def _run(name: str, arguments: Sequence[str | Path]) -> str:
    """What the app *name* prints for *arguments*."""
    environment = dict(os.environ)
    if fonts := environment.get(FONTS_VARIABLE):
        if not Path(fonts).is_dir():
            raise ArtCraftError(f"{FONTS_VARIABLE} names no folder: {fonts}")
        environment[_FONT_STORE] = fonts
    done = subprocess.run(
        [program(name), *arguments],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=environment,
        check=False,
    )
    if done.returncode:
        said = f"{done.stdout[-600:]}\n{done.stderr[-600:]}".strip()
        raise ArtCraftError(f"{name} failed with exit code {done.returncode}: {said}")
    return done.stdout


def _counted(name: str, results: list[Any], commands: Sequence[Command]) -> list[Any]:
    """*results*, refused unless every command has one."""
    if len(results) != len(commands):
        raise ArtCraftError(f"{name} answered {len(results)} of {len(commands)} commands")
    return results


def film(
    commands: Iterable[Command], project: Path | None = None, *, save_as: Path | None = None
) -> list[Any]:
    """Run *commands* in FilmCraft on *project* and save it, or make a new project *save_as*."""
    commands = list(commands)
    if not commands:
        return []
    options: list[str | Path] = ["--project", project, "--save"] if project else []
    if save_as:
        options += ["--save-as", save_as]
    lines = [json.dumps({"id": id_, "params": params}) for id_, params in commands]
    with tempfile.TemporaryDirectory() as folder:
        script = Path(folder) / "commands.jsonl"
        script.write_text("\n".join(lines), encoding="utf-8")
        out = _run("FilmCraft", [*options, "run", script, "--compact"])
    answers = [json.loads(line) for line in out.splitlines() if line.startswith("{")]
    if refused := next((answer for answer in answers if not answer.get("ok")), None):
        raise ArtCraftError(f"FilmCraft refused {json.dumps(refused)[:600]}")
    return _counted("FilmCraft", [answer.get("result") for answer in answers], commands)


def film_export(project: Path, out: Path, *, sound: bool) -> Path:
    """Export the active sequence of *project* as an H.264 film."""
    settings = {"bitrateMode": "crf", "crf": 16, "h264Profile": "high"}
    options = ["--format", "h264", "--settings", json.dumps(settings), "--compact"]
    if not sound:
        options.append("--no-audio")
    _run("FilmCraft", ["--project", project, "export", out, *options])
    return _written(out)


def film_still(project: Path, seconds: float, out: Path) -> Path:
    """Write the frame at *seconds* of *project* to the PNG *out*."""
    _run("FilmCraft", ["--project", project, "render", "--seconds", f"{seconds:.4f}", "--out", out])
    return _written(out)


def photo(
    commands: Iterable[Command], out: Path, *, source: Path | None = None, new: Result | None = None
) -> list[Any]:
    """Run *commands* in PhotoCraft on the picture *source* or a *new* one, and save it to *out*."""
    commands = list(commands)
    if (source is None) == (new is None):
        raise ArtCraftError("a picture starts from a source or as a new one")
    start: list[str | Path] = [source] if source else ["--new", json.dumps(new)]
    steps = [part for id_, params in commands for part in ("--cmd", id_, "--params", _json(params))]
    answers = []
    for line in _run("PhotoCraft", ["run", *start, *steps, "--out", out]).splitlines():
        if line.startswith("{"):
            answers.append(json.loads(line))
    for answer in answers:
        # Another font changes every line's width, and PhotoCraft only warns.
        if warnings := answer.get("warnings"):
            raise ArtCraftError(
                f"PhotoCraft warns at {answer.get('command')}: {'; '.join(warnings)}. "
                f"For a missing font, name a folder with its TTF files in {FONTS_VARIABLE}"
            )
    _written(out)
    return _counted("PhotoCraft", [answer.get("result") for answer in answers], commands)


def photo_convert(source: Path, out: Path) -> Path:
    """Write the picture *source*, such as a ``.pcraft``, in the format that *out* names."""
    _run("PhotoCraft", ["convert", source, out])
    return _written(out)


def sound(commands: Iterable[Command], session: Path, bounce: Path, seconds: float) -> list[Any]:
    """Run *commands* in SoundCraft, save the *session* and write its sound to *bounce*."""
    commands = list(commands)
    with tempfile.TemporaryDirectory() as folder:
        script = Path(folder) / "commands.txt"
        script.write_text(
            "\n".join(f"{id_} {_json(params)}" for id_, params in commands), encoding="utf-8"
        )
        span = ["--start", "0", "--end", str(seconds)]
        out = _run("SoundCraft", ["script", script, "--bounce", bounce, *span, "--save", session])
    _written(session)
    _written(bounce)
    known = {command.id for command in commands}
    pairs = (line.split(": ", 1) for line in out.splitlines() if ": " in line)
    answers = [json.loads(answer) for id_, answer in pairs if id_ in known]
    return _counted("SoundCraft", answers, commands)


def _json(params: Mapping[str, object]) -> str:
    return json.dumps(params)


def _written(path: Path) -> Path:
    """*path*, refused when the program left nothing there."""
    if not path.is_file() or not path.stat().st_size:
        raise ArtCraftError(f"nothing was written to {path}")
    return path
