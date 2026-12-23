"""Tests for brand-divs.lua through real pandoc: its contract is what pandoc does with it."""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
FILTER = REPO_ROOT / "md2pdfLib" / "common" / "filters" / "brand-divs.lua"

pytestmark = pytest.mark.skipif(
    shutil.which("pandoc") is None, reason="pandoc not on PATH (CI installs it; the image has it)"
)


def render(markdown: str, to: str = "latex") -> str:
    """Run the filter over *markdown* and return pandoc's output."""
    result = subprocess.run(
        ["pandoc", "--lua-filter", str(FILTER), "-t", to, "-f", "markdown"],
        input=markdown,
        capture_output=True,
        text=True,
        check=True,
        encoding="utf-8",
    )
    return result.stdout


# Admonitions


def test_a_titled_admonition_becomes_its_environment_with_the_title():
    out = render('::: {.note title="Watch out"}\nBody text.\n:::\n')
    assert "\\begin{note}{Watch out}" in out
    assert "Body text." in out
    assert "\\end{note}" in out


def test_an_untitled_admonition_takes_no_title_argument():
    """\\begin{note}{} would render an empty title bar."""
    out = render("::: {.note}\nBody text.\n:::\n")
    assert "\\begin{note}" in out
    assert "\\begin{note}{" not in out


def test_a_title_with_latex_specials_is_escaped():
    """An unescaped & or _ in a title is a LaTeX error, not a typo."""
    out = render('::: {.warning title="A & B_C #1"}\nx\n:::\n')
    assert "\\&" in out and "\\_" in out and "\\#" in out


@pytest.mark.parametrize("cls", ["note", "warning", "tip", "important", "theorem", "proof"])
def test_every_documented_admonition_class_maps_to_an_environment(cls: str):
    out = render(f"::: {{.{cls}}}\nx\n:::\n")
    assert f"\\begin{{{cls}}}" in out


def test_html_output_leaves_the_div_for_sphinx_to_style():
    """The website renders these itself; raw LaTeX there would be printed text."""
    out = render('::: {.note title="T"}\nBody.\n:::\n', to="html")
    assert "\\begin{note}" not in out
    assert "note" in out


# Tab sets: every tab must survive


TAB_SET = """::: {.tab-set}

::: {.tab title="Rust"}
RUSTBODYMARKER
:::

::: {.tab title="C++"}
CPPBODYMARKER
:::

::: {.tab title="GLSL"}
GLSLBODYMARKER
:::

:::
"""


def test_a_tab_set_renders_every_tab_body_not_just_the_first():
    """Print has no interactive tabs, so every tab body must render, not only the first."""
    # No underscore in the markers: LaTeX escapes _ to \_, so they would never match.
    out = render(TAB_SET)
    for marker in ("RUSTBODYMARKER", "CPPBODYMARKER", "GLSLBODYMARKER"):
        assert marker in out, f"{marker} was dropped from the output"


def test_a_tab_set_labels_every_tab_it_renders():
    out = render(TAB_SET)
    for title in ("Rust", "C++", "GLSL"):
        assert title in out


def test_a_tab_set_never_advertises_a_tab_whose_body_is_missing():
    """Labels and bodies must come in pairs -- that is the whole bug."""
    out = render(TAB_SET)
    labelled = [t for t in ("Rust", "C++", "GLSL") if t in out]
    bodied = [
        t
        for t, m in (
            ("Rust", "RUSTBODYMARKER"),
            ("C++", "CPPBODYMARKER"),
            ("GLSL", "GLSLBODYMARKER"),
        )
        if m in out
    ]
    assert labelled == bodied


def test_an_empty_tab_set_is_left_alone():
    out = render("::: {.tab-set}\nnothing here\n:::\n")
    assert "nothing here" in out


# Code blocks


def test_a_titled_listing_gets_a_titled_box():
    out = render('```rust {.listing title="src/main.rs"}\nfn main() {}\n```\n')
    assert "tcolorbox" in out
    assert "src/main.rs" in out
    # The body is syntax-highlighted, so it arrives split across token macros.
    assert "main()" in out


def test_a_plain_code_block_is_left_to_the_normal_highlighter():
    """Only .listing blocks get a box; everything else keeps Shaded/Highlighting."""
    out = render("```rust\nfn main() {}\n```\n")
    assert "tcolorbox" not in out


def test_a_listing_title_with_specials_is_escaped():
    out = render('```c {.listing title="a_b & c"}\nx\n```\n')
    assert "\\_" in out and "\\&" in out


# Spans


def test_a_gls_span_becomes_a_glossary_reference():
    out = render("The [GPU]{.gls} is fast.\n")
    assert "\\gls{gpu}" in out


def test_a_nomen_span_registers_a_nomenclature_entry():
    out = render('[BRDF]{.nomen def="Bidirectional reflectance"} matters.\n')
    assert "\\nomenclature{BRDF}{Bidirectional reflectance}" in out


# Speaker notes


def test_speaker_notes_are_stripped_from_the_book():
    """A \\note outside beamer is an undefined command."""
    out = render("::: {.notes}\nSay this out loud.\n:::\n")
    assert "Say this out loud." not in out
    assert "\\note{" not in out


def test_speaker_notes_survive_into_beamer():
    out = render("::: {.notes}\nSay this out loud.\n:::\n", to="beamer")
    assert "\\note{" in out
    assert "Say this out loud" in out


# Format detection


