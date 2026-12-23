# Text {picture=../presentation/images/title-background.jpg focus="0.5,0.3" alt="A plush toy with big round eyes" line="Text stands on the slide without a box."}

::: notes
Speaker notes work on a section slide too.
:::

## One point leads, the others follow

::: points
- [**One point may lead** It is set large, and the others stand beside it.]{.lead}
- **Head first** An item starts with its head in bold.
- **Then the body** One or two short sentences.
- **Links work** The [syntax](https://github.com/Kataglyphis/DocumANTation) is one page.
- **Code** such as `make deck` stands out by colour.
:::

::: notes
Speaker notes are Pandoc's own `notes` div; they never show on the slide.
:::

## Cards colour one point of many {tone=soft}

::: {.cards columns=3}
- [**Dark**]{.dark} gets a quiet field. Use it for the one card that matters most.
- [**Accent**]{.accent} has a coloured head.
- **Plain** is the default.
- [**Muted and wide**]{.muted span=2} steps back and takes two of the three columns.
- **Order** Cards fill the rows from left to right.
:::

# Numbers and steps {line="A number comes first, its meaning second."}

## Numbers stand in one row {tone=deep}

A line of text may stand above the components.

::: stats
- [**5**]{.accent} tones for a slide
- **0** shapes drawn by hand
- **100 %** editable in PowerPoint
:::

::: points
- **Stacked** Components stand below each other in the order of the Markdown.
- **Shared** Each one takes the room it needs, or the share that `height` gives it.
:::

## A flow reads from left to right {tone=night}

::: flow
1. **Markdown** in any repository
2. **Pandoc** writes the slides
3. [**Finalize**]{.accent} draws the components
4. **PowerPoint** opens native objects
:::

::: source
Source: docs/deck-components.md
:::

# Data {tone=night line="A chart keeps its numbers, and PowerPoint can edit them."}

## One series can highlight a row

::: {.chart title="Example values, ms (lower is better)" unit=ms highlight="Board B"}
| Board | Time |
| --- | --- |
| Board A | 120 |
| Board B | 75 |
| Board C | 240 |
:::

## A chart and its points share a row {tone=deep}

::: row
::: {.chart width=3 title="Example values, ms" unit=ms}
| Model | Board A | Board B |
| --- | --- | --- |
| Small | 40 | 60 |
| Large | 90 | 130 |
:::

::: {.points columns=1 width=2}
- [**Reading**]{.accent} The second series is the slower board.
- **Limit** A chart takes at most two series.
:::
:::

## A table has rules, not boxes

::: {.table widths="2,3,3"}
| Attribute | On | Effect |
| --- | --- | --- |
| columns | points, cards, stats | Columns of the grid |
| span | one card | Columns the card takes |
| width | a component in a row | Its share of the slide's width |
| height | stacked components | Its share of the slide's height |
| highlight | chart | Rows in the accent colour |
:::
