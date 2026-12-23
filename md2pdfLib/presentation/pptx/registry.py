"""Which function draws which component: one line each, so new ones never collide."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.context import Draw  # noqa: E402
from md2pdfLib.presentation.pptx.drawing import ComponentError  # noqa: E402

_PACKAGE = "md2pdfLib.presentation.pptx"

# Component name -> "module:function". components.lua accepts the same names.
COMPONENTS = {
    "area": "area:draw",
    "band": "band:draw",
    "cards": "cards:draw",
    "chart": "charts:draw",
    "chip": "chip:draw",
    "corrections": "corrections:draw",
    "dialog": "dialog:draw",
    "dots": "dots:draw",
    "flow": "path:draw",
    "hero": "hero:draw",
    "lanes": "lanes:draw",
    "path": "path:draw",
    "photo": "photo:draw",
    "plugs": "plugs:draw",
    "points": "points:draw",
    "row": "rows:draw",
    "scatter": "scatter:draw",
    "source": "source:draw",
    "spec": "vectors:draw",
    "stats": "stats:draw",
    "table": "tables:draw",
    "wall": "wall:draw",
}

# What ``figure=`` on a section heading draws in the slide's right half; the spec is empty.
SECTION_FIGURES = {
    "chip": "chip:draw_section",
    "plugs": "plugs:draw_section",
}


def _load(target: str, what: str) -> Draw:
    """The function *target* names; a module nobody wrote yet is the author's to hear about."""
    module, function = target.split(":")
    name = f"{_PACKAGE}.{module}"
    try:
        loaded = importlib.import_module(name)
    except ModuleNotFoundError as exc:
        if exc.name != name:
            raise
        raise ComponentError(f"{what} has no drawing yet: {module}.py is missing") from exc
    try:
        return getattr(loaded, function)
    except AttributeError as exc:
        raise ComponentError(f"{what} has no drawing yet: {target} is missing") from exc


def component(kind: str) -> Draw:
    """The function that draws ``::: kind``."""
    if kind not in COMPONENTS:
        raise ComponentError(f"unknown component '{kind}'")
    return _load(COMPONENTS[kind], f"::: {kind}")


def section_figure(name: str) -> Draw:
    """The function that draws ``figure=name`` on a section slide."""
    if name not in SECTION_FIGURES:
        raise ComponentError(f"figure={name} is unknown; use {' or '.join(SECTION_FIGURES)}")
    return _load(SECTION_FIGURES[name], f"figure={name}")
