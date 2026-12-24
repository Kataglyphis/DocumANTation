# A talk over a chip city

A film in which you talk while a camera flies over a city that looks like a chip. Each topic of the talk is a district.
It lights up at the moment you name it. [Slides, pictures and films](films.md) explains the other film tools.

![A chip city with six districts, all lit, seen from above](_static/film-city.jpg)

`data/film/city.py` is a complete example of nine seconds without a speaker:

```bash
uv run python -m data.film.city        # city.mp4 and city.jpg, into data/film/out/
```

## What you need

| For | Program | How it is found |
| --- | --- | --- |
| The pictures | Chrome and a graphics card with WebGL 2 | Installed, or named in `CHROME_EXECUTABLE` |
| The film | ffmpeg | [As for new sound](films.md#sound-and-marks-for-a-finished-film) |
| The names of the districts | Roboto as TTF files | Installed, or in the folder that `BRAND_FONT_DIR` names |
| The speaker | NumPy and OpenCV, which free-threaded Python cannot have | `uv sync --extra film` |

Everything stays on your machine. The page and its pictures go through a server that only this machine can reach.

## 1. The clock

Record the talk in one go and note which pieces you keep. `Talk` puts them one after another. From then on you can use
the seconds of the recording, and `film()` says when that moment comes in the film:

```python
from pathlib import Path

from md2pdfLib.film.talk import Talk

talk = Talk([(1.2, 4.0), (5.1, 9.0)], at=1.0)
said = talk.words({"hardware": 2.0, "vision": 6.3})
talk.cut_voice(Path("talk.wav"), Path("voice.wav"), seconds=9)
```

`cut_voice()` cuts the sound with the same clock, so lips and voice stay together over any number of cuts. Name the
length of the film in `seconds`, and silence fills the rest. A speech
recognition with a time for each word saves you the search for the seconds.

## 2. The speaker

```python
from md2pdfLib.film.person import cut_person

cut_person(Path("talk.mp4"), Path("person"), talk, box=(900, 500, 1920, 1080))
```

It writes one transparent picture for each frame that the talk shows. It looks for the person in front of smooth or
dark areas that touch the upper and side edges, so record with a background that is dark or strongly blurred. The
colours on both sides of the edge decide how much of each pixel is the person. The two frames before and after take
the noise out. Nothing in the face is drawn or guessed.

It needs a recording with 30 frames a second. What it does not do well:

- A sharp background. A shelf behind the speaker counts as a part of them.
- A hand in fast motion in front of a blurred room, as both are blurred. Look at the frames with quick gestures.
- Things from the room between an arm and the body, when they are sharp.

## 3. The city and the flight

```python
from md2pdfLib.film.city import City, District, Flight, Speaker

city = City(
    [
        District("hardware", "AI HARDWARE", "chips"),
        District("vision", "COMPUTER VISION", "cat"),
        District("agents", "AGENTS", "graph"),
    ]
)
flight = Flight(city, seconds=9, speaker=Speaker(Path("person"), talk, size=1.6))
flight.street(0.4)
flight.visit("hardware", said["hardware"])
flight.ring(said["vision"], "vision")
flight.visit("vision", said["vision"])
flight.light_all(7)
flight.wide(7.8)
flight.still(4, Path("look.jpg"))
flight.film(Path("pictures.mp4"))
```

A city has one to twelve districts and lays them out by itself. These kinds exist:

| Kind | Looks like | Good for |
| --- | --- | --- |
| `blocks` | Many towers | Hardware, memory |
| `chips` | Chips with pins | Boards, parts |
| `cores` | Sixteen equal cores | A processor with many cores |
| `mixed` | Two large and eight small cores | A phone's processor |
| `network` | Nodes in four layers | A model, an NPU |
| `lines` | Indented code | Software |
| `words` | Rows of words and a cursor | A language model, a chat |
| `cat` | A cat in a detector's corners | Computer vision |
| `graph` | Stations on a line that returns | Agents, a workflow |
| `bars` | Rising bars under a limit | Limits, results |
| `arrows` | Four growing arrows | Acceleration |

The steps of a flight, each with the second at which it happens:

| Step | Does |
| --- | --- |
| `street`, `wide`, `visit` | Flies along a street, over the whole city, or to a district and lights it |
| `look` | Arrives at a `Camera` that you describe yourself |
| `light_all`, `turn` | Lights every district, or turns all light to one colour for the last part |
| `ring` | Sends a ring of light from a district, for a click |
| `dim` | Darkens the upper part of the city behind a text, never the speaker |

Use `still()` until the picture is right. `film(out, quality=4)` makes a quick draft, and the default of 24 gives sharp
edges, a soft background and smooth motion.

## 4. Texts and sound

The film of the city is a clip like any other. Put it into a [plan](films.md) for texts and frames, or lay the voice
under it:

```python
from md2pdfLib.film.project import put_sound_under

put_sound_under(Path("pictures.mp4"), Path("voice.wav"), Path("talk-over-city.mp4"))
```

## Traps

| Trap | What happens | What the kit does |
| --- | --- | --- |
| A picture of the speaker does not load once | A single frame without a person, which nobody notices | Asks again, then stops the render |
| Chrome closes or a page fails | Some pictures are missing | Counts them, and gives the page's own message |
| Pictures of an earlier, longer film lie in the folder | They end up in the new one | Uses only as many as the film has |
| FilmCraft counts single pictures at 29.97 a second | Sound and picture drift apart | Makes a film with exactly 30 first |
| A cut without a fade | The voice clicks | Fades every piece in and out in 12 milliseconds |
| The speaker jumps at a cut | It looks like a mistake | Changes their size a little with every cut |

## The modules

| Module | Holds |
| --- | --- |
| `talk.py` | The clock, and the voice cut to it |
| `person.py` | The cut-out of the speaker |
| `city.py` | The districts, their layout, and the flight |
| `board.py` | The drawings of the board: heights, colours and light |
| `browser.py` | The server and the hidden Chrome |
| `web/` | The page that renders: shaders, the city, the flight and the speaker |
| `ffmpeg.py` | Runs ffmpeg, also from a container |

The tests play Chrome with a script and draw a person whose outline is known. They read the flight with Node when it is
there. No test runs the shaders, so render the example after a change in `web/`.
