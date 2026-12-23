"""Tests for slides.lua through real pandoc: the attributes a beamer slide takes in Markdown."""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest

from md2pdfLib.presentation.pptx.fit_titles import SHORT_TITLE
from md2pdfLib.presentation.pptx.tones import TONES

REPO_ROOT = Path(__file__).resolve().parents[1]
FILTER = REPO_ROOT / "md2pdfLib" / "presentation" / "latex" / "slides.lua"
TEMPLATE = REPO_ROOT / "md2pdfLib" / "presentation" / "pandoc" / "beamer-template.tex"
PHOTO = "data/presentation/images/title-background.jpg"

pytestmark = pytest.mark.skipif(
    shutil.which("pandoc") is None, reason="pandoc not on PATH (CI installs it; the image has it)"
)


def convert(markdown: str, *extra: str) -> subprocess.CompletedProcess[str]:
    """Pandoc over *markdown* as the beamer preset runs it, from the repository's root."""
    return subprocess.run(
        [
            *("pandoc", "-f", "markdown", "-t", "beamer", "--slide-level=2"),
            *("--template", str(TEMPLATE), "--lua-filter", str(FILTER), *extra),
        ],
        input=markdown,
        capture_output=True,
        text=True,
        check=False,
        encoding="utf-8",
        cwd=REPO_ROOT,
    )


def render(markdown: str, *extra: str) -> str:
    """The LaTeX of *markdown*."""
    result = convert(markdown, *extra)
    assert result.returncode == 0, result.stderr
    return result.stdout


def refusal(markdown: str) -> str:
    """The message with which the filter stops."""
    result = convert(markdown)
    assert result.returncode != 0
    assert "slides.lua: " in result.stderr
    return result.stderr


# Slides


@pytest.mark.parametrize("tone", TONES)
def test_a_slide_takes_every_tone_powerpoint_knows(tone: str):
    out = render(f"## Title {{tone={tone}}}\n\nText\n")
    assert f"\\begin{{frame}}[tone={tone}]{{Title}}" in out


def test_a_slide_without_attributes_stays_plain():
    assert "\\begin{frame}{Title}" in render("## Title\n\nText\n")


def test_a_closing_slide_is_dark_and_wraps_its_links():
    out = render("## Links {layout=closing}\n\n- [A](https://a.example)\n\n## Next\n\nText\n")
    assert "tone=night,closing]{Links}" in out
    first, last = out.index("\\begin{closinglinks}"), out.index("\\end{closinglinks}")
    assert first < out.index("https://a.example") < last < out.index("{Next}")


@pytest.mark.parametrize(
    ("markdown", "message"),
    [
        ("## T {tone=pink}\n", "tone=pink is unknown; use accent, deep, night, soft, white"),
        ("## T {colour=night}\n", "unknown attribute colour; a slide takes layout, tone"),
        ("## T {layout=wide}\n", "layout=wide is unknown"),
        ("## T {layout=closing tone=white}\n", "layout=closing needs tone=night or tone=deep"),
        ("# T {tone=white}\n", "a section slide is accent, deep, night, not white"),
        ("# T {figure=ring}\n", "figure= is a PowerPoint drawing; use picture="),
        ("# T {picture=none.png}\n", 'no picture "none.png" beside the slides'),
        ("# T {picture=}\n", 'no picture ""'),
        ("# T\n\n::: source\nx\n:::\n", "::: source belongs on a slide"),
        ("## T {shrink=10}\n", 'options of beamer as frameoptions="shrink=..."'),
        (f"# T {{picture={PHOTO} focus=2,0}}\n", 'focus="2,0" needs 2 shares from 0 to 1'),
    ],
)
def test_a_mistake_stops_the_build_and_names_the_slide(markdown: str, message: str):
    error = refusal(markdown)
    assert message in error
    assert "'T'" in error


# Sections


def test_a_section_carries_its_tone_picture_and_line():
    out = render(
        f'# One\n\n# Two {{tone=night picture={PHOTO} focus="0.5,0.3" line="50 % & up"}}\n'
    )
    (style,) = [line for line in out.splitlines() if line.startswith("\\sectionstyle")]
    assert style.startswith("\\sectionstyle{2}{")
    for part in ("tone={night}", f"{PHOTO}}}", "focus={0.5,0.3}", "line={50 \\% \\& up}"):
        assert part in style


def test_an_unnumbered_section_counts_as_in_powerpoint():
    """Beamer drops the slide of an unnumbered section, and its attributes with it."""
    out = render("# Before {.unnumbered tone=deep}\n\n# One {tone=night}\n")
    assert "\\sectionstyle{1}{tone={deep}}" in out
    assert "\\sectionstyle{2}{tone={night}}" in out
    assert "\\section*" not in out


def test_the_notes_of_a_section_stay_on_its_slide():
    out = render("# One\n\n::: notes\nIt costs $5.\n:::\n\n## S\n\nText\n")
    assert "\\sectionstyle{1}{note={It costs \\$5.}}" in out
    assert out.count("\\begin{frame}") == 1


def test_a_deck_without_sections_has_no_contents_slide():
    toc = ("--toc",)
    assert "\\contentsslide" not in render("## S\n\nText\n", *toc)
    assert "\\contentsslide" in render("# One\n\n## S\n\nText\n", *toc)


def test_a_picture_beside_the_slides_wins(tmp_path: Path):
    """A deck in another folder names its pictures as the PowerPoint build does."""
    deck = tmp_path / "deck.md"
    deck.write_text("# One {picture=own.png}\n", encoding="utf-8")
    (tmp_path / "own.png").write_bytes(b"")
    result = convert("", str(deck))
    assert result.returncode == 0, result.stderr
    assert (tmp_path / "own.png").as_posix() in result.stdout


# Cover


