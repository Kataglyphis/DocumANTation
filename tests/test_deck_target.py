"""The deck target builds the showcase, and another repository's deck without writing here."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

import pytest
from conftest import RunTarget

REPO_ROOT = Path(__file__).resolve().parents[1]

pytestmark = pytest.mark.skipif(
    os.name == "nt" or shutil.which("bash") is None, reason="needs a POSIX bash"
)


@pytest.fixture
def own_deck(tmp_path: Path) -> Path:
    """A deck directory as another repository holds it."""
    deck = tmp_path / "slides"
    deck.mkdir()
    (deck / "deck.yml").write_text("title: Mine\n", encoding="utf-8")
    return deck


def test_the_showcase_builds_from_this_repository(run_target: RunTarget):
    result = run_target("deck")
    assert result.returncode == 0, result.stderr
    args = result.stdout.splitlines()
    assert f"{REPO_ROOT}/data:/data" in args
    assert not any(arg.endswith((":/data/deck", ":/data/out")) for arg in args)
    assert "build.py deck deck.pptx" in args[-1]


def test_another_repositorys_deck_keeps_its_output(own_deck: Path, run_target: RunTarget):
    result = run_target("deck", DECK_DIR=str(own_deck), DECK_NAME="mine")
    assert result.returncode == 0, result.stderr
    args = result.stdout.splitlines()
    assert f"{own_deck}:/data/deck" in args
    assert f"{own_deck}/out:/data/out" in args
    assert "build.py deck mine.pptx" in args[-1]
    assert "make_reference.py /data/out/reference.pptx /data/deck/deck.yml" in args[-1]
    assert (own_deck / "out" / ".gitignore").read_text("utf-8") == "*\n"


def test_a_strict_deck_checks_its_log_and_its_brand(own_deck: Path, run_target: RunTarget):
    result = run_target("deck", DECK_DIR=str(own_deck), DECK_NAME="mine", STRICT_WARNINGS="1")
    command = result.stdout.splitlines()[-1]
    assert "check_build_log.py /data/out/deck.json" in command
    assert "verify_brand.py /data/out/mine.pptx" in command


def test_a_directory_without_deck_yml_fails_before_the_container_starts(
    tmp_path: Path, run_target: RunTarget
):
    result = run_target("deck", DECK_DIR=str(tmp_path))
    assert result.returncode == 2
    assert "deck.yml" in result.stderr
    assert result.stdout == ""


@pytest.mark.parametrize("name", ["a b", "../up", "x; true", "$(id)"])
def test_a_name_the_shell_would_read_is_refused(name: str, own_deck: Path, run_target: RunTarget):
    result = run_target("deck", DECK_DIR=str(own_deck), DECK_NAME=name)
    assert result.returncode == 2
    assert "DECK_NAME" in result.stderr
    assert result.stdout == ""
