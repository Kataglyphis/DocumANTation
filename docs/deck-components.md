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

Write each key on one line.

| Key | Holds |
| --- | --- |
| `title`, `subtitle`, `date` | The text of the title slide. `author` comes from `style/brand.json` |
| `cover` | A picture behind the title. Without one the title stands on a dark slide |
| `cover-alt` | What the picture shows, for a screen reader |
| `cover-focus` | The point that a crop must keep, as `"x,y"` in shares of the picture |
| `cover-box`, `cover-tag` | A frame around what matters, as `"x,y,width,height"` in shares of the picture, and its name |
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
| `figure` | a section | A drawing on the right half instead. It needs a dark tone |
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

## The components

| Div | Content | Attributes |
| --- | --- | --- |
| `points` | A list of up to 6 short texts. One may be the `.lead`, which is large | `columns` |
| `cards` | A list like `points`, with more colours for single items | `columns` |
| `stats` | A list whose bold heads are big numbers | `columns` |
| `flow` | A list of 2 to 6 steps along a line. `.accent` marks the step that matters now | |
| `table` | A pipe table; the first column is bold | `widths="2,3,3"` |
| `chart` | A pipe table of names and one or two number columns, drawn as bars | `title`, `unit`, `highlight` |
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

`cards` knows `.accent` for a coloured head, `.dark` for a quiet field behind the text, `.muted` for grey
text, and `span=2` for a card two columns wide.

Two attributes work on every component:

- `width` is its share of a `row`.
- `height` is its room when components stand below each other. A value below 1 is a share of the slide. From 1 on,
  the components share what is left in proportion to their values.

Text may stand above the components of a slide, never between or below them.

## What stops the build

A slide is drawn right or not at all. The error names the slide and the component. These are the common ones:

- **The text does not fit.** Text shrinks to 13 pt in `points`, 11 pt in a card and 10.5 pt in a table, never
  further. Shorten it or use fewer columns.
- **The title needs more than two lines.**
- **A section's name is too long, or there are more than 17 sections.** Each has one line on the contents slide.
- **An unknown attribute, mark or tone.** It is a typo, and the message lists what is allowed.
- **A component has no drawing yet.** The syntax knows the name, but no module draws it.
- **A chart has three series.** The brand has only two colours that a colour-blind reader can tell apart. Use a table
  or two charts.
- **A number cell holds a unit.** Write the number alone and set `unit=`.

Use a non-breaking space (`32\ GB`) to keep a number and its unit on one line.

## Adding a component

`components.lua` turns each div into a marker shape that carries the content as JSON, and Pandoc copies it into the
slide. After Pandoc, `slides.py` draws each slide again and `components.py` puts the drawn shapes in place of the
markers. The filter reads any content, so a new component needs no Lua:

1. Write `md2pdfLib/presentation/pptx/<module>.py` with one function `draw(spec, box, context)`.
2. Add one line to `COMPONENTS` in `registry.py`. Only a name that is new there also goes into `KINDS` in
   `components.lua`.
3. Show it in a file in `data/deck/`, and add it to `SAMPLES` in `tests/test_deck_components.py`. A test fails while
   either lacks it.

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

- `spec` is what the author wrote (`content.py`): `items()`, `table()`, `runs()`, `all(Image)`, `number()`, `choice()`.
  Call `holds()` and `takes()` first, so that nothing the author wrote is dropped in silence.
- `box` is the room for text and figures. `context.bleed` is what the component may paint up to the slide's edges.
- `context` holds the slide's `tone`, `picture(path)` to embed a picture, and `draw()` for nested components.
- `Drawn` returns the shapes and the height used. It may also ask for shapes `behind` the title, for another colour of
  the `title`, and for the tone under the `foot` line and the `page` number.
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
| Several texts on a grid | `draw_grid()` in `points.py` |

Widths come from Roboto's own advance widths in `roboto-widths.json`. `make_font_widths.py` writes that file from the
font. On a machine without Roboto, PowerPoint takes another font, and a line may break elsewhere. The other formats
ignore the markers, so use the components only in a PowerPoint deck. The Beamer slides know the headings' attributes
and `source` ([Beamer slides](build-pipeline.md#beamer-slides)).
