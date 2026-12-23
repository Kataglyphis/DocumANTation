"""Small beamer decks through LuaLaTeX, as strict builds. Only the pandoc_all image can run them."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pytest

from md2pdfLib.pandoc_builder import build_pandoc_cmd
from md2pdfLib.presentation.pptx.tones import TONES
from md2pdfLib.presets import demo

REPO_ROOT = Path(__file__).resolve().parents[1]
MD2PDF = REPO_ROOT / "md2pdfLib"
PHOTO = "data/presentation/images/title-background.jpg"
TEXINPUTS = "".join(
    f"{MD2PDF / folder}:" for folder in ("style", "common/latex", "presentation/latex")
)

pytestmark = pytest.mark.skipif(
    shutil.which("pandoc") is None or shutil.which("lualatex") is None,
    reason="needs pandoc and LuaLaTeX (the image has both)",
)

# Tells the log which background the slide has.
TONE = r"""
```{=latex}
\convertcolorspec{named}{slideBackground}{HTML}{\slidevalue}\typeout{tone=\slidevalue}
```
"""


@dataclass(frozen=True)
class Built:
    """What a build left: pandoc's answer and the checked log."""

    pandoc: subprocess.CompletedProcess[str]
    check: subprocess.CompletedProcess[str]
    log: str

    @property
    def pages(self) -> int:
        """How many pages the PDF has."""
        return int(re.findall(r"Output written on \S+ \((\d+) pages?", self.log)[-1])


Build = Callable[..., Built]


@pytest.fixture
def build(tmp_path: Path) -> Build:
    """Build Markdown with the demo preset; *header* is LaTeX for the preamble."""

    def run(markdown: str, header: str = "") -> Built:
        (tmp_path / "deck.md").write_text(markdown, encoding="utf-8")
        (tmp_path / "header.tex").write_text(header, encoding="utf-8")
        config = demo()
        config.log_file = str(tmp_path / "log.json")
        config.include_in_header = str(tmp_path / "header.tex")
        command = build_pandoc_cmd(config, [str(tmp_path / "deck.md")], str(tmp_path / "deck.pdf"))
        options = {"cwd": REPO_ROOT, "capture_output": True, "text": True, "check": False}
        pandoc = subprocess.run(command, env={**os.environ, "TEXINPUTS": TEXINPUTS}, **options)
        checker = [sys.executable, str(MD2PDF / "check_build_log.py"), config.log_file]
        check = subprocess.run([*checker, "--format", "pandoc-json"], **options)
        # Pandoc writes no log when LaTeX stops.
        log = Path(config.log_file)
        log = log.read_text("utf-8").replace("\\n", "\n") if log.is_file() else ""
        return Built(pandoc, check, log)

    return run


@pytest.fixture
def strict(build: Build) -> Build:
    """A build that must leave a PDF and no warning."""

    def run(markdown: str, header: str = "") -> Built:
        built = build(markdown, header)
        assert built.pandoc.returncode == 0, built.pandoc.stderr
        assert built.check.returncode == 0, built.check.stderr
        return built

    return run


def code(lines: int) -> str:
    """A listing of *lines* lines."""
    return "```python\n" + "x = 1\n" * lines + "```\n"


def test_a_deck_of_nothing_but_a_table_builds(strict: Build):
    """Tables only worked in a deck that also strikes text out, which loads another package."""
    table = "| A | B |\n|---|---|\n" + "| a | b |\n" * 3
    built = strict(f"## Table\n\n{table}\n## Captioned\n\n{table}\n: Caption\n")
    assert built.pages == 3


def test_a_deck_has_its_cover_contents_sections_and_contacts(strict: Build):
    markdown = (
        f'# One {{line="A sentence."}}\n\n::: notes\nSay $5.\n:::\n\n## S\n\n- a\n\n'
        f"# Two {{picture={PHOTO}}}\n\n## T\n\nText\n"
    )
    built = strict(markdown, "\\contact{Web}{a.example}{https://a.example}\n")
    # Title, contents, two sections, two slides, contacts.
    assert built.pages == 7