def test_beamer_and_book_take_different_column_syntax():
    """The precedence bug made the beamer/latex split accidental; pin it."""
    columns = "::: {.columns}\n\n::: {.column}\nLEFT\n:::\n\n::: {.column}\nRIGHT\n:::\n\n:::\n"
    book = render(columns)
    slides = render(columns, to="beamer")

    assert "minipage" in book and "\\column{" not in book
    assert "\\begin{columns}" in slides and "minipage" not in slides
    for out in (book, slides):
        assert "LEFT" in out and "RIGHT" in out


def test_the_filter_emits_no_raw_latex_into_html():
    """Every handler must check the format; one that forgets shows LaTeX to readers."""
    source = (
        '::: {.note title="T"}\nx\n:::\n\n'
        "::: {.columns}\n\n::: {.column}\ny\n:::\n\n:::\n\n"
        'The [GPU]{.gls} and [BRDF]{.nomen def="d"}.\n\n'
        '```rust {.listing title="f.rs"}\nz\n```\n'
    )
    out = render(source, to="html")
    for leak in ("\\begin{", "\\gls{", "\\nomenclature{", "tcolorbox", "minipage"):
        assert leak not in out, f"{leak} leaked into HTML output"


# Slides


def slide(markdown: str) -> str:
    """The LaTeX of *markdown* on a beamer slide."""
    return render(f"## T\n\n{markdown}", to="beamer")


@pytest.mark.parametrize(
    ("cls", "env", "title"),
    [
        ("note", "block", "Note"),
        ("important", "alertblock", "Important"),
        ("warning", "alertblock", "Warning"),
        ("tip", "exampleblock", "Tip"),
        ("example", "exampleblock", "Example"),
        ("block", "block", ""),
        ("alertblock", "alertblock", ""),
        ("examples", "exampleblock", ""),
    ],
)
def test_a_slide_uses_one_of_beamers_three_blocks(cls: str, env: str, title: str):
    """Beamer knows no warning, and its note is a speaker note that never shows on the slide."""
    out = slide(f"::: {{.{cls}}}\nx\n:::\n")
    assert f"\\begin{{{env}}}{{{title}}}" in out
    assert f"\\end{{{env}}}" in out


def test_a_theorem_on_a_slide_keeps_its_title():
    assert "\\begin{theorem}[{Euclid}]" in slide('::: {.theorem title="Euclid"}\nx\n:::\n')


SPECIAL = r"$5 \\ ~ ^ ] & % # _ {x}"
PRINTED = r"\$5 \textbackslash{} \textasciitilde{} \^{} {]} \& \% \# \_ \{x\}"


@pytest.mark.parametrize(
    "markdown",
    [
        f'::: {{.note title="{SPECIAL}"}}\nx\n:::\n',
        f'::: {{.theorem title="{SPECIAL}"}}\nx\n:::\n',
        f'```python {{.listing title="{SPECIAL}"}}\nx\n```\n',
        "::: notes\n\\$5 \\\\ \\~ \\^ \\] & % \\# \\_ {x}\n:::\n",
    ],
    ids=["panel", "theorem", "listing", "notes"],
)
def test_a_title_and_a_note_print_every_character(markdown: str):
    """A lone $ in one of them ended the build."""
    assert PRINTED in slide(markdown)


def test_a_title_may_hold_a_formula():
    out = slide('::: {.note title="For $n > 1$ it costs $5 or $6"}\nx\n:::\n')
    assert "\\begin{block}{For \\(n > 1\\) it costs \\$5 or \\$6}" in out


def test_the_end_mark_of_a_proof_stands_in_its_last_line():
    assert "x\\qedhere" in slide("::: {.proof}\nx\n:::\n")


COLUMNS = ":::: {{.columns}}\n::: {{.column{}}}\nL\n:::\n::: {{.column{}}}\nR\n:::\n::::\n"


def test_columns_on_a_slide_take_their_width():
    out = slide(COLUMNS.format(' width="58%"', " width=0.38"))
    assert "\\column{0.580\\textwidth}" in out
    assert "\\column{0.380\\textwidth}" in out


@pytest.mark.parametrize(
    ("widths", "left", "right"),
    [
        ((' width="58%"', ' width="42%"'), 0.557, 0.403),
        ((' width="70%"', ""), 0.569, 0.391),
        ((' width="30%"', ' width="40%"'), 0.300, 0.400),
    ],
    ids=["full", "one", "small"],
)
def test_columns_always_leave_a_gap(widths: tuple[str, str], left: float, right: float):
    """Bullets stood on the border of the code box beside them when the widths made up 100%."""
    out = slide(COLUMNS.format(*widths))
    assert re.findall(r"\\column\{([\d.]+)", out) == [f"{left:.3f}", f"{right:.3f}"]


def test_columns_without_a_width_share_the_slide():
    assert slide(COLUMNS.format("", "")).count("\\column{0.480\\textwidth}") == 2


def test_a_listing_on_a_slide_puts_its_name_into_the_one_code_box():
    out = slide('```python {.listing title="a_b.py" linenos=true}\nx = 1\n```\n')
    assert "\\slidelisting{a\\_b.py}" in out
    assert "numbers=left" in out
    assert "tcolorbox" not in out


def test_tabs_on_a_slide_become_named_listings():
    out = slide('::: {.tab-set}\n::: {.tab title="Rust"}\n```rust\nfn main() {}\n```\n:::\n:::\n')
    assert "\\slidelisting{Rust}" in out
    assert "main()" in out


def test_a_glossary_word_on_a_slide_is_plain_text():
    """Slides load no glossary, so \\gls would be an undefined command there."""
    out = slide("[GPU]{.gls} and [BRDF]{.nomen def=x}\n")
    assert "GPU" in out and "BRDF" in out
    assert "\\gls" not in out and "\\nomenclature" not in out
