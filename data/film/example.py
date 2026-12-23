"""A film of twelve seconds, from a drawing to its sound; see docs/films.md § What you need."""

from __future__ import annotations

from pathlib import Path

from md2pdfLib.film import artcraft
from md2pdfLib.film.artcraft import Command
from md2pdfLib.film.motion import View, on_screen
from md2pdfLib.film.picture import Backdrop, cut_out, set_on
from md2pdfLib.film.plan import Plan
from md2pdfLib.film.plates import Frame, Question, Text
from md2pdfLib.film.project import build, export, still
from md2pdfLib.film.score import Score

OUT = Path(__file__).parent / "out"
SECONDS = 12.0
DECK = """title: A film on a slide
subtitle: The example of docs/films.md
opening: example.mp4
opening-still: still.png
opening-alt: "A film of a round toy that a detector finds; it ends on the word Found"
"""
SLIDES = """# From the plan to the slide {line="A click plays the film on its still picture."}

## The toy is found {tone=night}

::: {.photo fit=wide}
![Click to play.](still.png){film=example.mp4 alt="A round toy, found by a detector"}
:::
"""
# The face in the picture's pixels, and what the camera shows: all of it, then the face.
FACE = (600, 290, 1320, 800)
WHOLE, CLOSE = View(0, 960, 540, 1), View(4.6, 960, 510, 1.5)


def draw_photo(out: Path) -> Path:
    """Stand in for a photo: a round toy before a wall that nobody wants to see."""

    def oval(box: list[int], color: str) -> Command:
        return Command("shape.create", {"kind": "ellipse", "rect": box, "fill": color})

    wall = {"width": 1920, "height": 1080, "resolution": 72, "background": "#b9a98f"}
    stripes = [
        Command("shape.create", {"rect": [x, 0, 70, 1080], "fill": "#a8977b"})
        for x in range(0, 1920, 210)
    ]
    toy = [
        oval([560, 180, 800, 860], "#c8552b"),
        oval([660, 330, 260, 300], "#fff6e8"),
        oval([1000, 330, 260, 300], "#fff6e8"),
        oval([760, 430, 110, 130], "#22252b"),
        oval([1050, 430, 110, 130], "#22252b"),
        oval([890, 700, 140, 60], "#7c2c12"),
    ]
    artcraft.photo([*stripes, *toy], out, new=wall)
    return out


def score() -> Score:
    """The sound on the times of the plan."""
    sound = Score(SECONDS)
    sound.sneak(0, 4.6)
    sound.pop(0.8)
    sound.pop(4.8, 79)
    sound.huh(7.0)
    sound.finish(9.7)
    return sound


def plan(picture: Path, sound: Path) -> Plan:
    """Who is there, what the detector sees, and how the toy takes it."""
    film = Plan("Example", SECONDS, OUT / "plates", sound)
    views = [WHOLE._replace(at=3.4), CLOSE, CLOSE._replace(at=8.6), WHOLE._replace(at=9.6)]
    film.picture(picture, 0, SECONDS, views, up=0.6)
    film.text(Text(("Who is *there*?",), (90, 200), 110), 0.8, 3.4)
    film.frame(Frame(on_screen(FACE, CLOSE), "toy 98%"), 4.8, 8.4)
    film.mark(Question((1640, 260), 330, 12), 7.0, 8.6)
    film.text(Text(("*Found.*",), (90, 200), 110), 9.7, SECONDS)
    return film


def main() -> None:
    """Make the picture, the sound and the film, and a deck that shows the film."""
    OUT.mkdir(exist_ok=True)
    cut = cut_out(draw_photo(OUT / "photo.png"), OUT / "cut.png")
    picture = set_on(cut, OUT / "toy.png", Backdrop(fade=(0.82, 0.97)))
    sound = score().save(OUT, "example")
    film = plan(picture, sound)
    project = build(film, OUT / "example.fcproj")
    export(project, OUT / "example.mp4")
    still(project, SECONDS - 0.1, OUT / "still.png")
    (OUT / "deck.yml").write_text(DECK, encoding="utf-8")
    (OUT / "01-film.md").write_text(SLIDES, encoding="utf-8")
    print(f"{OUT / 'example.mp4'}\n{film.cues()}")


if __name__ == "__main__":
    main()
