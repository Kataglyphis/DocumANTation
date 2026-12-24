# Deck components

`deck` builds a PowerPoint deck from a directory of Markdown files. The directory may lie in any
repository. The build draws the title, the contents and the section slides, and it turns fenced divs
into text blocks, big numbers, pictures and [figures](deck-figures.md). Everything is a native PowerPoint object in
the brand's colours, so you can still edit it there.

`data/deck/` shows every component, every tone and every kind of slide. Copy the syntax from there.

## A deck in your own repository

| File | Holds |
| --- | --- |
| `deck.yml` | The deck's title and its cover, see below |
| `01-*.md`, `02-*.md` … | The slides, in the order of the file names |
| Pictures | PNG and JPEG files, named relative to this directory |
| `out/` | The finished deck. The build creates it and keeps it out of git |

```bash
DECK_DIR=docs/slides/my-deck DECK_NAME=My-Deck STRICT_WARNINGS=1 \
  path/to/DocumANTation/scripts/build_in_container.sh deck
```

`#` starts a section with its own slide, and `##` starts a slide. A deck without a section has no
contents slide. Speaker notes go into Pandoc's own `::: notes` div, on a section slide too.

### Look at the slides

`preview_deck.sh` turns a finished deck into a PDF and one picture per slide. LibreOffice draws them, so no PowerPoint is
needed. Films show their still picture. The first run builds a small image with LibreOffice:

```bash
path/to/DocumANTation/scripts/preview_deck.sh docs/slides/my-deck/out/My-Deck.pptx preview
```

### deck.yml

Write each key on one line. `author` may hold a list, which becomes one line on the slide.

