"""Tests for components.lua through real pandoc: the Markdown each component accepts."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from xml.sax.saxutils import unescape

import pytest
from pptx_deck import placeholder

from md2pdfLib.presentation.pptx.components import MARKER_NAME
from md2pdfLib.presentation.pptx.content import (
    Bullets,
    Heading,
    Image,
    Prose,
    Spec,
    parse_spec,
    plain,
)
from md2pdfLib.presentation.pptx.deck_info import take_attributes
from md2pdfLib.presentation.pptx.registry import COMPONENTS
from md2pdfLib.presentation.pptx.tones import TONES

REPO_ROOT = Path(__file__).resolve().parents[1]
FILTER = REPO_ROOT / "md2pdfLib" / "presentation" / "pptx" / "components.lua"
SHOWCASE = REPO_ROOT / "data" / "deck"

pytestmark = pytest.mark.skipif(
    shutil.which("pandoc") is None, reason="pandoc not on PATH (CI installs it; the image has it)"
)


def run_filter(markdown: str) -> subprocess.CompletedProcess[str]:
    """Pandoc's JSON of *markdown* after the filter."""
    return subprocess.run(
        ["pandoc", "--lua-filter", str(FILTER), "-f", "markdown", "-t", "json"],
        input=markdown,
        capture_output=True,
        text=True,
        check=False,
        encoding="utf-8",
    )


def specs(markdown: str) -> list[dict]:
    """The component specs the filter leaves in the document."""
    result = run_filter(markdown)
    assert result.returncode == 0, result.stderr
    blocks = [b["c"] for b in json.loads(result.stdout)["blocks"] if b["t"] == "RawBlock"]
    assert all(name == "openxml" and MARKER_NAME in xml for name, xml in blocks)
    found = [re.search(r'descr="([^"]*)"', xml) for _, xml in blocks]
    return [json.loads(unescape(m.group(1), {"&quot;": '"'})) for m in found if m]


def spec(markdown: str) -> Spec:
    """The one component of *markdown*, as a drawing function gets it."""
    [found] = specs(markdown)
    return parse_spec(found)


def slide_attributes(markdown: str) -> list[dict]:
    """What the filter hid in the headings, in the form deck_info.py reads."""
    result = run_filter(markdown)
    assert result.returncode == 0, result.stderr
    found = []
    for block in json.loads(result.stdout)["blocks"]:
        if block["t"] == "Header":
            raw = "".join(i["c"][1] for i in block["c"][2] if i["t"] == "RawInline")
            title = placeholder('type="title"', "").replace("</a:p>", f"{raw}</a:p>")
            text, attrs = take_attributes(title)
            assert raw not in text or not raw
            found.append(attrs)
    return found


# Lists


def test_an_item_has_a_head_marks_and_attributes():
    cards = spec(
        "::: {.cards columns=3}\n- [**Head**]{.dark span=2} Some *plain* text.\n- **B**\n- C\n:::\n"
    )
    first, second, third = cards.items(".dark", "span")
    assert (cards.kind, cards.marks, cards.attrs) == ("cards", (), {"columns": "3"})
    assert (plain(first.head), first.marks, first.attrs) == ("Head", ("dark",), {"span": "2"})
    assert plain(first.body) == "Some plain text."
    assert [run.text for run in first.body if run.italic] == ["plain"]
    assert plain(second.head) == "B" and second.marks == ()
    assert plain(third.head) == "" and third.text == "C"


def test_a_lead_keeps_its_head_inside_the_span():
    [lead] = spec("::: points\n- [**Head** and its text.]{.lead}\n:::\n").items(".lead")
    assert (plain(lead.head), plain(lead.body), lead.marks) == ("Head", "and its text.", ("lead",))


def test_styles_links_and_quotes_survive_in_the_text():
    [item] = spec(
        '::: cards\n- **H** Run `make` **now**, "please", ~~not~~ [here](https://a.b/?x=1&y).\n:::\n'
    ).items()
    runs = item.body
    assert plain(runs) == "Run make now, “please”, not here."
    assert [run.text for run in runs if run.code] == ["make"]
    assert [run.text for run in runs if run.bold] == ["now"]
    assert [run.text for run in runs if run.strike] == ["not"]
    assert [run.link for run in runs if run.link] == ["https://a.b/?x=1&y"]


def test_a_span_inside_a_text_keeps_its_own_marks():
    [item] = spec("::: wall\n- **AI** PyTorch, [with WebRTC]{.light size=2}\n:::\n").items(
        inner=(".light", "size")
    )
    marked = [run for run in item.runs if run.marks]
    assert [(run.text, run.marks, run.attrs) for run in marked] == [
        ("with WebRTC", ("light",), {"size": "2"})
    ]
    assert item.marks == ()


def test_markup_characters_reach_python_unchanged():
    [item] = spec('::: cards\n- **R&D** a < b \\"c\\" -- d\n:::\n').items()
    assert plain(item.head) == "R&D"
    assert item.text.startswith('R&D a < b "c"')


# Tables, pictures and text


def test_a_table_keeps_the_marks_of_its_cells():
    chart = spec(
        '::: {.chart unit=ms title="T"}\n| A | B |\n| --- | --- |\n| x | [1]{.key} |\n:::\n'
    )
    cells = chart.table(".key")
    assert cells.texts() == [["A", "B"], ["x", "1"]]
    assert cells.rows[0][1].marks == ("key",)
    assert chart.attrs == {"unit": "ms", "title": "T"}


