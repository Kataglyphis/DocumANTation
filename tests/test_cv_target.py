"""The cv and letter targets build this repository's CV, and a private one without writing here."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

import pytest
from conftest import RunTarget

REPO_ROOT = Path(__file__).resolve().parents[1]

needs_bash = pytest.mark.skipif(
    os.name == "nt" or shutil.which("bash") is None, reason="needs a POSIX bash"
)


def private_cv(tmp_path: Path) -> Path:
    cv = tmp_path / "private"
    for folder in ("profiles", "letters"):
        (cv / folder).mkdir(parents=True)
        (cv / folder / "mine.tex").touch()
    return cv


@needs_bash
def test_the_cv_builds_from_this_repository(run_target: RunTarget):
    result = run_target("cv")
    assert result.returncode == 0, result.stderr
    assert not any(arg.endswith((":/data/cv", ":/data/out")) for arg in result.stdout.splitlines())


@needs_bash
@pytest.mark.parametrize("target", ["cv", "letter"])
def test_a_private_cv_keeps_its_output(tmp_path: Path, run_target: RunTarget, target: str):
    cv = private_cv(tmp_path)
    result = run_target(target, CV_DIR=str(cv), CV_PROFILE="mine")
    assert result.returncode == 0, result.stderr
    args = result.stdout.splitlines()
    assert f"{cv}:/data/cv" in args
    assert f"{cv}/out:/data/out" in args


@needs_bash
def test_a_private_cv_does_not_fall_back_to_this_repository(tmp_path: Path, run_target: RunTarget):
    result = run_target("cv", CV_DIR=str(private_cv(tmp_path)))
    assert result.returncode == 2
    assert "default.tex does not exist" in result.stderr


@pytest.mark.parametrize("folder", ["profiles", "letters"])
def test_no_application_is_public(folder: str):
    """A profile or letter besides the example belongs in a private repository."""
    names = [path.name for path in (REPO_ROOT / "data" / "cv" / folder).glob("*")]
    assert names == ["default.tex"]
