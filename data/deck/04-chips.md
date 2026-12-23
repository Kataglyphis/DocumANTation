# Chips and paths {tone=night figure=chip line="A drawing shows what a list explains."}

## A chip shows its cores and its units

::: chip
- **8 × Big** These cores stand first in the list. They are white in every figure.
- **8 × Fast** These cores are taller and green, so one look tells the two apart.
- **Memory** Up to four units lie on the front edge
- **Video** Each has a line to its text
- **Links** The lines never cross
:::

::: source
Source: docs/deck-components.md. The drawing is not to scale.
:::

## Cores that wait are only outlines {tone=deep}

::: row
::: {.chip waiting=fast width=4}
- **8 × Big** At work
- **4 × Fast** Still waiting
:::

::: {.points columns=1 width=8}
- **Narrow** Beside a text the chip pulls its layers apart to use the height.
- **Counted** A head starts with its number of cores, from 2 to 8.
- **Waiting** `waiting` names the cores that are there but not in use.
:::
:::

## Bars as long as the vectors {tone=soft}

::: {.spec unit=bit height=2 title="One bar is one core, as long as its vectors"}
| Cores | Length | Made for |
| --- | --- | --- |
| 8 × Big | 256 | Ordinary software |
| 4 × Fast | 1024 | Long rows of numbers |
:::

::: points
- **To scale** The longest vectors are green, on a dark band where the slide is light.
- **Counted** Each core has its own bar.
:::

# Plugins and steps {tone=deep figure=plugs line="A green card hangs above its free slot."}

## Cards sit in a socket, and one is on its way

::: path
1. **Before** Solid lines are done
2. [**Now**]{.key} One step at most is gold
3. [**Later**]{.open} Dots lead to what is still to come
:::

::: {.plugs base="One runtime" label="These cards are in their slots"}
- Alpha
- Beta
- Gamma
- [Delta]{.next cores=8}

::: points
- **Points** The base has a name and room for short texts beside it.
:::
:::

::: source
Source: docs/deck-components.md
:::

## A path can split {tone=night}

::: {.path height=2}
1. **Build** One recipe
2. [**Publish**]{split="amd64,arm64,riscv64"} One tag holds three images
3. [**Pull**]{.key} The path goes on along the last branch
4. [**Run**]{.open} This step is still to come
:::

::: points
- **Branches** Two to four of them, with names or without.
- **Text** Long texts get the wider columns.
:::
