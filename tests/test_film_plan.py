"""Plates, pictures, the plan of a film and the project that is built from it."""

from __future__ import annotations

import os
import re
import subprocess
from collections.abc import Callable
from pathlib import Path

import pytest
from film_fakes import FakeArtCraft, mp4
from pptx_deck import png

from data.film import example
from md2pdfLib.film import project
from md2pdfLib.film.artcraft import ArtCraftError
from md2pdfLib.film.motion import MIDDLE, View, camera, on_screen, view_at
from md2pdfLib.film.mp4 import read_film
from md2pdfLib.film.picture import EDGE, Backdrop, cut_out, set_on
from md2pdfLib.film.plan import Plan
from md2pdfLib.film.plates import Frame, Question, Text, draw_plate
from md2pdfLib.film.project import TICKS, build, dress, export, put_sound_under
from md2pdfLib.pandoc_builder import BuildError
from md2pdfLib.presentation.pptx.tones import ACCENT, NIGHT

GUIDE = Path(__file__).resolve().parents[1] / "docs/films.md"
WHOLE = View(0, 960, 540, 1)


@pytest.fixture
def plan(tmp_path: Path) -> Plan:
    (tmp_path / "still.png").write_bytes(png(1920, 1080))
    (tmp_path / "film.mp4").write_bytes(mp4(seconds=4))
    return Plan("Film", 10, tmp_path / "plates")


# Motion and film headers


def test_the_camera_rests_eases_and_zooms_by_factors():
    views = [WHOLE._replace(at=1), View(3, 960, 540, 4)]
    assert view_at(views, 0).zoom == 1 and view_at(views, 9).zoom == 4
    assert view_at(views, 2).zoom == pytest.approx(2)
    assert view_at(views, 1.2).zoom < 1.03, "it starts gently"


def test_a_resting_camera_has_one_key_for_each_parameter():
    assert len(camera([WHOLE, WHOLE._replace(at=5)], 0, 9)) == 2


def test_a_move_is_keyed_inside_its_clip_only():
    keys = camera([WHOLE._replace(at=1), View(3, 0, 0, 2)], 2, 9)
    assert min(key.at for key in keys) == 2 and max(key.at for key in keys) == 3


def test_a_box_follows_the_camera():
    assert on_screen((0, 0, 1920, 1080), WHOLE) == (0, 0, 1920, 1080)
    assert on_screen((900, 500, 1000, 600), View(0, 950, 550, 2)) == (860, 440, 1060, 640)


@pytest.mark.parametrize("long", [False, True])
def test_a_film_header_is_read(tmp_path: Path, long: bool):
    (tmp_path / "a.mp4").write_bytes(mp4(1280, 720, 7.5, long=long))
    assert read_film(tmp_path / "a.mp4") == (1280, 720, 7.5)


@pytest.mark.parametrize("data", [b"", b"no film at all, only text", mp4(0, 0), mp4()[:70]])
def test_what_is_no_film_is_refused(tmp_path: Path, data: bytes):
    (tmp_path / "a.mp4").write_bytes(data)
    with pytest.raises(BuildError):
        read_film(tmp_path / "a.mp4")


# Plates


def test_stars_set_words_in_the_accent():
    text = Text(("It *looks* things *up*.",), (90, 200))
    made, *styled = text.commands()
    assert made.params["text"] == "It looks things up." == text.words
    assert made.params["font"] == "Roboto"
    spans = [command.params["range"] for command in styled]
    assert [text.words[slice(*span)] for span in spans] == ["looks", "up"]
    assert {command.params["color"] for command in styled} == {f"#{ACCENT.lower()}"}


@pytest.mark.parametrize(
    ("text", "message"),
    [
        (Text(("small",), (90, 200), 20), "under 34"),
        (Text(("far too long for one line of a film",), (90, 200), 140), "does not fit"),
        (Text(("left",), (20, 200)), "does not fit"),
        (Text(("high",), (90, 70)), "upper and lower edge"),
        (Text(("one", "two"), (90, 980)), "'two' is not 60 pixels"),
    ],
)
def test_a_text_that_nobody_reads_is_refused(text: Text, message: str):
    with pytest.raises(ArtCraftError, match=message):
        text.commands()


