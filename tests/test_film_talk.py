"""The clock of a talk without its pauses, and the voice that is cut to it."""

from __future__ import annotations

import wave
from pathlib import Path

import pytest
from film_fakes import write_wav

from md2pdfLib.film.artcraft import ArtCraftError
from md2pdfLib.film.motion import FPS
from md2pdfLib.film.talk import CLICK, Cut, Talk

# Two seconds of silence between 3 and 5 are gone.
TALK = Talk([(1.0, 3.0), (5.0, 6.5)], at=2.0)


def test_the_pieces_follow_each_other() -> None:
    assert TALK.cuts == [Cut(2.0, 1.0, 3.0), Cut(4.0, 5.0, 6.5)]
    assert TALK.end == 5.5


@pytest.mark.parametrize(
    ("recorded", "film"),
    [(0, 2), (1, 2), (2.5, 3.5), (3, 4), (4, 4), (5.5, 4.5), (6.5, 5.5), (9, 5.5)],
)
def test_a_word_keeps_its_place(recorded: float, film: float) -> None:
    assert TALK.film(recorded) == film
    assert TALK.words({"word": recorded}) == {"word": film}


@pytest.mark.parametrize(
    ("at", "recorded"), [(0, 1), (2, 1), (3.5, 2.5), (4, 5), (4.5, 5.5), (5.5, 6.5), (9, 6.5)]
)
def test_a_frame_shows_what_is_heard(at: float, recorded: float) -> None:
    assert TALK.frame(at) == recorded * FPS


@pytest.mark.parametrize(
    ("kept", "message"),
    [
        ([], "at least one"),
        ([(2, 1)], "backwards"),
        ([(-1, 1)], "backwards"),
        ([(0, 2), (1, 3)], "before the last one ends"),
    ],
)
def test_wrong_pieces_are_refused(kept: list[tuple[float, float]], message: str) -> None:
    with pytest.raises(ArtCraftError, match=message):
        Talk(kept)


def _samples(path: Path) -> tuple[int, list[int]]:
    with wave.open(str(path), "rb") as sound:
        width, data = sound.getsampwidth(), sound.readframes(sound.getnframes())
        rate = sound.getframerate()
    return rate, [
        int.from_bytes(data[at : at + width], "little", signed=True)
        for at in range(0, len(data), width)
    ]


def test_the_voice_is_cut_without_a_click(tmp_path: Path) -> None:
    write_wav(tmp_path / "all.wav", 7)
    rate, sound = _samples(TALK.cut_voice(tmp_path / "all.wav", tmp_path / "cut.wav"))
    assert len(sound) == TALK.end * rate
    assert not any(sound[: 2 * rate])
    loud, seam, short = max(sound), 4 * rate, round(CLICK * rate)
    for quiet in (2 * rate, seam - 1, seam, len(sound) - 1):
        assert abs(sound[quiet]) < loud / 50
    assert abs(sound[seam + short]) == abs(sound[seam - 1 - short]) == loud


def test_the_voice_is_as_long_as_the_film(tmp_path: Path) -> None:
    write_wav(tmp_path / "all.wav", 7)
    rate, sound = _samples(TALK.cut_voice(tmp_path / "all.wav", tmp_path / "cut.wav", 8))
    assert len(sound) == 8 * rate
    assert not any(sound[round(TALK.end * rate) :])
    with pytest.raises(ArtCraftError, match="the talk ends at 5.5 s, the film at 5 s"):
        TALK.cut_voice(tmp_path / "all.wav", tmp_path / "cut.wav", 5)


def test_many_cuts_add_no_error(tmp_path: Path) -> None:
    write_wav(tmp_path / "all.wav", 7)
    talk = Talk([(at / 10, at / 10 + 0.03333) for at in range(60)])
    rate, sound = _samples(talk.cut_voice(tmp_path / "all.wav", tmp_path / "cut.wav"))
    assert abs(len(sound) / rate - talk.end) <= 1 / rate


def test_a_recording_that_is_too_short_is_refused(tmp_path: Path) -> None:
    write_wav(tmp_path / "all.wav", 6)
    with pytest.raises(ArtCraftError, match="over at 6"):
        TALK.cut_voice(tmp_path / "all.wav", tmp_path / "cut.wav")


def test_eight_bits_are_refused(tmp_path: Path) -> None:
    with wave.open(str(tmp_path / "old.wav"), "wb") as sound:
        sound.setparams((1, 1, 8000, 0, "NONE", ""))
        sound.writeframes(bytes(8000 * 7))
    with pytest.raises(ArtCraftError, match="8 bits"):
        TALK.cut_voice(tmp_path / "old.wav", tmp_path / "cut.wav")
