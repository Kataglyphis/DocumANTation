"""Fixtures more than one test module needs."""

from __future__ import annotations

import os
import subprocess
from collections.abc import Callable
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "build_in_container.sh"

RunTarget = Callable[..., subprocess.CompletedProcess[str]]


@pytest.fixture
def run_target(tmp_path: Path) -> RunTarget:
    """Run a build target with a container runtime that only prints its arguments."""
    runtime = tmp_path / "runtime"
    runtime.write_text('#!/usr/bin/env bash\nprintf "%s\\n" "$@"\n', encoding="utf-8")
    runtime.chmod(0o755)

    def run(target: str, **env: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["bash", str(SCRIPT), target],
            env={**os.environ, "CONTAINER_RUNTIME": str(runtime), **env},
            capture_output=True,
            text=True,
            check=False,
        )

    return run
