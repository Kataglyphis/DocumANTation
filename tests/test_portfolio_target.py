"""The portfolio target builds the example, and a private deck without writing here."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from conftest import RunTarget

REPO_ROOT = Path(__file__).resolve().parents[1]
MD2PDF = REPO_ROOT / "md2pdfLib"
STYLE = MD2PDF / "portfolio" / "latex" / "brand-portfolio.sty"
BUILD_SCRIPT = REPO_ROOT / "scripts" / "build_in_container.sh"
(FOLDERS,) = re.findall(r'^BRAND_TEXINPUTS="(.+)"$', BUILD_SCRIPT.read_text("utf-8"), re.MULTILINE)
TEXINPUTS = FOLDERS.replace("/md2pdfLib", str(MD2PDF))

pytestmark = pytest.mark.skipif(
    os.name == "nt" or shutil.which("bash") is None, reason="needs a POSIX bash"
)


def test_the_example_builds_from_this_repository(run_target: RunTarget):
    result = run_target("portfolio")
    assert result.returncode == 0, result.stderr
    args = result.stdout.splitlines()
    assert f"{REPO_ROOT}/data:/data" in args
    assert not any(arg.endswith((":/data/portfolio", ":/data/out")) for arg in args)
    assert "'portfolio.tex'" in args[-1]


def test_a_private_deck_keeps_its_output(tmp_path: Path, run_target: RunTarget):
    deck = tmp_path / "private"
    deck.mkdir()
    (deck / "mine.tex").touch()
    result = run_target("portfolio", PORTFOLIO_DIR=str(deck), PORTFOLIO_DOC="mine")
    assert result.returncode == 0, result.stderr
    args = result.stdout.splitlines()
    assert f"{deck}:/data/portfolio" in args
    assert f"{deck}/out:/data/out" in args
    assert "'mine.tex'" in args[-1]


def test_a_missing_deck_fails_before_the_container_starts(run_target: RunTarget):
    result = run_target("portfolio", PORTFOLIO_DOC="absent")
    assert result.returncode == 2
    assert "absent.tex" in result.stderr
    assert result.stdout == ""


def test_the_style_takes_every_colour_from_the_brand():
    style = STYLE.read_text("utf-8")
    assert r"\input{brand-colors.tex}" in style
    assert not re.findall(r"\\definecolor|\{HTML\}", style)


def test_the_theme_still_has_every_part_the_style_uses():
    """A name the theme renamed leaves its line off the page without an error."""
    parts = re.compile(r"\\slide@[A-Za-z@]+")
    folder = MD2PDF / "presentation" / "latex"
    theme = "".join(path.read_text("utf-8") for path in folder.glob("*.sty"))
    assert set(parts.findall(STYLE.read_text("utf-8"))) <= set(parts.findall(theme))


# Builds with LuaLaTeX --------------------------------------------------------------------------

needs_latex = pytest.mark.skipif(
    shutil.which("lualatex") is None, reason="needs LuaLaTeX (the image has it)"
)


def lualatex(source: Path, out: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            "lualatex",
            "-interaction=nonstopmode",
            "-halt-on-error",
            f"-output-directory={out}",
            source.name,
        ],
        cwd=source.parent,
        env={**os.environ, "TEXINPUTS": TEXINPUTS, "max_print_line": "1000"},
        capture_output=True,
        text=True,
        check=False,
    )


def typeset(source: Path, out: Path) -> str:
    """Run LuaLaTeX twice as the target does; the log must pass the strict check."""
    for _ in range(2):
        done = lualatex(source, out)
        assert done.returncode == 0, done.stdout[-2000:]
    log = out / f"{source.stem}.log"
    checker = [sys.executable, str(MD2PDF / "check_build_log.py"), str(log), "--format", "latex"]
    check = subprocess.run(checker, capture_output=True, text=True, check=False)
    assert check.returncode == 0, check.stdout + check.stderr
    return log.read_text("utf-8", errors="replace")


def deck(folder: Path, body: str) -> Path:
    source = folder / "deck.tex"
    source.write_text(
        r"\documentclass[aspectratio=169,t]{beamer}\usepackage{brand-portfolio}"
        rf"\begin{{document}}{body}\end{{document}}",
        encoding="utf-8",
    )
    return source


@needs_latex
def test_the_example_has_every_page_and_no_warning(tmp_path: Path):
    log = typeset(REPO_ROOT / "data" / "portfolio" / "portfolio.tex", tmp_path)
    assert "portfolio.pdf (5 pages" in log


# Tells the log how high a word stands on its page.
HEIGHT = r"\savepos\write-1{height=\the\lastypos}"


@needs_latex
@pytest.mark.parametrize("kind", ["itemize", "enumerate", "description"])
def test_a_list_starts_as_high_as_the_text_beside_it(tmp_path: Path, kind: str):
    """The list undid the skip at the top of its column and stood a line lower."""
    columns = (
        r"\begin{frame}{T}\begin{columns}[T,onlytextwidth]\column{0.4\textwidth}"
        rf"\begin{{{kind}}}\item {HEIGHT}Word\end{{{kind}}}"
        rf"\column{{0.4\textwidth}}{HEIGHT}Word\end{{columns}}\end{{frame}}"
    )
    log = typeset(deck(tmp_path, columns), tmp_path)
    in_list, beside = map(int, re.findall(r"(?m)^height=(\d+)$", log))
    assert in_list == pytest.approx(beside, abs=65536 / 2)


LONG = "A sentence that goes on and on until the edge of the page would cut it off, " * 2


@needs_latex
@pytest.mark.parametrize(
    ("body", "message"),
    [
        (rf"\kicker{{{LONG}}}\begin{{frame}}{{T}}Text\end{{frame}}", "kicker of slide 1"),
        (rf"\portfoliocover[{LONG}]{{S}}{{R}}{{M}}", "line above the name"),
        (rf"\portfoliocover{{S}}{{R}}{{{LONG}}}", "text at the foot of slide 1"),
        (rf"\portfoliocontact{{T}}{{{LONG}}}", "text at the foot of slide 1"),
    ],
    ids=["kicker", "cover", "role", "contact"],
)
def test_a_line_the_page_would_cut_off_stops_the_build(tmp_path: Path, body: str, message: str):
    done = lualatex(deck(tmp_path, body), tmp_path)
    assert done.returncode != 0
    assert f"The {message} is too long for its line" in done.stdout


@needs_latex
def test_a_table_rule_takes_the_width_that_booktabs_allows(tmp_path: Path):
    """The width was printed as text in the table."""
    start, end = r"\hbox{\begin{tabular}{@{}l@{}}", r"\end{tabular}}"
    ruled = r"\toprule[1pt]A\\\midrule[0.5pt]B\\\bottomrule[1pt]"
    boxes = rf"\setbox0={start}{ruled}{end}\setbox2={start}A\\B{end}"
    widths = r"\immediate\write-1{width=\the\wd0=\the\wd2}"
    log = typeset(deck(tmp_path, rf"\begin{{frame}}{{T}}{boxes}{widths}\end{{frame}}"), tmp_path)
    ((with_rules, plain),) = re.findall(r"(?m)^width=(.+)=(.+)$", log)
    assert with_rules == plain != "0.0pt"
