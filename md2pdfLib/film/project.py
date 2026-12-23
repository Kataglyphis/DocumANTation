"""Build a FilmCraft project from a plan, put sound under a film, and export it."""

from __future__ import annotations

import os
import shlex
import shutil
import subprocess
from collections.abc import Iterable, Sequence
from pathlib import Path

from md2pdfLib.film import artcraft
from md2pdfLib.film.artcraft import ArtCraftError, Command
from md2pdfLib.film.motion import FPS, MIDDLE, SIZE, Key, fade, on_frame, wobble
from md2pdfLib.film.mp4 import read_film
from md2pdfLib.film.plan import Clip, Plan, plates
from md2pdfLib.film.plates import css, draw_plates
from md2pdfLib.presentation.pptx.tones import NIGHT

# FilmCraft's own unit of time.
TICKS = 254016000000
FFMPEG_VARIABLE = "FFMPEG"
# A mark on a finished film: its picture, and from when to when it shows.
Mark = tuple[Path, float, float]


def _ticks(seconds: float) -> int:
    return round(seconds * FPS) * TICKS // FPS


def _key(clip: int, key: Key, *, moves: bool) -> Command:
    value = list(key.value) if isinstance(key.value, tuple) else key.value
    params = {"clip": clip, "effect": key.effect, "param": key.param, "value": value}
    return Command(
        "effects.setParam", params | ({"time": _ticks(key.at), "keyframe": True} if moves else {})
    )


def _keys(clip: int, keys: Sequence[Key]) -> list[Command]:
    """What sets *keys* on *clip*; a parameter with one key does not move and gets no key frame."""
    names = [(key.effect, key.param) for key in keys]
    return [_key(clip, key, moves=names.count((key.effect, key.param)) > 1) for key in keys]


def _place(item: int, track: str, start: float, end: float, **more: object) -> Command:
    start, end = on_frame(start), on_frame(end)
    params = {"item": item, "track": track, "seconds": start, "audio": False}
    return Command("timeline.place", params | {"duration": {"seconds": end - start}} | more)


def build(plan: Plan, project: Path) -> Path:
    """Draw the plates of *plan* and write its FilmCraft *project*, one clip for every text."""
    if plan.sound and not plan.sound.is_file():
        raise ArtCraftError(f"no sound {plan.sound}")
    tracks = plan.tracks()
    if not tracks:
        raise ArtCraftError(f"the film {plan.name} shows nothing")
    plan.folder.mkdir(parents=True, exist_ok=True)
    draw_plates(plates(plan.clips))
    files = list(dict.fromkeys(clip.file for _, clip in tracks))
    if plan.sound:
        files.append(plan.sound)
    sequence = {"name": plan.name, "width": SIZE[0], "height": SIZE[1], "fps": FPS}
    sequence |= {"video": max(track for track, _ in tracks), "audio": 1}
    project.unlink(missing_ok=True)
    *_, matte, imported = artcraft.film(
        [
            Command("file.newProject", {"name": plan.name}),
            Command("file.newSequence", sequence),
            Command("file.newColorMatte", {"color": css(NIGHT), "seconds": plan.seconds}),
            _import(files),
        ],
        save_as=project,
    )
    items = _items(files, imported)
    placing = [_place(_item(matte), "V1", 0, plan.seconds)]
    placing += [_placed(items[clip.file], track, clip) for track, clip in tracks]
    if plan.sound:
        placing.append(_sounding(items[plan.sound]))
    placed = artcraft.film(placing, project)
    commands: list[Command] = []
    for (_, clip), answer in zip(tracks, placed[1:], strict=False):
        number = answer["clips"][0]
        commands.append(Command("clip.rename", {"clip": number, "name": clip.name}))
        commands += _keys(number, clip.keys)
    artcraft.film(commands, project)
    return project


def _placed(item: int, track: int, clip: Clip) -> Command:
    more = {"sourceIn": {"seconds": clip.source_start}} if clip.source_start else {}
    return _place(item, f"V{track}", clip.start, clip.end, **more)


