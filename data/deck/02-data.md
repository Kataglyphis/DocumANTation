## One column of a table can stand out

::: {.table widths="5,3,3,2" emphasis=4}
| Example values | Board A | Board B | Gain |
| --- | --- | --- | --- |
| **Vision:** one picture | 120 ms | **40 ms** | 3 × |
| **Vision:** power | 12 W | 12 W | Same |
| **Text:** writing | 10 words/s | **20 words/s** | 2 × |
| **Text:** power | 14 W | 15 W | Similar |
:::

::: notes
Rows that open with the same bold word form a group. Bold words in a value cell mark the best value of a row.
:::

## Bars start at a base or run to a target {tone=soft}

::: row
::: {.chart title="Example power, watts" unit=W base="10, At rest" highlight="Board B" quiet="Board A"}
| Board | Power |
| --- | --- |
| Board A | 24 |
| Board B | 18 |
| Board C | 21 |
:::

::: {.chart title="Example speed (higher is better)" unit="%" target="100, Official"}
| Model | Share |
| --- | --- |
| **Small** 11 instead of 10 ms | 91 |
| **Large** 80 instead of 88 ms | 110 |
| **Medium** 50 instead of 42 ms | 84 |
:::
:::

## A stack shows the parts of a sum

::: {.chart .stack title="Example price of a board" unit="$,€" height=0.42}
| Part | Dollars | Euros |
| --- | --- | --- |
| Board | 300 | 255 |
| Shipping | 20 | 17 |
| Tax | 60 | 51 |
| Total | 380 | 323 |
:::

::: {.points columns=2}
- **True lengths** Every part is as long as its value.
- **Checked** The build adds the parts up and compares them with the last row.
:::

## A scatter shows what a gain costs

::: row
::: {.scatter width=5 x="Seconds for one answer" y="Right answers of 20" unit=s ymin=8 ymax=20 goal="Fast and right" corner=top-left}
| Model | State | x | y | Note |
| --- | --- | --- | --- | --- |
| Large | old software | 40 | 16 | 25 W |
| | new software | 29 | 17 | 24 W |
| | [with more memory]{.key} | 20 | 18 | 24 W |
| Small | old software | 18 | 12 | 20 W |
| | new software | 9 | 11 | 20 W |
:::

::: {.points columns=1 width=3}
- **An arrow** joins two states of one item.
- **A dotted line** leads to the `.key` state, which comes from another test.
- **The tint** marks the corner where a point should be.
:::
:::

## Dots can be counted {tone=night}

::: {.dots title="Example questions" height=3}
| Model | Right | All | Share |
| --- | --- | --- | --- |
| Large | 22 | 26 | 85 % |
| Small | 16 | 26 | 62 % |
:::

::: {.dots style=line all=52 title="All answers" height=2}
- [**4**]{.key} no answer at all
- [**10**]{.key-open} wrong answer
- [**38**]{.idle} right answer
:::

## A share is a part of a hundred dots

::: {.row height=2}
::: {.dots style=square title="Example load of one core" width=5}
| Load | Board A | Board B |
| --- | --- | --- |
| Waiting | 1 % | 3 to 4.5 % |
| Working | 49 % | 18 to 19 % |
:::

::: {.dots style=field title="Two counts span a field" width=4}
- **4** rows down
- **12** dots across
:::
:::

::: {.points columns=3}
- **One percent** is one dot of a square, filled from the lowest line up.
- **A range** has its uncertain part in a lighter green.
- **A field** shows two counts at once, one down and one across.
:::

## Lanes repeat until the slowest has finished {tone=night}

::: {.lanes height=0.44 unit=ms highlight="With both" quiet="Old software" title="Example values, one block is one picture" film=../presentation/images/title-background.jpg focus="0.5,0.3"}
| Setting | Time |
| --- | --- |
| Old software | 240 |
| New software | 100 |
| More memory | 60 |
| With both | 40 |
:::

::: {.points columns=3}
- **A block** is one picture that is done.
- **A dashed block** is not done when the slowest lane ends.
- **The lanes** compare times where the slowest takes at least twice as long.
:::

## The slide itself is the large amount {tone=deep}

::: {.area ratio=800}
- **2.4\ GB** a model: all 800 fields of this slide
- [**3\ MB**]{.key} one field: a memory

::: {.points columns=3}
- **To scale** The gold field is one of 800.
- **Between the lines** Words stand on the grid as on squared paper.
- **Alone** The figure needs the slide for itself.
:::
:::
