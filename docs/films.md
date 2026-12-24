# Slides, pictures and films from start to end

This page goes the whole way once: source text, deck, cut-out, film, sound, and the film on its slide. The deck needs
only the container image. Pictures, films and sound are made by [ArtCraft](#what-you-need), through the small package
`md2pdfLib/film/`. Every colour and the font come from `style/brand.json`, so a film looks like the slides around it.

`data/film/` is a complete example of twelve seconds. It draws its own picture, so it needs no photo:

```bash
uv run python -m data.film.example     # picture, film, sound and the text of a deck, into data/film/out/
DECK_DIR=data/film/out DECK_NAME=film ./scripts/build_in_container.sh deck
```

## What you need

| For | Program | How it is found |
| --- | --- | --- |
| The deck | The container image | [Getting started](getting-started.md) |
| Pictures and texts | ArtCraft's PhotoCraft | `ARTCRAFT_DIR` names the folder that holds the apps, `C:/Program Files/ArtCraft` by default |
| Films | ArtCraft's FilmCraft | The same folder |
| Sound | ArtCraft's SoundCraft | The same folder |
| The font of the texts | Roboto as TTF files | Installed, or in the folder that `BRAND_FONT_DIR` names |
| New sound under a finished film | ffmpeg | On the `PATH`, or the command in `FFMPEG` |

Each step leaves an editable file beside its result: `.pcraft` for a picture, `.fcproj` for a film, `.scraft` for
sound. Open them in the ArtCraft apps to change something by hand. The next build writes them again, so a change that
should stay belongs in the source.

## 1. The text

Write down first what the audience should remember, one sentence for each slide. That sentence is the slide's title.
What you say goes into `::: notes`, and only what you show goes on the slide.

```markdown
## The toy is found {tone=night}

::: notes
The detector needs one look. The toy is less sure.
:::
```

## 2. The deck

A directory with a `deck.yml` and numbered Markdown files is a deck. [Deck components](deck-components.md) has the
syntax of slides, texts and pictures, and [Deck figures](deck-figures.md) helps you choose a figure. Build early and
look at every slide: the build stops for text that does not fit, but only you see a dull slide.

## 3. The cut-out

A photo often has a background that fits no slide. `cut_out()` lets PhotoCraft find the subject and refine its edge.
`set_on()` puts the subject on a ground in the brand's colours, with a soft light behind it.

```python
from pathlib import Path

from md2pdfLib.film.picture import Backdrop, cut_out, set_on

cut = cut_out(Path("photo.jpg"), Path("cut.png"), remove=[[(0, 860), (90, 860), (0, 960)]])
picture = set_on(cut, Path("toy.png"), Backdrop(fade=(0.82, 0.97)))
```

- `remove` and `add` are polygons in pixels, for a cushion that counts as the cat or an ear that is missing.
- `Backdrop` takes the `ground`, the `light` and where it stands. `fade` lets the picture run out into the slide, so give
  the ground the colour of the slide. `turned=True` hangs the subject upside down.
- Any frame or question mark of the next step may stand on the picture too: `set_on(..., marks=[Question((300, 300))])`.

## 4. The sound

Write the score before the film is final, on the times of the plan. It is a list of small events, played by
SoundCraft's own synths, so there is no recording to license.

```python
from md2pdfLib.film.score import Score

score = Score(12.0)
score.sneak(0, 4.6)
score.pop(4.8, 79)
score.huh(7.0)
score.finish(9.7)
sound = score.save(Path("."), "toy")
```

| Event | Say with it |
| --- | --- |
| `sneak(start, end)` | The quiet bed under a scene. `soft=0.7` and `melody=False` leave room for a voice |
| `pop(at)` | A text or a frame appears. A higher pitch each time counts up |
| `ding(at)` | That is right |
| `typing(start, end)` | Somebody types |
| `huh(at)` | A puzzled animal |
| `turn(at)` | Something falls over |
| `finish(at)` | The last picture. It needs 1.2 seconds |

`note()` and `glide()` play anything else on the voices in `score.py`.

## 5. The film

A `Plan` says what is on screen when, in seconds. `build()` draws every text as a picture of its own and makes a
FilmCraft project with one clip for each text, named after its words. So you can move or delete one text by hand.

```python
from md2pdfLib.film.motion import View, on_screen
from md2pdfLib.film.plan import Plan
from md2pdfLib.film.plates import Frame, Question, Text
from md2pdfLib.film.project import build, export, still

close = View(4.6, 960, 510, 1.5)
film = Plan("Toy", 12.0, Path("plates"), sound)
film.picture(picture, 0, 12, [View(3.4, 960, 540, 1), close], up=0.6)
film.text(Text(("Who is *there*?",), (90, 200), 110), 0.8, 3.4)
film.frame(Frame(on_screen((600, 290, 1320, 800), close), "toy 98%"), 4.8, 8.4)
film.mark(Question((1640, 260), 330, 12), 7.0, 8.6)
film.text(Text(("*Found.*",), (90, 200), 110), 9.7, 12)

project = build(film, Path("toy.fcproj"))
export(project, Path("toy.mp4"))
still(project, 11.9, Path("still.png"))
```

- A `View` is where the camera is at a time: the middle of what it shows, in the picture's pixels, and the zoom. The
  camera eases from one view to the next and rests outside them.
- `on_screen()` turns a box of the picture into the place of its frame while a view is shown.
- `picture()` also takes an `.mp4` or a `.mov` recording. It always plays in its own speed.
- `film.cues()` returns the plan as a table for the speaker.

The look is small on purpose:

- At most one main text and one frame at a time, in simple words. One word in the accent, set with stars.
- A text stands for one second and 0.3 more for each word, else the plan refuses it.
- The camera moves for 0.8 to 1.6 seconds and then rests. Never move it while somebody has to read.
- Main texts have 84 pixels or more, and nothing is under 34. Everything keeps 60 pixels off the edges.

Look at single frames with `still()` before you export, and at a sheet of small frames afterwards.

### Sound and marks for a finished film

`dress()` works on a copy of a finished project, so the approved film stays as it is. `put_sound_under()` changes only
the sound of a finished MP4 and copies its pictures bit by bit.

```python
from md2pdfLib.film.plates import draw_plate
from md2pdfLib.film.project import dress, put_sound_under

puzzled = draw_plate(Question((300, 300)), Path("puzzled.png"))
dressed = dress(project, Path("toy-dressed.fcproj"), sound, [(puzzled, 7.0, 8.5)])
export(dressed, Path("toy-dressed.mp4"))
```

`put_sound_under(film, sound, out)` needs all three files in one folder. `scripts/ffmpeg_in_container.sh` runs
ffmpeg from a container image there, for a machine without one. `ci-image-ref.sh` in ANTfrastructure
prints the name of the family image. From Windows, with the runtime in WSL:

```bash
export FFMPEG="wsl.exe -e env FFMPEG_IMAGE=<image> bash -l /mnt/c/path/to/DocumANTation/scripts/ffmpeg_in_container.sh"
```

## 6. The film on its slide

Name the film beside its still picture, in a `photo` with `fit=wide` or `fit=inset`. The slide shows the still, also
in the PDF, and a click plays the film in the same place:

```markdown
::: {.photo fit=wide}
![Click to play.](still.png){film=example.mp4 alt="A round toy, found by a detector"}
:::
```

A film can also open the talk. These three lines in `deck.yml` lay it over the whole title slide, where it plays by
itself. Its still is the last frame, because that one stays on the screen:

```yaml
opening: example.mp4
opening-still: still.png
opening-alt: "A film of a round toy that a detector finds; it ends on the word Found"
```

The deck holds the film, so one file is enough for the talk. A film that is missing, is no MP4 or has another shape
than its still stops the build.

## Traps

| Trap | What happens | What the kit does |
| --- | --- | --- |
| SoundCraft counts a clip's length in samples, not in seconds | The sound ends after the first moment | Writes samples, and checks that every note can be heard |
| SoundCraft numbers tracks and clips in one row | Notes land in a wrong clip | Checks the numbers that come back |
| A quiet export looks like a good one | A silent film on stage | Refuses a file that is too quiet |
| The glide of the synth makes the meow and the whistle | Without overlapping notes you hear a plain tune | `glide()` lets each note reach into the next |
| FilmCraft and PhotoCraft take another font when Roboto is missing | Lines get wider, and nobody notices | PhotoCraft draws the texts, and its warning is an error |
| A new export for new sound encodes the pictures again | The picture gets worse and may differ | `put_sound_under()` copies it |
| A frame rate that is not 30 | Cuts and keys land between two frames | Moves every time to the nearest frame |
| `convert` of a layered picture flattens it | The texts can no longer be edited | Keeps the `.pcraft` beside the PNG |
| The outline of a cut-out carries the old background | A light rim on a dark slide | `EDGE` cuts a little inside and cleans the colours |

Three more that no program finds:

- **A film shows more than a photo.** Look for faces, addresses, screens and house numbers in every scene.
- **A recording that you call uncut must be uncut.** Put explanations beside it, not in place of it.
- **PowerPoint plays the film, a PDF does not.** Keep the still picture good enough to stand alone.

## The package

| Module | Holds |
| --- | --- |
| `artcraft.py` | Finds the programs, runs lists of commands, and raises for the first refused one |
| `picture.py` | The cut-out and its backdrop |
| `plates.py` | Texts, frames and question marks as transparent pictures |
| `motion.py` | Fades, moves and the camera, as key frames |
| `plan.py` | What is on screen when, and what is refused |
| `project.py` | The FilmCraft project, its export, and new sound for a finished film |
| `score.py` | The voices and events of the sound |
| `mp4.py` | The size and length of a film, read from its header |
| `ffmpeg.py` | Runs ffmpeg, also from a container |

[A talk over a chip city](film-city.md) has the modules that show a speaker in front of an animated city.

The tests replace the programs by `FakeArtCraft`, as CI has none, and they run the Python on this page. After a change
to a command, run the example once with the real programs. To learn a command, ask the program, for example
`filmcraft-cli commands place` or `filmcraft-cli describe timeline.place`.
