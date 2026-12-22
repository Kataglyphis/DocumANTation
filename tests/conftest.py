"""Fixtures more than one test module needs."""

from __future__ import annotations

import os
import subprocess
from collections.abc import Callable
from pathlib import Path

import pytest
from sphinx.cmd.build import build_main

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "build_in_container.sh"

RunTarget = Callable[..., subprocess.CompletedProcess[str]]
BuildSite = Callable[..., Path]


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


@pytest.fixture
def build_site(tmp_path: Path) -> BuildSite:
    """Run `sphinx-build -W` on the given pages, with the given setup_theme() arguments."""

    def build(pages: dict[str, str], conf_extra: str = "", **settings: str) -> Path:
        docs = tmp_path / "docs"
        arguments = "".join(f", {name}={value!r}" for name, value in settings.items())
        conf = f"from sphinx_kataglyphis import setup_theme\nsetup_theme(globals(){arguments})\n"
        for name, text in {"conf.py": conf + conf_extra, **pages}.items():
            (docs / name).parent.mkdir(parents=True, exist_ok=True)
            (docs / name).write_text(text, encoding="utf-8")
        out = tmp_path / "html"
        assert build_main(["-W", "-N", "-q", "-b", "html", str(docs), str(out)]) == 0
        return out

    return build
