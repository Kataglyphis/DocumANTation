"""The portfolio target builds the example, and a private deck without writing here."""

from __future__ import annotations

import os
import re
import shutil
from pathlib import Path

import pytest
from conftest import RunTarget

REPO_ROOT = Path(__file__).resolve().parents[1]
STYLE = REPO_ROOT / "md2pdfLib" / "portfolio" / "latex" / "brand-portfolio.sty"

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
