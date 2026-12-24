"""Run ffmpeg, from the machine or from a container, in the folder of its files."""

from __future__ import annotations

import os
import shlex
import shutil
import subprocess
from collections.abc import Sequence
from pathlib import Path

from md2pdfLib.film.artcraft import ArtCraftError
from md2pdfLib.film.motion import FPS

FFMPEG_VARIABLE = "FFMPEG"


def ffmpeg(arguments: Sequence[str], out: Path) -> Path:
    """Write *out* with the program in ``FFMPEG``, which may be a container and sees one folder."""
    program = shlex.split(os.environ.get(FFMPEG_VARIABLE) or "ffmpeg")
    # Windows looks for a bare name in its own way, so give it the whole path.
    found = shutil.which(program[0])
    if found is None:
        raise ArtCraftError(f"no {program[0]}: name a command that runs it in {FFMPEG_VARIABLE}")
    done = subprocess.run(
        [found, *program[1:], "-nostdin", "-v", "error", "-y", *arguments, out.name],
        cwd=out.resolve().parent,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if done.returncode or not out.is_file():
        raise ArtCraftError(f"ffmpeg failed: {done.stderr[-600:]}")
    return out


def film_of(frames: Path, count: int, out: Path) -> Path:
    """Make a film of the first *count* pictures in *frames*, ``0000.jpg`` and on, beside *out*.

    FilmCraft counts a row of pictures at 29.97 a second, so a film of its own keeps the time.
    """
    if frames.resolve().parent != out.resolve().parent:
        raise ArtCraftError(f"{frames.name} must lie beside {out.name}")
    color = "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p"
    marks = [
        part
        for name in ("colorspace", "color_primaries", "color_trc")
        for part in (f"-{name}", "bt709")
    ]
    take = ["-framerate", str(FPS), "-i", f"{frames.name}/%04d.jpg", "-frames:v", str(count)]
    return ffmpeg([*take, "-vf", color, "-c:v", "libx264", "-crf", "12", "-g", "15", *marks], out)