def test_a_slide_without_a_tone_is_white_after_a_dark_one(strict: Build):
    built = strict(f"## Dark {{tone=night}}\n\nText\n{TONE}\n## Plain\n\nText\n{TONE}")
    assert re.findall(r"tone=(\w{6})", built.log)[-2:] == [
        TONES["night"].background,
        TONES["white"].background,
    ]


def test_the_title_of_a_listing_does_not_reach_the_next_slide(strict: Build):
    """Beamer keeps what a frame defines globally, so only the end of a frame can clear it."""
    peek = "\n```{=latex}\n\\typeout{title=[\\csname slide@codetitle\\endcsname]}\n```\n"
    built = strict(f'## A\n\n``` {{title="a.txt"}}\nx\n```\n\n## B\n\nText\n{peek}')
    assert "title=[]" in built.log


def in_column(text: str) -> str:
    """*text* beside another column."""
    return f"::::: columns\n::: column\n{text}:::\n::: column\nText\n:::\n:::::\n"


def in_list(text: str) -> str:
    """*text* as part of a bullet."""
    return "- One\n\n" + "".join(f"    {row}\n" for row in text.splitlines())


def in_tabs(text: str) -> str:
    """*text* as two tabs."""
    return "::: tab-set\n" + f'::: {{.tab title="A"}}\n{text}:::\n' * 2 + ":::\n"


FIGURE = f"![A caption]({PHOTO})\n\n"
# Each entry becomes one slide per number, so that some of them end close to the foot.
FULL: dict[str, tuple[Callable[[int], str], range]] = {
    "code": (code, range(8, 25, 2)),
    "code in a column": (lambda n: in_column(code(n)), range(8, 23, 2)),
    "code in a list": (lambda n: in_list(code(n)), range(8, 21, 2)),
    "code in tabs": (lambda n: in_tabs(code(n)), range(2, 9)),
    "pictures": (lambda n: "Text\n\n" + FIGURE + "- Point\n" * n, range(6)),
    "lists": (lambda n: "- Point\n" * n, range(6, 14)),
    "tables": (lambda n: "| A | B |\n|---|---|\n" + "| a | b |\n" * n, range(4, 10)),
    "other lists": (
        lambda n: "Term\n: Text\n\n- [x] Done\n\n(1) One\n(2) Two\n\n> Quote\n\n" + "Text\n\n" * n,
        range(1, 6),
    ),
}


@pytest.mark.parametrize("kind", FULL)
def test_a_full_slide_shrinks_until_it_fits(kind: str, strict: Build):
    """The filter estimates the heights; LaTeX says whether it was right."""
    slide, counts = FULL[kind]
    note = "\n::: notes\nIt costs $5.\n:::\n\n"
    strict("".join(f"## A title\n\n{slide(count)}{note}" for count in counts))


def test_speaker_notes_print_what_was_written(strict: Build):
    """A lone $ in a note ended the build."""
    markdown = "## S\n\nText\n\n::: notes\nIt costs $5.\n:::\n"
    assert strict(markdown, "\\setbeameroption{show notes}\n").pages == 3


@pytest.mark.parametrize(
    ("markdown", "message"),
    [
        ("## Long list\n\n" + "- Point\n" * 60, r'Slide 2 "Long list" is \d+ points too full'),
        (f"## Long code\n\n{code(60)}", r'Slide 2 "Long code" is \d+ points too full'),
        (f"## S\n\nText\n\n::: source\n{'word ' * 90}\n:::\n", 'source of slide 2 "S"'),
        (f"## S {'word ' * 30}\n\nText\n", 'The slide title "S word'),
        (f"# S {'word ' * 30}\n\n## T\n\nText\n", '"S word'),
    ],
    ids=["list", "code", "source", "title", "section"],
)
def test_what_cannot_fit_stops_the_build_by_name(markdown: str, message: str, build: Build):
    built = build(markdown)
    assert built.pandoc.returncode != 0
    error = re.sub(r"\s+", " ", built.pandoc.stderr)
    assert re.search(message, error), error
