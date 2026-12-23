"""Fixtures more than one test module needs."""

from __future__ import annotations

import os
import subprocess
import zipfile
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from film_fakes import FakeArtCraft
from pptx_deck import MakeContext, content, write_deck
from sphinx.cmd.build import build_main

from md2pdfLib.film import artcraft
from md2pdfLib.presentation.pptx.components import draw
from md2pdfLib.presentation.pptx.context import Context
from md2pdfLib.presentation.pptx.geometry import SLIDE
from md2pdfLib.presentation.pptx.pptx_common import DeckParts
from md2pdfLib.presentation.pptx.tones import TONES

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


@pytest.fixture
def context(tmp_path: Path) -> Iterator[MakeContext]:
    """The context of a component on the first slide of a deck, on any tone."""
    deck = write_deck(tmp_path / "context.pptx", content("Slide"))
    with zipfile.ZipFile(deck) as archive:
        parts = DeckParts(archive)

        def make(tone: str = "white") -> Context:
            return Context(parts, "ppt/slides/slide1.xml", TONES[tone], SLIDE, tmp_path, draw)

        yield make


@pytest.fixture
def fake(monkeypatch: pytest.MonkeyPatch) -> FakeArtCraft:
    """ArtCraft's programs replaced by one that answers like them and keeps every command."""
    stand_in = FakeArtCraft()
    monkeypatch.setattr(artcraft, "_run", stand_in)
    return stand_in
