# Five tones {line="One attribute on a heading turns the slide, and its blocks, links and code follow."}

## White is the default

::: {.note title="Note"}
A note states a fact. Its body is smaller than the text of the slide.[^white]
:::

::: {.warning title="Warning"}
A warning has its own colour on every tone, with the contrast that text needs.
:::

::: {.tip title="Tip"}
A tip, an example and `.examples` share this look: [the brand](https://jonasheinle.de).
:::

[^white]: A footnote stands above the foot of the slide.

::: source
A source line: `::: source` puts it here. [Repository](https://github.com/Kataglyphis/DocumANTation)
:::

## Soft is calm between white slides {tone=soft}

| Tone | Use | Turns |
| --- | --- | --- |
| `white` | The default of a slide | light |
| `soft` | A calm slide between white ones | light |
| `accent` | Sections, and rarely a slide | light |
| `deep` | One loud statement | dark |
| `night` | Pictures, code and big numbers | dark |

## Accent is for one sentence {tone=accent}

The bright tone carries text, a [link](https://github.com/Kataglyphis) and a list.

- Bullets and numbers take the deep green
- **Bold words** and `code` stay dark

::: {.block title="A block"}
Panels turn pale here.
:::

## Deep green carries a statement {tone=deep}

::: {.note title="Note"}
The same three blocks on a dark tone, and a footnote.[^deep]
:::

::: {.warning title="Warning"}
The warning turns yellow here, for the brown of the light slides would drown.
:::

::: {.tip title="Tip"}
Links turn bright too: [the brand](https://jonasheinle.de).
:::

[^deep]: The footnote, too, follows the tone.

::: source
A source line on a dark slide. [Repository](https://github.com/Kataglyphis/DocumANTation)
:::

## A table on deep green {tone=deep}

| Attribute | On | Effect |
| --- | --- | --- |
| `tone` | both | The colours of the slide |
| `picture` | a section | A picture on its right half |
| `layout` | a slide | `closing` sets links in two columns |

## Night is for pictures and code {tone=night}

| Tone | Use | Turns |
| --- | --- | --- |
| `accent` | Sections, and rarely a slide | light |
| `deep` | One loud statement | dark |
| `night` | Pictures, code and big numbers | dark |

1. Numbers, bullets and rules follow the tone
2. The text stays white, small print a little darker

# Light and dark {tone=night picture="data/presentation/images/title-background.jpg" focus="0.5,0.35" alt="A blurred toy face in blue and red light" line="A picture fills the right half, and the sentence stands under the title."}

## Terms, tasks and headings

### A third heading is a bold line

Tone
: One of five colour schemes

Cover
: The picture behind the title

### The same in short

- [x] The text is as large as the slide allows
- [ ] What does not fit stops the build

## A listing beside its explanation

:::::::: {.columns}
::::: {.column width="58%"}
```python {.listing title="greet.py" linenos=true}
def greet(name: str) -> str:
    """One line for the console."""
    return f"Hello, {name}!"


print(greet("Ada"))
```
:::::
::::: {.column width="38%"}
- `.listing` names the box
- `linenos` counts the lines
- `width` sets the column
:::::
::::::::

## The same listing on night {tone=night}

:::::::: {.columns}
::::: {.column width="58%"}
```python {.listing title="greet.py" linenos=true}
def greet(name: str) -> str:
    """One line for the console."""
    return f"Hello, {name}!"


print(greet("Ada"))
```
:::::
::::: {.column width="38%"}
- `.listing` names the box
- `linenos` counts the lines
- `width` sets the column
:::::
::::::::

## A theorem and its proof

::: {.definition title="Prime"}
A number above 1 that only 1 and itself divide.
:::

::: {.theorem title="Euclid"}
There are infinitely many primes.
:::

::: {.proof}
Take any primes $p_1, \dots, p_n$. No $p_i$ divides $p_1 \cdots p_n + 1$, so another prime does.
:::

## The same theorem on deep green {tone=deep}

::: {.definition title="Prime"}
A number above 1 that only 1 and itself divide.
:::

::: {.theorem title="Euclid"}
There are infinitely many primes.
:::

::: {.proof}
Take any primes $p_1, \dots, p_n$. No $p_i$ divides $p_1 \cdots p_n + 1$, so another prime does.
:::