def test_the_tag_moves_inside_a_frame_at_the_upper_edge():
    def plate(top: float) -> float:
        return Frame((100, top, 500, 700), "cat").commands()[1].params["rect"][1]

    assert plate(300) < 300 and plate(10) == 10


def test_a_frame_without_a_box_is_refused():
    with pytest.raises(ArtCraftError, match="has no box"):
        Frame((500, 10, 100, 90)).commands()


def test_a_font_that_is_missing_stops_the_plate(tmp_path: Path, fake: FakeArtCraft):
    fake.warning = "font 'Roboto' is not installed"
    with pytest.raises(ArtCraftError, match="not installed.*BRAND_FONT_DIR"):
        draw_plate(Question((400, 400)), tmp_path / "q.png")


# Pictures


def test_a_cut_out_stays_editable(tmp_path: Path, fake: FakeArtCraft):
    photo = tmp_path / "photo.jpg"
    photo.write_bytes(b"photo")
    wrong = [(0, 0), (90, 0), (0, 90)]
    cut_out(photo, tmp_path / "cut.png", remove=[wrong], shiftEdge=-20)
    assert (tmp_path / "cut.pcraft").is_file() and (tmp_path / "cut.png").is_file()
    refine = fake.named("select.refineEdge")[0]
    assert refine["shiftEdge"] == -20 and refine["radius"] == EDGE["radius"]
    assert refine["edits"] == [
        {"tool": "lasso", "mode": "subtract", "points": [[0, 0], [90, 0], [0, 90]]}
    ]
    assert photo.read_bytes() == b"photo"


def test_a_wrong_edge_or_photo_is_refused(tmp_path: Path):
    with pytest.raises(ArtCraftError, match="no photo"):
        cut_out(tmp_path / "none.jpg", tmp_path / "cut.png")
    (tmp_path / "a.jpg").touch()
    with pytest.raises(ArtCraftError, match="the edge has no soft"):
        cut_out(tmp_path / "a.jpg", tmp_path / "cut.png", soft=1)


def test_a_backdrop_lies_under_the_subject_and_its_fade_above(tmp_path: Path, fake: FakeArtCraft):
    cut = tmp_path / "cut.png"
    cut.write_bytes(png(1000, 2000))
    backdrop = Backdrop(fade=(0.8, 0.9), turned=True)
    set_on(cut, tmp_path / "on.jpg", backdrop, [Question((500, 500))])
    order = [name for name, _ in fake.commands]
    assert order[:4] == [
        "gradient.fill.create", "file.placeEmbedded", "edit.transform", "gradient.fill.create"
    ]  # fmt: skip
    assert order[4] == "type.create"
    light, fade = fake.named("gradient.fill.create")
    assert light["style"] == "radial" and light["to"][0] - light["from"][0] == 620
    assert (fade["from"], fade["to"]) == ([0, 1600], [0, 1800])
    assert fake.named("file.placeEmbedded")[0]["scale"] == 100
    new = next(words for _, words in fake.calls if "--new" in words)
    assert f"#{NIGHT.lower()}" in new[new.index("--new") + 1]


def test_a_fade_needs_two_rising_shares(tmp_path: Path):
    (tmp_path / "cut.png").write_bytes(png(10, 10))
    with pytest.raises(ArtCraftError, match="two rising shares"):
        set_on(tmp_path / "cut.png", tmp_path / "on.png", Backdrop(fade=(0.9, 0.2)))


# The plan


def test_a_plan_refuses_what_cannot_be_seen(plan: Plan, tmp_path: Path):
    word = Text(("One",), (90, 200))
    with pytest.raises(ArtCraftError, match=r"needs 1\.3 s to be read"):
        plan.text(word, 1, 2)
    with pytest.raises(ArtCraftError, match="leaves the 10 s film"):
        plan.text(word, 8, 11)
    with pytest.raises(ArtCraftError, match="no picture"):
        plan.picture(tmp_path / "none.png", 0, 1)
    with pytest.raises(ArtCraftError, match=r"has 4\.00 s, too few"):
        plan.picture(tmp_path / "film.mp4", 0, 5)
    with pytest.raises(ArtCraftError, match="too few"):
        plan.picture(tmp_path / "film.mp4", 0, 3, source_start=2)
    (tmp_path / "a.gif").touch()
    with pytest.raises(ArtCraftError, match="is none of"):
        plan.picture(tmp_path / "a.gif", 0, 1)


