# Deck components

`deck` builds a PowerPoint deck from a directory of Markdown files. The directory may lie in any
repository. The build draws the title, the contents and the section slides, and it turns fenced divs
into text blocks, big numbers, flows, charts and tables. Everything is a native PowerPoint object in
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

`#` starts a section with its own slide, and `##` starts a slide. Speaker notes go into Pandoc's own
`::: notes` div, on a section slide too.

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

A link to a heading, such as `[the results](#results)`, jumps to its slide, in a component too.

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
![The line under the picture](board.jpg){alt="What it shows"}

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

`data/deck/03-pictures.md` shows each of them.

### Data

| Div | Content | Attributes |
| --- | --- | --- |
| `table` | A pipe table; the first column is bold | `widths="2,3,3"`, `emphasis` |
| `chart` | A pipe table of names and one or two number columns, drawn as bars | `title`, `unit`, `highlight`, `quiet`, `base`, `target` |
| `chart .stack` | Parts and their total, drawn as one bar | `title`, `unit`, `highlight` |
| `scatter` | Points in a plane: name, state, x, y and perhaps a note | `title`, `x`, `y`, `unit`, `goal`, `corner`, `xmin`, `xmax`, `ymin`, `ymax` |
| `dots` | Counted things as dots, in one of four styles | `title`, `style`, `highlight`, `all` |
| `lanes` | A table of names and times; every lane repeats until the slowest is done | `title` (needed), `unit`, `highlight`, `quiet`, `film`, `focus` |
| `area` | Two amounts; the slide is the large one and one field is the small one | `ratio` |

A cell holds a plain number, and `unit` holds what stands behind it. A figure shows every number as you wrote it, with
your decimals. `highlight` names the rows in the strong colour, separated by commas. In `chart` and `lanes`, `quiet`
names the rows that the others are compared with, for example the X100 cores: they get their grey-green, and all other
rows a green.

#### Numbers

In `stats`, a single `.accent` item is set larger than the others. A unit behind the number is set smaller, as in
`**8.6 tokens/s**` or `**23 of 26**`. One item on a flat, wide place stands beside its text.

#### Tables

`emphasis=4` sets the numbers of the fourth column large and its words quiet. Bold words in a value cell get the
accent colour, for example the best value of a row. Rows that open with the same bold word form a group, with lines
only around it.

#### Bars

```markdown
::: {.chart unit="%" target="100, Official" title="Speed (higher is better)"}
| Model | Share |
| --- | --- |
| **Small** 11 instead of 10 ms | 91 |
| **Large** 80 instead of 88 ms | 110 |
:::
```

- A name with a bold head has the rest of its cell as a small note under it.
- With two series the first bars carry their names, so there is no legend.
- `base="13, At rest"` leaves the start of every bar empty. `target="100, Official"` draws a line to reach. Each is a
  number, a comma and its name; the unit stands in `unit`. Both need one series, and a chart takes only one of them.
- `{.chart .stack unit="$,€"}` takes one or two value columns, with a unit for each. The last row is the total. Whole
  numbers must add up to it exactly. Numbers with decimals may miss it by their rounding, and a `Note:` says so.

#### Points in a plane

```markdown
::: {.scatter x="Seconds for one answer" y="Right answers of 26" unit=s ymin=10 ymax=26 goal="Fast and right" corner=top-left}
| Model | State | x | y | Note |
| --- | --- | --- | --- | --- |
| Large | old software | 44 | 20 | 25 W |
| | new software | 33 | 22 | 24 W |
| | [with more memory]{.key} | 23 | 23 | 25 W |
:::
```

- An empty first cell continues the item above. It takes up to 5 items with up to 3 states each, but the words need
  room: over the whole width, count on 3 items with 3 states or 5 with 2, and on 5 of 8 columns on 3 items.
- An arrow leads from each state to the next, or a short line when they are close. The `.key` state is gold and has a
  dotted line, for a point that was measured in another test. Two points that cover each other stop the build.
- A state name has one look in the whole figure: the first state is hollow, the later ones are filled.
- The words find a free place beside their point. A full figure sets them smaller, with a `Note:`, or ties them to their
  point with a line. When there is still no room, give it more height, change the bounds or shorten the words.
- `goal` tints the `corner` where a point should be: `top-left`, `top-right`, `bottom-left` or `bottom-right`.

#### Counted dots

| `style` | Content | Example row or item |
| --- | --- | --- |
| `rows` (default) | A table: name, count, all, and perhaps a note | `\| Large \| 22 \| 26 \| 85 % \|` |
| `line` | A list of groups; `all` must be their sum | `- [7]{.key} no answer` |
| `square` | A table of shares, one square of 100 dots per cell | `\| Idle \| 1 % \| 3 to 4.5 % \|` |
| `field` | A list of two counts: how many down, how many across | `- **4** instructions per cycle` |