def test_a_component_keeps_all_its_blocks_in_order():
    photo = spec(
        '::: {.photo .dark}\n![A *cat*](a%20b.png "T"){crop=none .left}\n\n'
        '- [cat]{box="0.4,0.2,0.3,0.3"}\n\n### Head\n\nSome text.\n:::\n'
    )
    assert photo.marks == ("dark",)
    image, boxes, heading, text = photo.blocks
    assert isinstance(image, Image)
    assert (image.path, image.alt, image.title) == ("a%20b.png", "A cat", "T")
    assert (image.marks, image.attrs) == (("left",), {"crop": "none"})
    assert isinstance(boxes, Bullets)
    assert boxes.items[0].attrs == {"box": "0.4,0.2,0.3,0.3"}
    assert isinstance(heading, Heading) and (heading.level, plain(heading.runs)) == (3, "Head")
    assert isinstance(text, Prose) and plain(photo.runs()) == "Some text."


def test_two_pictures_in_one_paragraph_are_two_blocks():
    photo = spec("::: photo\n![a](a.png) ![b](b.png)\n:::\n")
    assert [image.path for image in photo.all(Image)] == ["a.png", "b.png"]


def test_a_row_keeps_its_children_and_leaves_no_marker_of_theirs():
    row = spec("::: row\n::: {.cards width=2}\n- **A**\n:::\n\n::: stats\n- **1** b\n:::\n:::\n")
    cards, stats = row.all(Spec)
    assert (cards.kind, stats.kind) == ("cards", "stats")
    assert cards.number("width") == 2


# Slides


def test_a_headings_attributes_become_a_comment_that_says_the_same():
    markdown = (
        '# Part {tone=accent picture=a--b.jpg focus="0.5,0.4" line="It\'s <new> & \\"good\\"."}\n\n'
        "## Slide {tone=night layout=closing}\n\n## Plain\n"
    )
    assert slide_attributes(markdown) == [
        {
            "id": "part",
            "tone": "accent",
            "picture": "a--b.jpg",
            "focus": "0.5,0.4",
            "line": 'It\'s <new> & "good".',
        },
        {"id": "slide", "tone": "night", "layout": "closing"},
        {"id": "plain"},
    ]


@pytest.mark.parametrize(
    ("heading", "message"),
    [
        ("## A slide {tome=night}", "slide 'A slide': unknown attribute tome"),
        ("## A slide {.night}", "slide 'A slide': unknown class .night"),
        ("### Inside {tone=night}", "only a slide's own heading takes attributes, not tone"),
    ],
)
def test_what_no_slide_reads_stops_the_build(heading: str, message: str):
    result = run_filter(f"{heading}\n")
    assert result.returncode != 0
    assert message in result.stderr


def test_what_pandoc_itself_reads_passes():
    markdown = '## A {.unnumbered .incremental background-image="a.png"}\n\n### Inside\n'
    assert slide_attributes(markdown) == [{"id": "a"}, {}]


@pytest.mark.parametrize("notes", ["", "::: notes\nSay this.\n:::\n\n"])
@pytest.mark.parametrize("after", ["", "## Next\n\n- a\n", "# Another section\n", "---\n\nText\n"])
def test_a_source_alone_under_a_section_stops_the_build(notes: str, after: str):
    """Pandoc would give it a slide of its own; the beamer slides stop with the same words."""
    result = run_filter(f"# The part\n\n{notes}::: source\nSource: x\n:::\n\n{after}")
    assert result.returncode != 0
    assert "section 'The part': ::: source belongs on a slide" in result.stderr


@pytest.mark.parametrize(
    "markdown",
    [
        "# Part\n\n::: notes\nSay this.\n:::\n",
        "# Part\n\n## Slide\n\n::: source\nx\n:::\n",
        "# Part\n\n---\n\n::: source\nx\n:::\n",
        "# Part\n\nText of a slide without a title\n\n::: source\nx\n:::\n",
    ],
)
def test_a_source_on_a_slide_and_the_notes_of_a_section_pass(markdown: str):
    assert run_filter(markdown).returncode == 0


# What is refused


def test_other_divs_pass_through():
    assert specs("::: notes\nSay this.\n:::\n") == []


@pytest.mark.parametrize(
    ("markdown", "message"),
    [
        ("::: cards\n- a\n\n  second paragraph\n:::\n", "::: cards: an item is one paragraph"),
        ("::: row\n::: pie\na\n:::\n:::\n", "::: row: holds an unknown component"),
        ("::: points\n> quoted\n:::\n", "::: points: cannot hold a BlockQuote"),
        ("::: points\n- a^[note]\n:::\n", "a footnote has no place on a slide"),
        (
            "::: table\n| A |\n| - |\n| 1 |\n\n: A caption\n:::\n",
            "::: table: a table has no caption here; use title= on a chart, or ::: source",
        ),
        ("## A\n\n![x](a.png){film=a.mp4}\n", "film= needs a ::: photo around the picture"),
    ],
)
def test_a_malformed_component_stops_the_build(markdown: str, message: str):
    result = run_filter(markdown)
    assert result.returncode != 0
    assert message in result.stderr


# The showcase


def _kinds(spec: Spec) -> set[str]:
    return {spec.kind}.union(*map(_kinds, spec.all(Spec)))


def test_the_showcase_uses_every_component():
    """It is the syntax reference, so a component with a drawing must appear in it."""
    text = "\n\n".join(path.read_text("utf-8") for path in sorted(SHOWCASE.glob("*.md")))
    shown = set().union(*(_kinds(parse_spec(found)) for found in specs(text)))
    modules = {kind: target.split(":")[0] for kind, target in COMPONENTS.items()}
    assert shown == {
        kind for kind, name in modules.items() if (FILTER.parent / f"{name}.py").is_file()
    }


def test_the_showcase_uses_every_tone():
    text = "\n\n".join(path.read_text("utf-8") for path in sorted(SHOWCASE.glob("*.md")))
    tones = {attrs.get("tone", "white") for attrs in slide_attributes(text)}
    assert tones == set(TONES)