def test_what_comes_later_lies_above_what_it_overlaps(plan: Plan, tmp_path: Path):
    still = tmp_path / "still.png"
    for start, end in ((0, 4), (3, 7), (6, 10)):
        plan.picture(still, start, end)
    plan.mark(Question((300, 300)), 1, 3)
    plan.text(Text(("One",), (90, 200)), 1, 3)
    plan.text(Text(("Two",), (90, 200)), 5, 8)
    plan.frame(Frame((100, 100, 400, 400)), 1, 3)
    tracks = [(clip.kind, track) for track, clip in plan.tracks()]
    assert tracks == [
        ("picture", 2), ("picture", 3), ("picture", 4), ("frame", 5),
        ("text", 6), ("text", 6), ("mark", 7),
    ]  # fmt: skip


def test_the_last_text_stays_until_the_film_ends(plan: Plan):
    plan.text(Text(("One",), (90, 200)), 1, 3)
    plan.text(Text(("End",), (90, 200)), 7, 10)
    ends = [[k.value for k in clip.keys if k.param == "opacity"][-1] for clip in plan.clips]
    assert ends == [0, 100]


def test_the_cues_name_every_clip_in_order(plan: Plan):
    plan.text(Text(("*Two*",), (90, 200)), 5, 7)
    plan.frame(Frame((100, 100, 400, 400), "cat"), 1, 3)
    assert plan.cues().splitlines()[2:] == [
        "| 1.00 | 3.00 | frame | cat |",
        "| 5.00 | 7.00 | text | Two |",
    ]


# The project


def test_a_project_has_one_named_clip_for_every_text(
    plan: Plan, tmp_path: Path, fake: FakeArtCraft
):
    plan.sound = tmp_path / "s.wav"
    plan.sound.touch()
    plan.picture(tmp_path / "still.png", 0, 5)
    plan.picture(tmp_path / "film.mp4", 5, 8, source_start=1)
    plan.text(Text(("Hello",), (90, 200)), 1, 4)
    build(plan, tmp_path / "f.fcproj")
    matte, *placed = fake.named("timeline.place")
    assert matte["track"] == "V1" and matte["duration"] == {"seconds": 10}
    assert [clip["track"] for clip in placed] == ["V2", "V2", "V3", "A1"]
    assert placed[1]["sourceIn"] == {"seconds": 1} and "sourceIn" not in placed[0]
    assert "Hello" in [params["name"] for params in fake.named("clip.rename")]
    keyed = [params for params in fake.named("effects.setParam") if "keyframe" in params]
    assert min(params["time"] for params in keyed) == TICKS, "the text's first key is at 1 s"
    still = [params for params in fake.named("effects.setParam") if "keyframe" not in params]
    assert {tuple(params["value"]) for params in still if params["param"] == "anchor"} == {MIDDLE}


def test_an_empty_plan_or_a_missing_sound_is_refused(plan: Plan, tmp_path: Path):
    with pytest.raises(ArtCraftError, match="shows nothing"):
        build(plan, tmp_path / "f.fcproj")
    plan.sound = tmp_path / "none.wav"
    with pytest.raises(ArtCraftError, match="no sound"):
        build(plan, tmp_path / "f.fcproj")


def test_dressing_leaves_the_finished_project_alone(tmp_path: Path, fake: FakeArtCraft):
    for name in ("a.fcproj", "s.wav", "q.png"):
        (tmp_path / name).write_text(name, encoding="utf-8")
    source, sound, mark = (tmp_path / name for name in ("a.fcproj", "s.wav", "q.png"))
    dress(source, tmp_path / "b.fcproj", sound, [(mark, 1, 3), (mark, 5, 6)])
    assert all(str(source) not in words for _, words in fake.calls)
    assert [clip["track"] for clip in fake.named("timeline.place")] == ["new", "new", "A1"]
    assert len(fake.named("file.import")[0]["paths"]) == 2, "one mark shown twice is one file"
    with pytest.raises(ArtCraftError, match="a name of its own"):
        dress(source, source, sound)
    with pytest.raises(ArtCraftError, match="nothing to put"):
        dress(source, tmp_path / "b.fcproj")


