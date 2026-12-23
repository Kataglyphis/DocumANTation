# Deck figures

The figures of a [PowerPoint deck](deck-components.md). Each one is a fenced div, and its lengths, areas and counts are
to scale unless this page says otherwise.

| To show | Use |
| --- | --- |
| Exact values that people look up | `table` |
| Which one is larger, and by how much | `chart` |
| The parts of a sum | `chart .stack` |
| Two qualities at once, such as speed and accuracy | `scatter` |
| Counts that a viewer can see, such as 22 of 26 answers | `dots` |
| How often a quick one finishes while a slow one works | `lanes` |
| That one amount is hundreds of times larger than another | `area` |
| Steps, and how far you are | `path` |
| What plugs into what | `plugs` |
| A chip with two kinds of cores | `chip` |
| How long the vectors of the cores are | `spec` |

Every figure takes `width` and `height`, as [all components](deck-components.md#the-components) do. `data/deck/02-data.md`
and `data/deck/04-chips.md` show each of them. What stops the build:
[Deck components](deck-components.md#what-stops-the-build).

## Data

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

### Tables

`emphasis=4` sets the numbers of the fourth column large and its words quiet. Bold words in a value cell get the
accent colour, for example the best value of a row. Rows that open with the same bold word form a group, with lines
only around it.

### Bars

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

### Points in a plane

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

### Counted dots

| `style` | Content | Example row or item |
| --- | --- | --- |
| `rows` (default) | A table: name, count, all, and perhaps a note | `\| Large \| 22 \| 26 \| 85 % \|` |
| `line` | A list of groups; `all` must be their sum | `- [7]{.key} no answer` |
| `square` | A table of shares, one square of 100 dots per cell | `\| Idle \| 1 % \| 3 to 4.5 % \|` |
| `field` | A list of two counts: how many down, how many across | `- **4** instructions per cycle` |

In a `line` a group is `.key`, `.key-open`, `.open`, `.idle` or, without a mark, solid. A `field` takes no marks. A row
holds at most 120 dots.

### Lanes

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

### An area to scale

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

## Chips and steps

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
