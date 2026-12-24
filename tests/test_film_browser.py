"""The hidden Chrome that renders the city, played by a script, as CI has no graphics card."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from md2pdfLib.film import browser, city
from md2pdfLib.film.artcraft import FONTS_VARIABLE, ArtCraftError
from md2pdfLib.film.city import City, District, Flight, Speaker
from md2pdfLib.film.talk import Talk

# Loads what the page loads and sends one picture for each of its frames.
PAGE = """
import json, sys, time
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit
from urllib.request import urlopen
mode, url = sys.argv[1], sys.argv[-1]
if mode == "closes": sys.exit()
if mode == "hangs": time.sleep(60)
base, asked = url.rsplit("/", 1)[0], parse_qs(urlsplit(url).query)
def get(name): return urlopen(f"{base}/{name}")
def post(name, data): return urlopen(f"{base}/{name}", data)
assert "city" in get("city.html").read().decode()
for name in ("film.js", "flight.js", "world.js", "shaders.js"):
    assert "javascript" in get(name).headers["Content-Type"]
for name in ("height", "colour", "light"):
    assert get(name + ".svg").headers["Content-Type"] == "image/svg+xml"
for name in ("person/../scene.json", "person/9999", "secret.txt"):
    try: get(name)
    except HTTPError as error: assert error.code == 404
    else: raise AssertionError(name)
scene = json.load(get("scene.json"))
if mode == "fails": post("over", b"Error: no WebGL 2"); time.sleep(60)
page, pages = int(asked["page"][0]), int(asked["pages"][0])
for frame in scene["frames"][page::pages]:
    if mode == "loses" and frame == 1: continue
    shown = get(f"person/{scene['speaker']['frames'][frame]:04d}").read()
    post(f"frame/{frame:04d}", shown + b"%d" % scene["quality"])
post("over", b"")
time.sleep(60)
"""


@pytest.fixture
def flight(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Flight:
    """A flight of five frames with a speaker of five pictures."""
    fonts, person = tmp_path / "fonts", tmp_path / "person"
    fonts.mkdir()
    (fonts / "Roboto-Bold.ttf").write_bytes(b"font")
    monkeypatch.setenv(FONTS_VARIABLE, str(fonts))
    person.mkdir()
    for frame in range(6):
        (person / f"{frame:04d}.webp").write_bytes(b"person %d " % frame)
    made = Flight(City([District("a", "A", "bars")]), 5 / 30, Speaker(person, Talk([(0, 5 / 30)])))
    made.visit("a", 0.1)
    return made


@pytest.fixture
def chrome(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, str]:
    """Runs the script in place of Chrome, in the way that ``mode`` says."""
    script, how = tmp_path / "page.py", {"mode": "works"}
    script.write_text(PAGE, "utf-8")
    start = subprocess.Popen

    def fake(command: list[str], **options: object) -> subprocess.Popen:
        assert "--headless=new" in command
        assert any(part.startswith("--user-data-dir=") for part in command)
        return start([sys.executable, str(script), how["mode"], *command[1:]])

    monkeypatch.setattr(browser.subprocess, "Popen", fake)
    monkeypatch.setenv(browser.BROWSER_VARIABLE, sys.executable)
    return how


def test_every_frame_arrives(flight: Flight, chrome: dict[str, str], tmp_path: Path) -> None:
    out = browser.render(flight, tmp_path / "out", range(5), quality=3)
    pictures = {path.name: path.read_bytes() for path in out.iterdir()}
    assert pictures == {f"{at:04d}.jpg": b"person %d 3" % at for at in range(5)}


def test_a_still_leaves_one_file(flight: Flight, chrome: dict[str, str], tmp_path: Path) -> None:
    out = flight.still(0.1, tmp_path / "still.jpg")
    assert out.read_bytes() == b"person 3 24"
    assert not (tmp_path / "still").exists()


@pytest.mark.parametrize(
    ("mode", "message"),
    [
        ("fails", "the page failed: Error: no WebGL 2"),
        ("closes", "closed before"),
        ("loses", "1 pictures are missing, the first is 1"),
        ("hangs", "did not finish within 1 s"),
    ],
)
def test_a_broken_page_is_no_film(
    flight: Flight,
    chrome: dict[str, str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    mode: str,
    message: str,
) -> None:
    chrome["mode"] = mode
    if mode == "hangs":
        monkeypatch.setattr(browser, "FIRST_SECONDS", 1)
        monkeypatch.setattr(browser, "FRAME_SECONDS", 0)
    with pytest.raises(ArtCraftError, match=message):
        browser.render(flight, tmp_path / "out", range(5))


def test_old_pictures_do_not_hide_a_lost_one(
    flight: Flight, chrome: dict[str, str], tmp_path: Path
) -> None:
    browser.render(flight, tmp_path / "out", range(5))
    chrome["mode"] = "loses"
    with pytest.raises(ArtCraftError, match="1 pictures are missing"):
        browser.render(flight, tmp_path / "out", range(5))


def test_a_film_is_made_of_its_pictures(
    flight: Flight, chrome: dict[str, str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = []
    monkeypatch.setattr(city, "film_of", lambda *given: calls.append(given) or given[-1])
    out = tmp_path / "city.mp4"
    assert flight.film(out, quality=4) == out
    assert calls == [(tmp_path / "city", 5, out)]
    assert len(list((tmp_path / "city").iterdir())) == 5


def test_missing_things_are_named(
    flight: Flight, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(browser.BROWSER_VARIABLE, "no-such-chrome")
    with pytest.raises(ArtCraftError, match="names no program: no-such-chrome"):
        browser.render(flight, tmp_path / "out", range(1))
    monkeypatch.delenv(browser.BROWSER_VARIABLE)
    monkeypatch.setattr(browser.shutil, "which", lambda name: None)
    for variable in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
        monkeypatch.setenv(variable, str(tmp_path))
    with pytest.raises(ArtCraftError, match="no Chrome: install it"):
        browser.chrome()
    installed = tmp_path / "Google/Chrome/Application/chrome.exe"
    installed.parent.mkdir(parents=True)
    installed.touch()
    assert Path(browser.chrome()) == installed
    monkeypatch.setattr(browser, "chrome", lambda: "chrome")
    assert flight.speaker is not None
    for picture in flight.speaker.frames.iterdir():
        picture.unlink()
    flight.speaker.frames.rmdir()
    with pytest.raises(ArtCraftError, match="no frames of the speaker"):
        browser.render(flight, tmp_path / "out", range(1))


def test_the_font_is_looked_for(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(FONTS_VARIABLE, str(tmp_path))
    monkeypatch.setattr(browser, "brand_tokens", lambda: {"fonts": {"main": "No Such Font"}})
    with pytest.raises(ArtCraftError, match="no No Such Font-Bold.ttf"):
        browser.brand_font()
    (tmp_path / "deep").mkdir()
    (tmp_path / "deep/No Such Font-Bold.ttf").touch()
    assert browser.brand_font().parent.name == "deep"
