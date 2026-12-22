"""Tests for components.lua through real pandoc: the Markdown each component accepts."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from xml.sax.saxutils import unescape

import pytest

from md2pdfLib.presentation.pptx.components import MARKER_NAME

REPO_ROOT = Path(__file__).resolve().parents[1]
FILTER = REPO_ROOT / "md2pdfLib" / "presentation" / "pptx" / "components.lua"
SHOWCASE = REPO_ROOT / "data" / "deck" / "01-components.md"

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


def text(runs: list[dict]) -> str:
    return "".join(run["text"] for run in runs)


def test_an_item_has_a_head_a_tone_and_a_span():
    [spec] = specs(
        "::: {.cards columns=3}\n- [**Head**]{.dark span=2} Some *plain* text.\n- **B**\n- C\n:::\n"
    )
    first, second, third = spec["items"]
    assert (spec["kind"], spec["attrs"]) == ("cards", {"columns": "3"})
    assert (first["head"], first["tone"], first["span"]) == ("Head", "dark", "2")
    assert text(first["body"]) == "Some plain text."
    assert second["head"] == "B" and "tone" not in second
    assert "head" not in third and text(third["body"]) == "C"


def test_bold_code_and_quotes_survive_in_the_text():
    [spec] = specs('::: cards\n- **H** Run `make` **now**, "please".\n:::\n')
    runs = spec["items"][0]["body"]
    assert text(runs) == "Run make now, “please”."
    assert [r["text"] for r in runs if r.get("code")] == ["make"]
    assert [r["text"] for r in runs if r.get("bold")] == ["now"]


def test_markup_characters_reach_python_unchanged():
    [spec] = specs('::: cards\n- **R&D** a < b \\"c\\"\n:::\n')
    assert spec["items"][0]["head"] == "R&D"
    assert "a < b" in text(spec["items"][0]["body"])


def test_a_table_becomes_header_and_rows():
    [spec] = specs('::: {.chart unit=ms title="T"}\n| A | B |\n| --- | --- |\n| x | 1 |\n:::\n')
    assert (spec["header"], spec["rows"]) == (["A", "B"], [["x", "1"]])
    assert spec["attrs"] == {"unit": "ms", "title": "T"}


def test_a_row_keeps_its_children_and_leaves_no_marker_of_theirs():
    [spec] = specs(
        "::: row\n::: {.cards width=2}\n- **A**\n:::\n\n::: stats\n- **1** b\n:::\n:::\n"
    )
    assert [child["kind"] for child in spec["children"]] == ["cards", "stats"]
    assert spec["children"][0]["attrs"] == {"width": "2"}


def test_other_divs_pass_through():
    assert specs("::: notes\nSay this.\n:::\n") == []


@pytest.mark.parametrize(
    ("markdown", "message"),
    [
        ("::: cards\nNo list.\n:::\n", "::: cards: holds exactly one list"),
        ("::: cards\n- a\n\n  second paragraph\n:::\n", "an item is one paragraph"),
        ("::: chart\n- a\n:::\n", "::: chart: holds exactly one table"),
        ("::: row\nText.\n:::\n", "::: row: holds only components"),
    ],
)
def test_a_malformed_component_stops_the_build(markdown: str, message: str):
    result = run_filter(markdown)
    assert result.returncode != 0
    assert message in result.stderr


def test_the_showcase_uses_every_component():
    """It is the syntax reference, so a new kind must appear in it."""
    kinds: set[str] = set()
    for spec in specs(SHOWCASE.read_text("utf-8")):
        kinds |= {spec["kind"], *(child["kind"] for child in spec.get("children") or [])}
    assert kinds == {"cards", "stats", "flow", "chart", "table", "row", "source"}