In a `line` a group is `.key`, `.key-open`, `.open`, `.idle` or, without a mark, solid. A `field` takes no marks. A row
holds at most 120 dots.

#### Lanes

```markdown
::: {.lanes unit=ms highlight="With both" quiet="Old software" film=photo.jpg focus="0.5,0.3" title="One block is one picture"}
| Setting | Time |
| --- | --- |
| Old software | 240 |
| New software | 100 |
| With both | 40 |
:::
```

A lane is as long as the slowest time. Solid blocks are finished, the dashed one is not. `title` must say what a block
is. `film` fills every finished block with the picture, cropped around `focus`, and the values move beside the lanes.
The slowest of 2 to 6 lanes must take at least twice the fastest time.

#### An area to scale

```markdown
## The fast memory is small {tone=deep}

::: {.area ratio=800}
- **2.4\ GB** my language model: all 800 fields of this slide
- [**3\ MB**]{.key} one field: the fast memory

::: {.points columns=3}
- **To scale** One field of the slide is the memory.
:::
:::
```

`ratio` says how many times the small amount fits into the large one, from 200 to 4000. The build compares it with the
two amounts and stops when it is off by more than 5 %. When their units cannot be compared, a `Note:` asks you to check.
Words stand between the lines of the grid, which has gaps only behind letters. Too many words for the grid stop the
build. The figure needs the slide for itself; one row of up to 4 `points` may stand inside it.

### Chips

| Div | Content | Attributes |
| --- | --- | --- |
| `path` | A list of 2 to 6 steps along a line | |
| `plugs` | A list of 2 to 6 names, drawn as cards in a socket, and at most one `points` for the socket | `base`, `label` |
| `chip` | A list: two kinds of cores, then up to 4 other units | `waiting` |
| `spec` | A pipe table of 2 or 3 kinds of cores, the length of their vectors and, if you like, a text | `unit` |

```markdown
::: {.path height=2}
1. **Build** One recipe
2. [**Publish**]{split="amd64,arm64,riscv64"} One tag holds three images
3. [**Pull**]{.key} The board picks its own
4. [**Run**]{.open} Still to come
:::
```

| Mark on a step | Effect |
| --- | --- |
| `.key` | The gold station: where the path stands now. One step at most |
| `.open` | A hollow station. The line is dotted from the last step without this mark |
| `.muted` | Grey text |
| `split="a,b,c"` | The line fans out behind this step, once per path, and goes on along the last branch. `split=3` draws branches without names |

A path gives long texts the wider columns. Its text is 18 or 16 pt where the slide has room and every head stays on one
line, and 14 pt otherwise. The branches without stations are solid as soon as the step that splits is done. `flow` is
the older name: it takes `.accent` for `.key`, and its text may shrink to 11 pt.

```markdown
:::: {.plugs base="One runtime" label="In their slots"}
- Alpha
- Beta
- [Delta]{.next cores=8}

::: points
- **Open** The base has room for short texts.
:::
::::
```

The `.next` card hangs above its slot, one at most, and `cores` draws up to 16 cells on a card. A card without `cores`
shows a small sign for a chip where it is high enough. `label` is a short line over the cards that sit; it stands over
the widest run of them. As the last component of a slide, the base fills the slide's foot and the source line stands
on it. In a row it stays in its column.

```markdown
::: {.chip waiting=fast}
- **8 × Big** Ordinary software
- **8 × Fast** Not used yet
- **Memory** Up to four units lie on the front edge
:::
```

The first item is the white kind of core, the second the green one. Each head starts with its number of cores: 2, 4, 6
or 8, and takes at most 46% of the chip's width. `waiting` holds a part of a head, and those cores become dashed
outlines. In a column that is higher than wide, a chip without other units shows its cores alone, as large as they can
be. The drawing is not to scale, so say that in the source line.

```markdown
::: {.spec unit=bit}
| One bar is one core | Vector length | Made for |
| --- | --- | --- |
| 8 × Big | 256 | Ordinary software |
| 4 × Fast | 1024 | Long rows of numbers |
:::
```

Each core is one bar, at most 16 of a kind, and the bars are true to scale. The first two column names stand over the
cores and the bars, and the third one stands before each text; an empty name is left out. Every kind with the longest
vectors is green, and on a light slide it stands on a dark band.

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
- **A link names no heading** of the deck.
- **A component has no drawing yet.** The syntax knows the name, but no module draws it.
- **A chart has three series.** The brand has only two colours that a colour-blind reader can tell apart. Use a table
  or two charts.
- **A number cell holds a unit or a negative number.** Write the number alone and set `unit=`. Bars start at zero.
- **A chip, a path or a socket has no room.** Shorten its texts or give it more `height`.
- **The bars of a `spec` would be too short to compare.** Shorten `unit`, give it more `width`, or use a table where the
  lengths are too far apart.
- **There are more than 17 chapters**, which the contents slide cannot hold.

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