def _sounding(item: int) -> Command:
    return Command("timeline.place", {"item": item, "track": "A1", "seconds": 0, "video": False})


def _import(files: Iterable[Path]) -> Command:
    return Command("file.import", {"paths": [str(file.resolve()) for file in files]})


def _items(files: Sequence[Path], answer: artcraft.Result) -> dict[Path, int]:
    """The number that FilmCraft gave each of *files*."""
    if len(answer["items"]) != len(files):
        raise ArtCraftError(f"FilmCraft took {len(answer['items'])} of {len(files)} files")
    return dict(zip(files, answer["items"], strict=True))


def _item(answer: artcraft.Result | int) -> int:
    """The number of a new matte."""
    return answer if isinstance(answer, int) else answer.get("item") or answer["items"][0]


def export(project: Path, out: Path, *, sound: bool = True) -> Path:
    """Export *project* to the MP4 film *out*."""
    return artcraft.film_export(project, out, sound=sound)


def still(project: Path, seconds: float, out: Path) -> Path:
    """Write the frame at *seconds* to the PNG *out*, which stands on the slide before the click."""
    return artcraft.film_still(project, seconds, out)


def dress(
    source: Path, project: Path, sound: Path | None = None, marks: Iterable[Mark] = ()
) -> Path:
    """Copy the finished project *source* to *project*, with *sound* and *marks* put on the copy."""
    marks = list(marks)
    files = [*([sound] if sound else []), *dict.fromkeys(file for file, _, _ in marks)]
    for file in (source, *files):
        if not file.is_file():
            raise ArtCraftError(f"no file {file}")
    if source.resolve() == project.resolve():
        raise ArtCraftError("the dressed project needs a name of its own")
    if not files:
        raise ArtCraftError("there is nothing to put on the film")
    shutil.copy(source, project)
    items = _items(files, artcraft.film([_import(files)], project)[0])
    placing = [_place(items[file], "new", start, end) for file, start, end in marks]
    if sound:
        placing.append(_sounding(items[sound]))
    placed = artcraft.film(placing, project)
    commands: list[Command] = []
    for (_, start, end), answer in zip(marks, placed, strict=False):
        keys = [*fade(start, end, up=0.1, down=0.2), *wobble(start, end, MIDDLE)]
        commands += _keys(answer["clips"][0], keys)
    artcraft.film(commands, project)
    return project


def put_sound_under(film: Path, sound: Path, out: Path) -> Path:
    """Write *film* with new *sound* to *out*; its pictures are copied, not encoded again.

    ffmpeg runs in the folder of the three files, so the program in ``FFMPEG`` may be a container.
    """
    folder = out.resolve().parent
    for file in (film, sound):
        if not file.is_file():
            raise ArtCraftError(f"no file {file}")
        if file.resolve().parent != folder:
            raise ArtCraftError(f"{file.name} must lie beside {out.name}")
    if out.resolve() in (film.resolve(), sound.resolve()):
        raise ArtCraftError(f"{out.name} would overwrite what it is made from")
    before = read_film(film)
    program = shlex.split(os.environ.get(FFMPEG_VARIABLE) or "ffmpeg")
    take = ["-i", film.name, "-i", sound.name, "-map", "0:v", "-map", "1:a", "-c:v", "copy"]
    options = ["-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", out.name]
    # Windows looks for a bare name in its own way, so give it the whole path.
    found = shutil.which(program[0])
    if found is None:
        raise ArtCraftError(f"no {program[0]}: name a command that runs it in {FFMPEG_VARIABLE}")
    done = subprocess.run(
        [found, *program[1:], "-nostdin", "-v", "error", "-y", *take, *options],
        cwd=folder,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if done.returncode or not out.is_file():
        raise ArtCraftError(f"ffmpeg failed: {done.stderr[-600:]}")
    if abs(read_film(out).seconds - before.seconds) > 0.1:
        raise ArtCraftError(f"{sound.name} is not as long as {film.name}")
    return out
