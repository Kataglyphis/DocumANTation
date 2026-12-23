# Pictures and large type {tone=night line="One big thing per slide, and the words that explain it."}

## A photo fills one half {tone=night}

::: row
::: {.points columns=1 width=3}
- **A half** A photo in a row takes its column up to the edges, and the title moves beside it.
- **Frames** Each item of the photo's list is a frame, given in shares of the picture.
- **Scrim** `scrim=left` lets the picture run out into the slide.
:::

::: {.photo width=4 focus="0.5,0.36" scrim=left}
![A plush toy, seen by a camera](../presentation/images/title-background.jpg)

- [eye]{box="0.825,0.312,0.17,0.132"}
:::
:::

## A hero is one number {tone=night}

::: hero
# 43\ ms

- **The unit** follows a non-breaking space and is set small.
- **The facts** stand beside the number.
- **Up to three** Several numbers stand side by side, each over its own text.
:::

::: source
Source: an example value
:::

## Two halves share one size

::: row
::: {.band tone=white}
::: {.hero title="On the left"}
# 23\ of\ 26

**A band in a row** fills its column up to the edges, and the title moves beside it.
:::
:::

::: {.band tone=night}
::: {.hero title="On the right"}
# 1\ 234\ ms

**One size** The numbers of a row are as large as the longest one allows.
:::
:::
:::

::: source
Source: example values
:::

## A hero can also be a sentence {tone=accent}

::: hero
# One sentence, and the [words that count]{.accent}

- **Large** It takes at most four lines.
- **Facts** Up to four stand below it.
:::

## A wall of names

::: {.wall height=2}
- **Build** Pandoc, Python, LibreOffice
- **Check** Ruff, ty, pytest [with coverage]{.light}
- **Read** PowerPoint, Keynote, Google Slides
:::

::: {.band tone=accent}
::: {.points columns=2}
- [A band is a full-width strip in another tone.]{.lead}
- **Its content** Any component, one or more.
- **At the foot** It carries the source line and the page number.
:::
:::

::: source
Source: docs/deck-components.md
:::

## Corrections strike out what is wrong {tone=night}

::: corrections
| You ask | They say | Right |
| --- | --- | --- |
| **A model** How many visits were there? | 9 [without a look]{.small} | 7 |
| **A brochure** How fast is it? | [60\ TOPS]{.kept} | INT4 [with sparse weights]{.small} |
| **A friend** Is it done? | Yes. | Nearly. |
:::

## A dialog is a short chat {tone=soft}

::: row
::: {.dialog width=4}
- [How many visits were there?]{.me}
- [`day_summary` looks into the log]{.tool}
- There were **7 visits**.
:::

::: {.points columns=1 width=3}
- **Right** `.me` is the one who asks.
- **Between** `.tool` is what happens before the answer.
- **Left** An item without a mark is the answer.
:::
:::

## A photo stays whole {tone=night}

::: {.photo fit=wide}
![`fit=wide` shows all of a picture, such as the still of a film](../book/images/figure1.jpg)
:::
