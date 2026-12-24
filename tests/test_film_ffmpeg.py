"""The pictures of a film on their way through ffmpeg."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from md2pdfLib.film import ffmpeg
from md2pdfLib.film.artcraft import ArtCraftError


@pytest.fixture
def calls(monkeypatch: pytest.MonkeyPatch) -> list[list[str]]:
    """The commands of an ffmpeg that writes an empty film."""
    made: list[list[str]] = []

    def run(command: list[str], *, cwd: Path, **_: object) -> subprocess.CompletedProcess[str]:
        made.append(command)
        (cwd / command[-1]).touch()
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setenv(ffmpeg.FFMPEG_VARIABLE, "run 'my image'")
    monkeypatch.setattr(ffmpeg.shutil, "which", lambda name: f"/bin/{name}")
    monkeypatch.setattr(ffmpeg.subprocess, "run", run)
    return made


def test_only_the_films_own_pictures_go_in(calls: list[list[str]], tmp_path: Path) -> None:
    out = tmp_path / "city.mp4"
    assert ffmpeg.film_of(tmp_path / "city", 90, out) == out
    command = calls[0]
    assert command[:2] == ["/bin/run", "my image"]
    assert command[command.index("-i") + 1] == "city/%04d.jpg"
    assert command[command.index("-framerate") + 1] == "30"
    assert command[command.index("-frames:v") + 1] == "90"


def test_pictures_elsewhere_are_refused(calls: list[list[str]], tmp_path: Path) -> None:
    with pytest.raises(ArtCraftError, match="must lie beside city.mp4"):
        ffmpeg.film_of(tmp_path / "deep" / "city", 90, tmp_path / "city.mp4")
    assert not calls


def test_a_failure_says_why(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ffmpeg.shutil, "which", lambda name: None)
    with pytest.raises(ArtCraftError, match="no ffmpeg: name a command"):
        ffmpeg.ffmpeg([], tmp_path / "a.mp4")
    failed = subprocess.CompletedProcess([], 1, "", "no such codec")
    monkeypatch.setattr(ffmpeg.shutil, "which", lambda name: name)
    monkeypatch.setattr(ffmpeg.subprocess, "run", lambda *_, **__: failed)
    with pytest.raises(ArtCraftError, match="no such codec"):
        ffmpeg.ffmpeg([], tmp_path / "a.mp4")