def test_the_cover_comes_from_the_metadata():
    out = render(
        f'---\ntitle: T\ncover: {PHOTO}\ncover-focus: "0.5,0.4"\ncover-box: "0.1,0.2,0.3,0.4"\n'
        "cover-tag: eye 98%\ncover-text: right\n---\n"
    )
    (cover,) = [line for line in out.splitlines() if line.startswith("\\cover")]
    for part in ("focus={0.5,0.4}", "box={0.1,0.2,0.3,0.4}", "tag={eye 98\\%}", "text={right}"):
        assert part in cover
    assert out.index("\\cover{") < out.index("\\begin{document}") < out.index("\\titleslide")


def test_a_deck_without_a_cover_has_a_title_slide():
    out = render("---\ntitle: T\n---\n")
    assert "\\cover{" not in out
    assert "\\titleslide" in out


def test_an_empty_cover_is_no_cover():
    assert "\\cover{" not in render("---\ntitle: T\ncover: ''\n---\n")


def test_a_cover_text_on_no_side_is_refused():
    assert "use left or right" in refusal(f"---\ncover: {PHOTO}\ncover-text: top\n---\n")


# Blocks


def test_a_source_stands_at_the_foot_with_its_link():
    out = render("## T\n\n::: source\nBoard log, [run 7](https://a.example)\n:::\n")
    assert "\\slidesource{Board log, \\href{https://a.example}{\\slidelink{run 7}}}" in out


def test_an_address_as_its_own_link_stays_breakable():
    assert "\\url{https://a.example}" in render("## T\n\n<https://a.example>\n")


def test_a_heading_on_a_slide_is_a_bold_line():
    out = render("## T\n\n### First\n\nText\n\n### Second\n\nText\n")
    assert "\\begin{block}" not in out
    first, second = (line for line in out.splitlines() if "\\slidehead{" in line)
    assert "\\slideheadgap" not in first
    assert "\\slideheadgap" in second


def test_code_without_a_language_gets_the_code_box():
    assert "\\begin{Highlighting}" in render("## T\n\n```\nplain\n```\n")


def test_a_table_shares_its_width_by_its_longest_cells():
    out = render(
        "## T\n\n| A | B |\n|---|---|\n| a | A cell of thirty-two characters |\n| b | c |\n"
    )
    widths = out.split("\\real{")[1:3]
    first, second = (float(width.split("}")[0]) for width in widths)
    assert first == pytest.approx(8 / 40, abs=0.01)
    assert second == pytest.approx(32 / 40, abs=0.01)
    assert "\\slidetablehead{A}" in out
    assert out.count("\\slidehairline") == 1


def test_asked_for_widths_stay():
    """Long dashes under one column are the only way to size it in Markdown."""
    out = render(f"## T\n\n| A | B |\n|---|---------|\n| a | {'b' * 90} |\n")
    assert "\\real{0.25" in out


# Fitting


def look(markdown: str) -> dict[str, float]:
    """What the filter shrinks on the only slide of *markdown*."""
    found = re.findall(r"\\slidelook\{(.*?)\}", render(markdown))
    assert len(found) <= 1
    return {
        key: float(value) for key, value in re.findall(r"(\w+)=([\d.]+)", found[0] if found else "")
    }


def code(lines: int) -> str:
    """A listing of *lines* lines."""
    return "```python\n" + "x = 1\n" * lines + "```\n"


def columns(left: str, right: str) -> str:
    """Two columns side by side."""
    return f"::::: columns\n::: column\n{left}\n:::\n::: column\n{right}\n:::\n:::::\n"


@pytest.mark.parametrize(("lines", "size"), [(4, 14), (16, 12), (40, 8)])
def test_code_shrinks_until_it_fits(lines: int, size: int):
    assert look(f"## T\n\n{code(lines)}")["code"] == size


@pytest.mark.parametrize(
    "markdown",
    [
        columns(code(18), "Text"),
        "- One\n\n" + "".join(f"    {line}\n" for line in code(18).splitlines()),
        f"::: note\n{code(18)}:::\n",
        f'::: {{.tab-set}}\n::: {{.tab title="A"}}\n{code(18)}:::\n:::\n',
        "Text\n\n" * 3 + code(14),
    ],
    ids=["column", "list", "panel", "tab", "text"],
)
def test_code_inside_or_beside_other_blocks_shrinks_too(markdown: str):
    assert 8 <= look(f"## T\n\n{markdown}")["code"] < 12


def test_two_slides_do_not_share_their_code_size():
    out = render(f"## A\n\n{code(40)}\n## B\n\n{code(2)}")
    assert out.index("{A}") < out.index("code=8") < out.index("{B}") < out.index("code=14")


def test_a_picture_leaves_room_for_the_text_around_it():
    figure = f"![A caption]({PHOTO})\n\n"
    assert "picture" not in look(f"## T\n\n{figure}")
    assert look(f"## T\n\nText\n\n{figure}- Point\n")["picture"] < 0.5


def test_text_shrinks_last_and_not_below_eleven():
    assert look("## T\n\n" + "- Point\n" * 8) == {}
    assert look("## T\n\n" + "- Point\n" * 12)["text"] < 18
    assert look("## T\n\n" + "- Point\n" * 60)["text"] == 11


def test_a_slide_that_flows_on_keeps_its_size():
    points = "- Point\n" * 60
    assert look(f"## T {{.allowframebreaks}}\n\n{points}") == {}
    assert look(f"## T {{layout=closing}}\n\n{points}") == {}


def test_a_title_starts_smaller_at_the_same_length_as_in_powerpoint():
    assert look(f"## {'t' * SHORT_TITLE}\n\nText\n") == {}
    assert look(f"## {'t' * (SHORT_TITLE + 1)}\n\nText\n") == {"title": 30}
