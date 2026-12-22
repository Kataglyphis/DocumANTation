# Deck components

`deck` builds a PowerPoint deck from a directory of Markdown files. The directory may lie in any
repository. Fenced divs become cards, big numbers, flows, charts and tables. Every one of them is a
native PowerPoint object in the brand's colours, so you can still edit it there.

`data/deck/01-components.md` shows every component and is the syntax to copy from.

## A deck in your own repository

| File | Holds |
| --- | --- |
| `deck.yml` | `title`, `subtitle` and `date`. `author` comes from `style/brand.json` |
| `01-*.md`, `02-*.md` … | The slides, in the order of the file names |
| `out/` | The finished deck. The build creates it and keeps it out of git |

`#` starts a section with its own slide, and `##` starts a slide.

```bash
DECK_DIR=docs/slides/my-deck DECK_NAME=My-Deck STRICT_WARNINGS=1 \
  path/to/DocumANTation/scripts/build_in_container.sh deck
```

Images are found next to the Markdown files. Speaker notes go into Pandoc's own `::: notes` div.

## The components

| Div | Content | Attributes |
| --- | --- | --- |
| `cards` | A list, one card per item | `columns` |
| `stats` | A list whose bold heads are big numbers | `columns` |
| `flow` | A list of 2 to 6 steps, with arrows between them | |
| `table` | A pipe table; the first column is bold | `widths="2,3,3"` |
| `chart` | A pipe table of names and one or two number columns, drawn as bars | `title`, `unit`, `highlight` |
| `row` | Two or more components side by side | |
| `source` | One line, set small at the foot of the slide | |

An item starts with its head in bold. Put the head in brackets to give the card a colour or a width:

```markdown
::: {.cards columns=3}
- **Plain** is the default.
- [**Accent**]{.accent} stands out.
- [**Dark and wide**]{.dark span=2} takes two columns.
:::
```

The colours are `plain`, `accent`, `dark` and `muted`.

Two attributes work on every component:

- `width` is its share of a `row`.
- `height` is its share of the slide when components stand below each other.

Text may stand above the components of a slide, never between or below them.

## What stops the build

A component is drawn right or not at all. The error names the slide. These are the common ones:

- **The text does not fit.** Text shrinks to 11 pt in a card and 10.5 pt in a table, never further. Shorten it or use
  fewer columns.
- **A chart has three series.** The brand has only two colours that a colour-blind reader can tell apart. Use a table
  or two charts.
- **A number cell holds a unit.** Write the number alone and set `unit=`.

Use a non-breaking space (`32\ GB`) to keep a number and its unit on one line.

## How it works

`components.lua` turns each div into a marker shape that carries the content as JSON. Pandoc copies it into the slide.
`components.py` then replaces every marker with the drawn shapes. `cards.py`, `charts.py` and `tables.py` draw one
family each, on the helpers in `drawing.py`.

The widths are estimates for Roboto, on the large side. On a machine without Roboto, PowerPoint takes another font, and
a line may break elsewhere. The other formats ignore the markers, so use the components only in a PowerPoint deck.

To add a component, extend `components.lua` and the `match` in `components.py`, then show it in `data/deck/`. A test
fails while the showcase lacks it.
