"""The driver of the ArtCraft programs, and the score that SoundCraft plays."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest
from film_fakes import FakeArtCraft, write_wav

from md2pdfLib.film import artcraft
from md2pdfLib.film.artcraft import ArtCraftError, Command, program
from md2pdfLib.film.score import SAMPLE_RATE, TICKS, Score, check_audible


@pytest.fixture
def installed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A folder with all three programs, whose files are empty."""
    for name in ("FilmCraft", "PhotoCraft", "SoundCraft"):
        (tmp_path / name).mkdir()
        (tmp_path / name / f"{name.lower()}-cli.exe").touch()
    monkeypatch.setenv(artcraft.PROGRAMS_VARIABLE, str(tmp_path))
    monkeypatch.delenv(artcraft.FONTS_VARIABLE, raising=False)
    return tmp_path


def _answers(monkeypatch: pytest.MonkeyPatch, code: int = 0, out: str = "") -> list[dict]:
    calls: list[dict] = []

    def run(command: list, **options: object) -> subprocess.CompletedProcess[str]:
        calls.append({"command": command, **options})
        return subprocess.CompletedProcess(command, code, out, "it went wrong" if code else "")

    monkeypatch.setattr(subprocess, "run", run)
    return calls


def test_a_missing_program_says_what_to_do(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv(artcraft.PROGRAMS_VARIABLE, str(tmp_path))
    with pytest.raises(ArtCraftError, match=r"FilmCraft is not in .* ARTCRAFT_DIR"):
        program("FilmCraft")


def test_a_program_without_a_suffix_is_found_too(installed: Path):
    (installed / "FilmCraft/filmcraft-cli.exe").rename(installed / "FilmCraft/filmcraft-cli")
    assert program("FilmCraft").name == "filmcraft-cli"


def test_a_failed_program_raises_with_its_words(installed: Path, monkeypatch: pytest.MonkeyPatch):
    _answers(monkeypatch, code=1)
    with pytest.raises(ArtCraftError, match="FilmCraft failed with exit code 1: it went wrong"):
        artcraft.film([Command("project.inspect")], installed / "a.fcproj")


def test_an_answer_that_is_missing_raises(installed: Path, monkeypatch: pytest.MonkeyPatch):
    _answers(monkeypatch, out='{"id":"a","ok":true}\n')
    with pytest.raises(ArtCraftError, match="answered 1 of 2 commands"):
        artcraft.film([Command("a"), Command("b")])


def test_no_command_starts_no_program(installed: Path, monkeypatch: pytest.MonkeyPatch):
    calls = _answers(monkeypatch)
    assert artcraft.film([]) == [] and not calls


def test_the_font_folder_reaches_the_programs(installed: Path, monkeypatch: pytest.MonkeyPatch):
    calls = _answers(monkeypatch)
    monkeypatch.setenv(artcraft.FONTS_VARIABLE, str(installed))
    out = installed / "out.png"
    out.write_bytes(b"x")
    artcraft.photo_convert(installed / "in.pcraft", out)
    assert calls[0]["env"]["CRAFT_FONT_STORE"] == str(installed)
    monkeypatch.setenv(artcraft.FONTS_VARIABLE, str(installed / "none"))
    with pytest.raises(ArtCraftError, match="BRAND_FONT_DIR names no folder"):
        artcraft.photo_convert(installed / "in.pcraft", out)


def test_a_program_that_writes_nothing_raises(installed: Path, monkeypatch: pytest.MonkeyPatch):
    _answers(monkeypatch)
    with pytest.raises(ArtCraftError, match="nothing was written"):
        artcraft.film_export(installed / "a.fcproj", installed / "a.mp4", sound=False)


def test_the_environment_of_the_caller_stays_as_it_is(
    installed: Path, monkeypatch: pytest.MonkeyPatch
):
    _answers(monkeypatch)
    monkeypatch.setenv(artcraft.FONTS_VARIABLE, str(installed))
    artcraft._run("FilmCraft", ["help"])
    assert "CRAFT_FONT_STORE" not in os.environ


def test_a_refused_command_raises(tmp_path: Path, fake: FakeArtCraft):
    fake.refused = "timeline.place"
    with pytest.raises(ArtCraftError, match=r"refused .*timeline\.place"):
        artcraft.film([Command("timeline.place", {"item": 1})], tmp_path / "a.fcproj")


def test_a_picture_starts_from_one_thing(tmp_path: Path):
    with pytest.raises(ArtCraftError, match="a source or as a new one"):
        artcraft.photo([], tmp_path / "a.png")


# The score


def test_a_score_writes_a_session_that_stays_editable(tmp_path: Path, fake: FakeArtCraft):
    score = Score(10)
    score.sneak(0, 9)
    score.typing(1, 2)
    score.pop(3)
    score.ding(4)
    score.huh(5)
    score.turn(6)
    score.finish(8)
    wav = score.save(tmp_path / "sound", "film")
    assert wav == tmp_path / "sound/film.wav" and wav.with_suffix(".scraft").is_file()
    assert len(fake.named("track.new")) == len([notes for notes in score.notes.values() if notes])


def test_a_clip_is_as_long_as_the_film_in_samples(fake: FakeArtCraft, tmp_path: Path):
    score = Score(10)
    score.pop(1)
    score.save(tmp_path, "film")
    assert fake.named("midi.new_clip")[0]["length"] == 10 * SAMPLE_RATE
    assert fake.named("midi.note_add")[0]["start_ticks"] == TICKS


def test_the_notes_of_a_voice_go_into_its_own_clip(fake: FakeArtCraft, tmp_path: Path):
    score = Score(10)
    score.note("tick", 1, 42)
    score.note("bass", 2, 33)
    score.save(tmp_path, "film")
    assert [params["name"] for params in fake.named("track.new")] == ["bass", "tick"]
    assert [params["track"] for params in fake.named("midi.new_clip")] == [1, 3]
    notes = {params["pitch"]: params["clip"] for params in fake.named("midi.note_add")}
    assert notes == {33: 2, 42: 4}


def test_other_track_numbers_stop_the_score(fake: FakeArtCraft, tmp_path: Path):
    fake.first_track = 2
    score = Score(3)
    score.pop(1)
    with pytest.raises(ArtCraftError, match="not in one row"):
        score.save(tmp_path, "film")


def test_the_notes_of_a_glide_overlap():
    score = Score(3)
    score.huh(1)
    notes = score.notes["meow"]
    assert len(notes) == 4
    for one, other in zip(notes, notes[1:], strict=False):
        assert one.at + one.length > other.at


@pytest.mark.parametrize("at", [-0.1, 2.95])
def test_a_note_outside_the_film_is_refused(at: float):
    with pytest.raises(ArtCraftError, match="leaves the 3 s film"):
        Score(3).note("bass", at, 33)


def test_an_unknown_voice_and_an_empty_score_are_refused(tmp_path: Path):
    with pytest.raises(ArtCraftError, match="no voice flute"):
        Score(3).note("flute", 1, 60)
    with pytest.raises(ArtCraftError, match="has no notes"):
        Score(3).save(tmp_path, "film")


@pytest.mark.parametrize("end", [2.0, 5.3, 9.0])
def test_the_bed_ends_with_its_scene(end: float):
    score = Score(10)
    score.sneak(1, end)
    notes = [note for notes in score.notes.values() for note in notes]
    assert min(note.at for note in notes) == 1
    assert max(note.at + note.length for note in notes) <= end + 0.1


def test_a_silent_wav_is_refused(tmp_path: Path):
    write_wav(tmp_path / "a.wav", 2, loud=0.01)
    with pytest.raises(ArtCraftError, match="too quiet"):
        check_audible(tmp_path / "a.wav", [0])


def test_a_wav_that_goes_silent_is_refused(fake: FakeArtCraft, tmp_path: Path):
    fake.sound_until = 1.5
    score = Score(4)
    score.pop(1)
    score.save(tmp_path, "good")
    score.pop(3)
    with pytest.raises(ArtCraftError, match=r"silent at 3\.00 s"):
        score.save(tmp_path, "bad")
