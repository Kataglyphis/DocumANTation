"""The chip city: its plan, its three drawings, and the way of the camera over it."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import wave
import xml.etree.ElementTree as ET
from itertools import combinations
from pathlib import Path
from types import SimpleNamespace

import pytest
from film_fakes import write_wav

from data.film import city as example
from md2pdfLib.film import city as city_module
from md2pdfLib.film import project
from md2pdfLib.film.artcraft import ArtCraftError
from md2pdfLib.film.board import HIGH, KINDS, TOP, UNIT, WIDE, Area, Pen
from md2pdfLib.film.browser import WEB
from md2pdfLib.film.city import MOST, Camera, City, District, Flight, Speaker
from md2pdfLib.film.motion import FPS, SIZE
from md2pdfLib.film.talk import Talk

NODE = shutil.which("node")
GUIDE = Path(__file__).resolve().parents[1] / "docs/film-city.md"


def _city(count: int) -> City:
    kinds = list(KINDS)
    return City([District(f"d{at}", f"D {at}", kinds[at % len(kinds)]) for at in range(count)])


@pytest.fixture
def font(tmp_path: Path) -> Path:
    """A file in place of the font, which only Chrome reads."""
    path = tmp_path / "Any-Bold.ttf"
    path.write_bytes(b"font")
    return path


@pytest.mark.parametrize("count", range(1, MOST + 1))
def test_districts_never_overlap(count: int) -> None:
    areas = _city(count).areas()
    assert len(areas) == count
    for area in areas.values():
        assert area.x >= 8 and area.x + area.wide <= WIDE - 8 + 1e-9
        assert area.y >= 8 and area.y + area.high <= HIGH - 8 + 1e-9
    for a, b in combinations(areas.values(), 2):
        beside = a.x + a.wide < b.x or b.x + b.wide < a.x
        assert beside or a.y + a.high < b.y or b.y + b.high < a.y


@pytest.mark.parametrize("count", [1, 2, 6, MOST])
def test_streets_lie_beside_the_districts(count: int) -> None:
    city = _city(count)
    across, down = city.streets()
    assert len(across) == len(city.rows) + 1
    assert len(down) == count - len(city.rows)
    for street, area in ((s, a) for s in across for a in city.areas().values()):
        assert not area.y < street.middle[1] < area.y + area.high


@pytest.mark.parametrize("kind", KINDS)
def test_a_kind_stays_on_its_plate(kind: str, font: Path) -> None:
    pen, area = Pen(city_module.Lights()), Area(20, 20, 30, 14)
    KINDS[kind](pen, area)
    drawn = {name: len(shapes) for name, shapes in pen.shapes.items()}
    assert min(drawn.values()) == max(drawn.values()) >= 4
    for shape in ET.fromstring(pen.sheets(font)["height"])[2:]:
        x, y = float(shape.get("x") or 0) / UNIT, float(shape.get("y") or 0) / UNIT
        if shape.tag.endswith("rect"):
            assert x > 19 and x + float(shape.get("width") or 0) / UNIT < 51
            assert y > 19 and y + float(shape.get("height") or 0) / UNIT < 35


def test_the_drawings_are_the_same_every_time(font: Path) -> None:
    sheets = _city(MOST).sheets(font)
    assert sheets == _city(MOST).sheets(font)
    assert list(sheets) == ["height", "colour", "light"]
    for sheet in sheets.values():
        root = ET.fromstring(sheet)
        assert (root.get("width"), root.get("height")) == ("7680", "4320")


def test_a_label_is_escaped_and_fits(font: Path) -> None:
    pen = Pen(city_module.Lights())
    pen.label("R&D <3", (1, 1), 4, 100)
    pen.label("A VERY LONG NAME FOR ONE DISTRICT", (1, 1), 4, 10)
    short, long = ET.fromstring(pen.sheets(font)["light"])[2:]
    assert short.text == "R&D <3"
    assert float(long.get("font-size") or 0) < float(short.get("font-size") or 0) / 2


def test_nothing_is_higher_than_the_drawing_can_say() -> None:
    with pytest.raises(ArtCraftError, match="ends at 6"):
        Pen(city_module.Lights()).box(Area(0, 0, 1, 1), TOP + 0.1)


@pytest.mark.parametrize(
    ("districts", "message"),
    [
        ([], "1 to 12"),
        ([District(str(at), "D", "bars") for at in range(MOST + 1)], "1 to 12"),
        ([District("a", "A", "bars"), District("a", "B", "bars")], "one name"),
        ([District("a", "A", "castle")], "no district looks like 'castle': blocks"),
    ],
)
def test_wrong_cities_are_refused(districts: list[District], message: str) -> None:
    with pytest.raises(ArtCraftError, match=message):
        City(districts)


def _flight(speaker: Speaker | None = None) -> Flight:
    flight = Flight(_city(5), 8, speaker=speaker)
    flight.street(0.5)
    flight.visit("d1", 2)
    flight.visit("d4", 4)
    return flight


def test_a_visit_lights_its_district(tmp_path: Path) -> None:
    flight = _flight()
    flight.visit("d1", 6)
    assert flight.lit == {"d1": 2, "d4": 4}
    middle = flight.city.areas()["d4"].middle
    assert flight.keys[2][2].x == middle[0]
    speaker = Speaker(tmp_path, Talk([(0, 5)]))
    assert _flight(speaker).keys[1][2].right < flight.keys[1][2].right == 0


@pytest.mark.parametrize(
    ("step", "message"),
    [
        (lambda flight: flight.visit("d9", 6), "no district 'd9': d0, d1"),
        (lambda flight: flight.visit("d0", 4), "further already"),
        (lambda flight: flight.visit("d0", 9), "of a 8 s film"),
        (lambda flight: flight.look(Camera(1, 1, 9), 6, 0), "of a 8 s film"),
        (lambda flight: flight.dim(3, 2), "cannot be dark"),
    ],
)
def test_wrong_steps_are_refused(step: object, message: str) -> None:
    assert callable(step)
    with pytest.raises(ArtCraftError, match=message):
        step(_flight())


def test_a_flight_without_a_way_is_refused() -> None:
    with pytest.raises(ArtCraftError, match="goes nowhere"):
        Flight(_city(1), 2).scene()


def test_the_scene_is_plain_and_complete(tmp_path: Path) -> None:
    flight = _flight(Speaker(tmp_path, Talk([(1, 3)], at=1)))
    flight.dim(1, 2)
    flight.turn(5)
    flight.ring(6, "d0")
    scene = json.loads(json.dumps(flight.scene()))
    assert scene["allLit"] is None and scene["turned"]["at"] == 5
    assert scene["rings"][0][1:] == list(flight.city.areas()["d0"].middle)
    frames = scene["speaker"]["frames"]
    assert len(frames) == 8 * FPS
    assert (frames[0], frames[2 * FPS], frames[-1]) == (FPS, 2 * FPS, 3 * FPS)


def test_the_renderer_has_the_same_measures() -> None:
    shaders, world = ((WEB / name).read_text("utf-8") for name in ("shaders.js", "world.js"))
    assert f"textureLod(uH,u,l).r*{TOP:g}." in shaders
    assert set(re.findall(r"vec2\((\d{2,},\d{2,})\)", shaders)) == {f"{WIDE},{HIGH}", "1920,1080"}
    assert f"WIDTH = {SIZE[0]}, HEIGHT = {SIZE[1]}, BOARD = [{WIDE}, {HIGH}]" in world


@pytest.mark.skipif(NODE is None, reason="needs node, which reads the flight without a browser")
def test_the_flight_in_the_page(tmp_path: Path) -> None:
    flight = _flight()
    flight.light_all(6)
    flight.turn(6)
    (tmp_path / "scene.json").write_text(json.dumps(flight.scene()), "utf-8")
    code = """
    import { readFileSync } from 'node:fs';
    const { cameraOf, stateOf } = await import(process.argv[1]);
    const scene = JSON.parse(readFileSync(process.argv[2]));
    const camera = cameraOf(scene.keys), state = stateOf(scene);
    const looks = [2, 2, 4].map(camera), light = [0, 1, 3, 7].map(at => {
      const { on, glow, turn, fade } = state(at);
      return { on: on.d1, glow: glow.d1, other: glow.d0, turn, fade };
    });
    console.log(JSON.stringify({ looks, light, end: state(scene.seconds).fade }));
    """
    assert NODE is not None
    script = tmp_path / "ask.mjs"
    script.write_text(code.replace("argv[1]", "argv[2]").replace("argv[2]))", "argv[3]))"), "utf-8")
    page = (WEB / "flight.js").as_uri()
    done = subprocess.run(
        [NODE, script, page, tmp_path / "scene.json"], capture_output=True, text=True, check=False
    )
    assert not done.returncode, done.stderr
    said = json.loads(done.stdout)
    first, again, last = said["looks"]
    assert first == again
    assert first["x"] == pytest.approx(flight.keys[1][2].x)
    assert last["x"] == pytest.approx(flight.keys[2][2].x)
    start, before, spoken, after = said["light"]
    assert start["fade"] < 0.2 and said["end"] == 0
    assert before["on"] == before["glow"] == before["other"] == 0
    assert spoken["on"] == 1 and spoken["glow"] > 0.9 and spoken["other"] == 0
    assert after["other"] > 0.5 and after["turn"] > 0.5


def test_the_python_of_the_guide_runs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    write_wav(tmp_path / "talk.wav", 10)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setitem(sys.modules, "md2pdfLib.film.person", SimpleNamespace(cut_person=len_of))
    monkeypatch.setattr(city_module, "render", lambda flight, *_, **__: flight.scene())
    monkeypatch.setattr(Flight, "still", lambda flight, at, out: flight.scene())
    monkeypatch.setattr(city_module, "film_of", lambda frames, count, out: out.touch())
    monkeypatch.setattr(project, "put_sound_under", len_of)
    blocks = re.findall(r"```python\n(.*?)```", GUIDE.read_text("utf-8"), re.S)
    assert len(blocks) == 4
    names: dict[str, object] = {}
    for block in blocks:
        exec(compile(block, str(GUIDE), "exec"), names)
    with wave.open("voice.wav") as voice:
        assert voice.getnframes() == 9 * voice.getframerate()
    assert Path("pictures.mp4").exists()


def len_of(*given: object, **_: object) -> int:
    """Stand in for a step of the guide that needs a real recording."""
    return len(given)


def test_the_guide_names_every_kind_and_step() -> None:
    guide = GUIDE.read_text("utf-8")
    steps = ["street", "wide", "visit", "look", "light_all", "turn", "ring", "dim"]
    assert all(hasattr(Flight, step) for step in steps)
    for name in [*KINDS, *steps]:
        assert f"`{name}`" in guide


def test_the_example_makes_a_film(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    made: list[Path] = []
    monkeypatch.setattr(example, "OUT", tmp_path)
    monkeypatch.setattr(Flight, "still", lambda flight, at, out: made.append(out))
    monkeypatch.setattr(Flight, "film", lambda flight, out: made.append(out))
    example.main()
    assert [path.name for path in made] == ["city.jpg", "city.mp4"]
    assert set(example.flight().lit) == {"source", "find", "steps"}
