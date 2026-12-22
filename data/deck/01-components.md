# Lists

## Cards hold short facts

::: {.cards columns=3}
- [**Dark**]{.dark} for the one card that matters most.
- [**Accent**]{.accent} for its neighbour.
- **Plain** is the default tone.
- [**Muted and wide**]{.muted span=2} takes two of the three columns.
- **Code** such as `make deck` stands out by colour.
:::

::: notes
Speaker notes are Pandoc's own `notes` div; they never show on the slide.
:::

## Numbers come first, their meaning second

A line of text may stand above the components.

::: stats
- [**7**]{.accent} component kinds
- **0** shapes drawn by hand
- **100 %** editable in PowerPoint
:::

## A flow reads from left to right

::: flow
1. **Markdown** in any repository
2. **Pandoc** writes the slides
3. [**Finalize**]{.accent} draws the components
4. **PowerPoint** opens native objects
:::

::: source
Source: docs/deck-components.md
:::

# Data

## One series can highlight a row

::: {.chart title="Example values, ms (lower is better)" unit=ms highlight="Board B"}
| Board | Time |
| --- | --- |
| Board A | 120 |
| Board B | 75 |
| Board C | 240 |
:::

## Two charts or a chart and cards share a row

::: row
::: {.chart width=3 title="Example values, ms" unit=ms}
| Model | Board A | Board B |
| --- | --- | --- |
| Small | 40 | 60 |
| Large | 90 | 130 |
:::

::: {.cards columns=1 width=2}
- [**Reading**]{.accent} The second series is the slower board.
- **Limit** A chart takes at most two series.
:::
:::

## Tables keep the brand

::: {.table widths="2,3,3"}
| Attribute | On | Effect |
| --- | --- | --- |
| columns | cards, stats | Columns of the grid |
| span | one card | Columns the card takes |
| width | a component in a row | Its share of the slide's width |
| height | stacked components | Its share of the slide's height |
| highlight | chart | Rows in the accent colour |
:::
