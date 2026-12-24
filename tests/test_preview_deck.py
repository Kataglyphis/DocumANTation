"""The preview of a finished deck: which container it starts, and what stops it."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parent.parent / "scripts/preview_deck.sh"
RUNTIME = """#!/bin/sh
echo "$*" | tr '\\n' ' ' >> "{log}"
echo >> "{log}"
[ "$1" != image ] || exit {missing}
"""


def _preview(
    tmp_path: Path, *arguments: str, missing: int = 0
) -> tuple[subprocess.CompletedProcess[str], list[str]]:
    """Run the script with a container program that only writes down its calls."""
    log = tmp_path / "calls"
    runtime = tmp_path / "runtime"
    runtime.write_text(RUNTIME.format(log=log, missing=missing))
    runtime.chmod(0o755)
    done = subprocess.run(
        ["bash", str(SCRIPT), *arguments],
        env=os.environ | {"CONTAINER_RUNTIME": str(runtime)},
        capture_output=True,
        text=True,
        check=False,
    )
    return done, log.read_text().splitlines() if log.exists() else []


@pytest.fixture
def deck(tmp_path: Path) -> Path:
    """A deck whose name has a space."""
    (tmp_path / "in").mkdir()
    path = tmp_path / "in/My Deck.pptx"
    path.touch()
    return path


def test_the_deck_is_read_only_and_the_container_has_no_network(tmp_path: Path, deck: Path):
    done, calls = _preview(tmp_path, str(deck), str(tmp_path / "new/out"), "60")
    assert done.returncode == 0, done.stderr
    assert [call.split()[0] for call in calls] == ["image", "run"]
    mounts = f"-v {deck.parent}:/deck:ro -v {tmp_path}/new/out:/out"
    assert f"--network none {mounts} deck_preview" in calls[1]
    assert calls[1].rstrip().endswith("preview My Deck.pptx 60")


def test_the_image_is_built_only_when_it_is_missing(tmp_path: Path, deck: Path):
    _, calls = _preview(tmp_path, str(deck), str(tmp_path / "out"), missing=1)
    assert [call.split()[0] for call in calls] == ["image", "build", "run"]
    assert "scripts/preview.Dockerfile" in calls[1]


def test_a_missing_deck_starts_nothing(tmp_path: Path):
    done, calls = _preview(tmp_path, "none.pptx", str(tmp_path / "out"))
    assert (done.returncode, calls) == (2, [])
    assert "no deck at none.pptx" in done.stderr