def test_an_export_without_sound_says_so(tmp_path: Path, fake: FakeArtCraft):
    export(tmp_path / "a.fcproj", tmp_path / "a.mp4", sound=False)
    export(tmp_path / "a.fcproj", tmp_path / "a.mp4")
    assert ["--no-audio" in words for _, words in fake.calls] == [True, False]


Mux = Callable[[float], list[list[str]]]


@pytest.fixture
def mux(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Mux:
    """An ffmpeg that writes a film of so many seconds, and the calls it gets."""
    (tmp_path / "a.mp4").write_bytes(mp4(seconds=4))
    (tmp_path / "s.wav").touch()
    monkeypatch.setenv(project.FFMPEG_VARIABLE, "docker run 'my image'")
    monkeypatch.setattr(project.shutil, "which", lambda name: f"/bin/{name}")

    def install(seconds: float) -> list[list[str]]:
        calls: list[list[str]] = []

        def run(command: list[str], *, cwd: Path, **_: object) -> subprocess.CompletedProcess[str]:
            calls.append(command)
            (cwd / command[-1]).write_bytes(mp4(seconds=seconds))
            return subprocess.CompletedProcess(command, 0, "", "")

        monkeypatch.setattr(subprocess, "run", run)
        return calls

    return install


def test_new_sound_copies_the_pictures(tmp_path: Path, mux: Mux):
    calls = mux(4)
    put_sound_under(tmp_path / "a.mp4", tmp_path / "s.wav", tmp_path / "b.mp4")
    command = calls[0]
    assert command[:3] == ["/bin/docker", "run", "my image"]
    assert command[command.index("-c:v") + 1] == "copy"
    assert not any(os.sep in word for word in command[3:]), "a container sees one folder only"


def test_sound_of_another_length_or_place_is_refused(tmp_path: Path, mux: Mux):
    mux(5)
    film, sound = tmp_path / "a.mp4", tmp_path / "s.wav"
    with pytest.raises(ArtCraftError, match="not as long"):
        put_sound_under(film, sound, tmp_path / "b.mp4")
    with pytest.raises(ArtCraftError, match="must lie beside"):
        put_sound_under(film, sound, tmp_path / "other/b.mp4")
    with pytest.raises(ArtCraftError, match="overwrite"):
        put_sound_under(film, sound, film)


# The guide


def test_the_python_of_the_guide_runs(
    tmp_path: Path, fake: FakeArtCraft, monkeypatch: pytest.MonkeyPatch
):
    (tmp_path / "photo.jpg").write_bytes(b"photo")
    monkeypatch.chdir(tmp_path)
    blocks = re.findall(r"```python\n(.*?)```", GUIDE.read_text("utf-8"), re.S)
    assert len(blocks) == 4
    names: dict[str, object] = {}
    for block in blocks:
        exec(compile(block, str(GUIDE), "exec"), names)
    assert (tmp_path / "toy.mp4").is_file() and (tmp_path / "still.png").is_file()
    assert fake.named("midi.note_add") and fake.named("timeline.place")


def test_the_markdown_of_the_guide_is_that_of_the_example():
    guide = GUIDE.read_text("utf-8")
    slide = re.search(r":{3} \{\.photo.*?\n:{3}\n", example.SLIDES, re.S)
    opening = [line for line in example.DECK.splitlines() if line.startswith("opening")]
    assert slide and slide.group(0) in guide
    assert len(opening) == 3 and "\n".join(opening) in guide


def test_the_example_makes_a_film_and_a_deck(
    tmp_path: Path, fake: FakeArtCraft, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(example, "OUT", tmp_path)
    example.main()
    assert {"example.mp4", "still.png", "deck.yml", "01-film.md"} <= {
        path.name for path in tmp_path.iterdir()
    }
    assert len(fake.named("clip.rename")) == 5