| Key | Holds |
| --- | --- |
| `title`, `subtitle`, `date` | The text of the title slide. `author` comes from `style/brand.json` |
| `cover` | A picture beside the title, or behind it with `cover-text: right`. Without one the title stands on a dark slide |
| `cover-alt` | What the picture shows, for a screen reader |
| `cover-focus` | The point that a crop must keep, as `"x,y"` in shares of the picture |
| `cover-box`, `cover-tag` | A frame around what matters, as `"x,y,width,height"` in shares of the picture, and its name. It must stay in the visible part and off the title |
| `cover-text` | `left` (the default) or `right`: the side of the text |
| `opening`, `opening-still`, `opening-alt` | A [film over the title slide](films.md#6-the-film-on-its-slide), its last frame, and what it shows |
| `charts` | `excel` (the default) for bar charts with a table you can edit, or `shapes` for bars that look the same in every program. DeckCraft 0.20 shows the hidden axes of an Excel chart over the names of its rows |
| `toc-title` | The title of the contents slide, `Contents` by default |

## Slides

A heading takes attributes in braces:

```markdown
# Benchmark 1 {tone=accent picture=boxes.jpg focus="0.5,0.4" line="One sentence."}

## Where the models go wrong {tone=night}

## Sources {layout=closing}
```

| Attribute | On | Effect |
| --- | --- | --- |
| `tone` | both | The colours of the slide |
| `line` | a section | One sentence: under the title beside a picture, else large |
| `picture`, `focus`, `alt` | a section | A picture on the right half, the point a crop must keep, and its description |
| `figure` | a section | A drawing on the right half instead: `chip` or `plugs`. It needs a dark tone |
| `layout=closing` | a slide | A list of links in two columns, with the author and the date under them. It needs a dark tone |

### Tones

| Tone | Use |
| --- | --- |
| `white` | The default |
| `soft` | A calm slide between white ones |
| `deep` | Dark green: one loud statement. The default of every second section |
| `night` | Almost black: pictures and big numbers. The default of a closing slide |
| `accent` | Bright green: sections, and rarely a slide. The default of every other section |

Put at most two dark or bright slides in a row, or none of them stands out.

### Plain Markdown

A slide needs no component. A list shrinks from 18 to 11 pt until it fits. A picture stands at the left edge with
its line under it, and two pictures in Pandoc's columns are equally high. A plain table looks like `::: table`.
Pandoc's `background-image` works on a slide without `tone`.

A link to a heading jumps to its slide, in a component too.

## The components

Two attributes work on every component:

- `width` is its share of a `row`.
- `height` is its room when components stand below each other. A value below 1 is a share of the slide. From 1 on,
  the components share what is left in proportion to their values.

Text may stand above the components of a slide, never between or below them. A picture, a plain table, code and
Pandoc's columns need a slide without components.

### Text and numbers

| Div | Content | Attributes |
| --- | --- | --- |
| `points` | A list of up to 6 short texts. One may be the `.lead`, which is large | `columns` |
| `cards` | A list like `points`, with more colours for single items | `columns` |
| `stats` | A list whose bold heads are big numbers | `columns` |
| `row` | Two or more components side by side | |
| `source` | One text of at most two lines, set small at the foot of the slide | |

Use `points` for text. An item starts with its head in bold. Brackets around the head give it a colour,
and brackets around the whole item make it the lead:

```markdown
::: {.points columns=2}
- [**A whole day at full load** So far I have tested minutes.]{.lead}
- **An 8-bit detector** Smaller numbers could be faster.
- [**Shorter texts**]{.accent} The longer the text, the slower the model.
:::
```

| Mark on an item | In | Effect |
| --- | --- | --- |
| `.accent` | `points`, `cards`, `stats` | A coloured head |
| `.muted` | `cards`, `stats`, `path` | Grey text |
| `.dark` | `cards` | A quiet field behind the text |
| `span=2` | `cards`, `points` | A text two columns wide |

An item takes one mark.

In `stats`, a single `.accent` item is set larger than the others. A unit behind the number is set smaller, as in
`**8.6 tokens/s**` or `**23 of 26**`. One item on a flat, wide place stands beside its text.

### Pictures

| Div | Content | Attributes |
| --- | --- | --- |
| `photo` | One picture, and a list of the frames on it | `fit`, `focus`, `scrim`, `crop` |
| `hero` | A sentence or up to 3 numbers as headings, a text under each number, and a list of up to 4 facts | `size`, `title` |
| `band` | Components on another tone, painted up to the edges | `tone` |
| `wall` | A list of 2 to 5 groups: a bold name, then names between commas. `.light` makes one thin | |
| `corrections` | A pipe table of up to 4 rows: what was asked (optional), what was said, what is right. `.kept` is not struck out, `.small` is a note at the end of an answer | |
| `dialog` | A list of 2 to 6 turns: `.me` right, `.tool` between, no mark left | `title` |

```markdown
## My board {tone=night}

::: row
::: hero
# 43\ ms

for one picture

- **Same accuracy** as before
:::

::: {.photo width=2 focus="0.5,0.3" scrim=left}
![The line under the picture](images/deck-components.png){alt="What it shows"}

- [Webcam]{box="0.02,0.01,0.46,0.38"}
- [the button]{.bare box="0.5,0.6,0.1,0.1"}
:::
:::
```

A `hero` heading with a normal space is a sentence: `# At most 27\ W for all of it`. Without one it is a number, and
what follows its first non-breaking space is the small unit: `43\ ms`, `23\ of\ 26`. Groups of three digits stay
together: `3\ 136\ MIPS`. A number takes no link and no mark. A sentence takes `.accent` for the words that count.

The heroes of a `row` share one size and one line, also inside bands. `size=` is only an upper limit, in points:
40 to 190 for a number, 28 to 54 for a sentence.

A `photo` in a `row` fills its column up to the edges of the slide, and the title and the source line move beside it.
So does a `band`. The photo shades what lies under text by itself. Two of them leave no room for the title, so give the
slide a dark tone, and each photo `scrim=top`.

A frame's box is in shares of the original picture, and `.bare` keeps its name in the alt text only. A frame or a name
on the title, the caption, the source line or the page number stops the build. The build log names frames that cross.

| `photo` | Effect |
| --- | --- |
| `fit=full` | The default: cropped around `focus` |
| `fit=wide` | The whole picture as large as it goes, alone on its slide, for the still of a film. Its caption and a short source line stand in a narrow column beside it |
| `fit=inset` | The whole picture inside the margins |
| `crop="x,y,width,height"` | Only this part of it, with `wide` and `inset` |
| `scrim=left` | On a dark slide the picture runs out into the slide. Also `right`; `top` lets the title run over a half; `bottom` shades the foot. Join two with a comma |

`film=` beside `alt=` on the picture puts a [film](films.md#6-the-film-on-its-slide) in its place, with `wide` and `inset`.

`data/deck/03-pictures.md` shows each of them.

### Figures

`table`, `chart`, `scatter`, `dots`, `lanes`, `area`, `path`, `plugs`, `chip` and `spec` have a page of their own:
[Deck figures](deck-figures.md).

## What stops the build

A slide is drawn right or not at all. The error names the slide and the component. These are the common ones:

- **The text does not fit.** `points` stay at 14 pt. Other text shrinks to 11 pt, in a table to 10.5 pt, and code to
  8 pt. A line in the build log that starts with `Note:` names a slide whose component went below 14 pt. Shorten the
  text or split the slide.
- **The title needs more than two lines.**
- **A section's name is too long, or there are more than 17 sections.** Each has one line on the contents slide.
- **An unknown attribute, mark, class or tone.** It is a typo, and the message lists what is allowed.
- **Something would be lost or covered:** a picture in a `cards` item, a caption in a `::: table`, a component on a
  section or closing slide, code beside a component.
- **A `::: source` stands directly under a section.** It belongs to a slide.
- **A link names no heading** of the deck.
- **A chart has three series.** The brand has only two colours that a colour-blind reader can tell apart. Use a table
  or two charts.
- **A number cell holds a unit or a negative number.** Write the number alone and set `unit=`. Bars start at zero.
- **A chip, a path or a socket has no room.** Shorten its texts or give it more `height`.
- **The bars of a `spec` would be too short to compare.** Shorten `unit`, give it more `width`, or use a table where the
  lengths are too far apart.

Use a non-breaking space (`32\ GB`) to keep a number and its unit on one line.

## Adding a component

`components.lua` turns each div into a marker shape that carries the content as JSON, and Pandoc copies it into the
slide. After Pandoc, `slides.py` draws each slide again and `components.py` puts the drawn shapes in place of the
markers. The filter reads any content, so a new component needs no Lua:

1. Write `md2pdfLib/presentation/pptx/<module>.py` with one function `draw(spec, box, context)`.
2. Add one line to `COMPONENTS` in `registry.py`. Only a name that is new there also goes into `KINDS` in
   `components.lua`.
3. Show it in a file in `data/deck/`, and add `tests/deck_samples/<name>.py` with a `SAMPLE`. The tests draw it on
   every tone, and fail while either file is missing.

```python
"""``::: badge``: one word on a plate."""


def draw(spec: Spec, box: Box, context: Context) -> Drawn:
    """The word in large type on the accent."""
    spec.holds(Prose)
    spec.takes("size")
    tone, runs = context.tone, spec.runs()
    style = fit(runs, Style(4000, tone.background, bold=True), box.cx, smallest=2000)
    plate = box._replace(cy=2 * style.line)
    baseline = box.y + style.line // 2 + style.ascent
    shapes = [
        rectangle("Plate", plate, fill(tone.mark)),
        text_at("Word", box.x + GAP, baseline, runs, style),
    ]
    return Drawn([group("Badge", plate, shapes, alt=plain(runs))], plate.cy)
```

- `spec` is what the author wrote (`content.py`): `items()`, `table()`, `runs()`, `all(Image)`, `number()`, `count()`,
  `choice()`. Nothing the author wrote may vanish in silence. So `holds()` names the blocks a component reads and
  `takes()` its attributes and marks. `items()`, `table()`, `runs()` and `Image.takes()` name what may stand on an item,
  a cell, a text and a picture: `spec.items(".accent", "span")`.
- `box` is the room for text and figures. `context.bleed` is what the component may paint up to the slide's edges.
- `context` holds the slide's `tone`, `picture(path)` to embed a picture, and `draw()` for nested components.
- `Drawn` returns the shapes and the height used. It may also ask for shapes `behind` the title, for another colour of
  the `title`, and for the tone under the `foot` line and the `page` number. `clear` is the part of the slide it leaves
  for the title and the source line. Its `notes` go to the build log; `small_text(size)` writes one for text below
  14 pt. `ground=True` says that it paints up to its edges, so that neighbours in a row keep a margin. `frames` are kept
  off the slide's texts, and neighbours share the smallest of their `sizes`, which arrives in `context.sizes`.
- A component with a `title` draws it with `draw_heading()` from `headings.py`, so that neighbours start at one height.
- Raise `ComponentError` for what cannot be drawn well.
- A drawing for `figure=` on a section slide has the same signature and one line in `SECTION_FIGURES` in `registry.py`.

| Need | Module |
| --- | --- |
| Positions as shares of the slide, boxes and columns | `geometry.py` |
| The colours of the tone, `fill()` | `tones.py` |
| Text: measured widths, the largest size that fits, a baseline | `typeset.py` |
| Rectangles, circles, lines, gradients, groups | `drawing.py` |
| Any other shape, from SVG path data | `paths.py` |
| The detector's frame with its name tag | `frames.py` |
| Pictures with a crop around a focus point | `pictures.py` |
| A ground of its own up to the edges | `reach()`, `wishes()` in `grounds.py` |
| Several texts on a grid | `draw_grid()` in `points.py` |
| Texts side by side, long ones in wider columns | `text_columns()` in `columns.py` |
| Many polygons or lines as one shape | `polygons()` in `polygons.py` |
| The part of a line that lies on a shape | `part_within()` in `polygons.py` |
| Solids seen from above at an angle | `isometric.py` |
| A title over a figure | `draw_heading()` in `headings.py` |
| The Excel file behind a chart | `workbook()` in `workbook.py` |

Widths come from Roboto's own advance widths in `roboto-widths.json`. `make_font_widths.py` writes that file from the
font. On a machine without Roboto, PowerPoint takes another font, and a line may break elsewhere. The other formats
ignore the markers, so use the components only in a PowerPoint deck. The Beamer slides know the headings' attributes
and `source` ([Beamer slides](build-pipeline.md#beamer-slides)).
