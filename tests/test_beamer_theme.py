"""The beamer theme's parts that a build needs, without LaTeX: files, colours and measures."""

from __future__ import annotations

import os
import re
import shutil
from collections.abc import Iterator
from pathlib import Path

import pytest
from conftest import RunTarget
from pptx_deck import ratio

from md2pdfLib.pandoc_builder import BuildConfig
from md2pdfLib.presentation.pptx.title_slide import COVER_X
from md2pdfLib.presentation.pptx.tones import TONES
from md2pdfLib.presets import beamer, demo

REPO_ROOT = Path(__file__).resolve().parents[1]
BUILD_SCRIPT = REPO_ROOT / "scripts" / "build_in_container.sh"
TONES_TEX = REPO_ROOT / "md2pdfLib" / "style" / "brand-tones.tex"
THEME_TEX = REPO_ROOT / "md2pdfLib" / "presentation" / "latex" / "beamerthemebrand.sty"

needs_bash = pytest.mark.skipif(
    os.name == "nt" or shutil.which("bash") is None, reason="needs a POSIX bash"
)

# A theme or a snippet the slides load by name, and a picture they name by path.
THEME = re.compile(r"\\use(|color|font|inner|outer)theme\{(\w+)\}")
INPUT = re.compile(r"\\input\{([\w./-]+\.tex)\}")
PICTURE = re.compile(r"[\w./-]+\.(?:png|jpe?g|pdf)\b")


def _uncommented(path: Path) -> str:
    return re.sub(r"(?<!\\)%.*", "", path.read_text("utf-8"))


def _in_repository(name: str) -> Path:
    """A path of the build container, where md2pdfLib/ and data/ are mounted at the root."""
    return REPO_ROOT / name.lstrip("/")


def _sources(config: BuildConfig) -> dict[str, Path]:
    """The template, the header and the metadata file of a preset."""
    template = config.extra_args[config.extra_args.index("--template") + 1]
    named = {
        "template": template,
        "header": config.include_in_header,
        "metadata": config.metadata_file,
    }
    return {role: _in_repository(str(name)) for role, name in named.items()}


@pytest.fixture
def texinputs() -> list[Path]:
    """The folders the container build hands to LaTeX."""
    (folders,) = re.findall(r'^BRAND_TEXINPUTS="(.+)"$', BUILD_SCRIPT.read_text(), re.MULTILINE)
    return [_in_repository(folder) for folder in folders.split(":") if folder]


def _loaded(texinputs: list[Path]) -> Iterator[tuple[str, Path | None]]:
    """Every theme file and snippet of the slides by name, with the file LaTeX finds."""
    sources = _sources(beamer())
    waiting = [
        f"beamer{kind}theme{which}.sty"
        for kind, which in THEME.findall(_uncommented(sources["template"]))
        if which != "serif"
    ]
    waiting += INPUT.findall(_uncommented(sources["template"]))
    waiting += INPUT.findall(_uncommented(sources["header"]))
    seen: set[str] = set()
    while waiting:
        name = waiting.pop()
        if name in seen:
            continue
        seen.add(name)
        found = next((f / name for f in texinputs if (f / name).is_file()), None)
        yield name, found
        if found:
            text = _uncommented(found)
            waiting += [f"beamer{kind}theme{which}.sty" for kind, which in THEME.findall(text)]
            waiting += INPUT.findall(text)


def test_every_file_the_theme_loads_is_on_the_search_path(texinputs: list[Path]):
    """The old theme came from a copy step; a name LaTeX cannot find ends every slide build."""
    files = dict(_loaded(texinputs))
    assert {"beamerthemebrand.sty", "brand-tones.tex", "beamerinnerthemebrand.sty"} <= set(files)
    assert not [name for name, found in files.items() if found is None]


def test_every_picture_the_slides_name_exists(texinputs: list[Path]):
    """A closing slide that loaded a deleted picture left no PDF at all."""
    sources = _sources(beamer())
    tex = [found for _, found in _loaded(texinputs) if found]
    tex += [sources["template"], sources["header"]]
    named = {name for path in tex for name in PICTURE.findall(_uncommented(path))}
    named |= set(PICTURE.findall(sources["metadata"].read_text("utf-8")))
    assert named, "the title picture is named in the metadata"
    assert not [name for name in named if not _in_repository(name).is_file()]


def test_the_presets_name_files_that_exist():
    for config in (beamer(), demo()):
        filters = [a for a in config.extra_args if a.endswith(".lua")]
        assert len(filters) == 2
        for path in (*map(_in_repository, filters), *_sources(config).values()):
            assert path.is_file(), path


@needs_bash
def test_slides_need_no_copied_theme(run_target: RunTarget):
    """The theme lies on TEXINPUTS, so a build no longer rewrites the image's TeX tree."""
    assert "update_own_sty" not in run_target("demo").stdout


@pytest.mark.parametrize("name", TONES)
def test_powerpoint_and_latex_share_every_tone(name: str):
    """One table feeds both formats; the PowerPoint side is read here as its slides read it."""
    defined = dict(re.findall(r"\\definecolor\{(\w+)\}\{HTML\}\{(\w{6})\}", TONES_TEX.read_text()))
    tone = TONES[name]
    for part in ("background", "title", "strong", "figure", "panel", "alert"):
        assert defined[f"{name}{part.capitalize()}"] == getattr(tone, part), part


def test_powerpoint_and_latex_start_the_cover_picture_at_one_place():
    """The same metadata gave the two formats a different crop."""
    (start,) = re.findall(
        r"\\newcommand\{\\slide@coverx\}\{([\d.]+)\}", THEME_TEX.read_text("utf-8")
    )
    assert float(start) == COVER_X


# Where the theme names a colour; a name from \\colorlet or a macro is checked where it is made.
COLOR = re.compile(
    r"\\(?:color|textcolor)\{([^{}\\#]+)\}|\b(?:fg|bg|fill|text|colback|colframe|coltext)=([^,\]}\s]+)"
    r"|\\(?:fill|draw)\[(\w[^,\]]*)|\\colorlet\{\w+\}\{([^{}\\#]+)\}"
)


def test_the_theme_takes_every_colour_from_the_tones(texinputs: list[Path]):
    themes = [found for name, found in _loaded(texinputs) if found and "theme" in name]
    used = [next(filter(None, m)) for path in themes for m in COLOR.findall(_uncommented(path))]
    assert len(used) > 20
    own = re.compile(rf"(?:slide|brand|{'|'.join(TONES)})[A-Z]\w*")
    # The other text= is the side of the cover's text.
    assert not [name for name in used if not own.fullmatch(name) and name != "left"]


@pytest.mark.parametrize("name", ["soft", "deep", "night"])
def test_the_lines_of_a_table_show_on_a_coloured_slide(name: str):
    assert ratio(TONES[name].line, TONES[name].background) >= 1.5


@pytest.mark.parametrize("name", TONES)
def test_text_is_readable_on_every_tone(name: str):
    """4.5:1 for running text, links and heads, on the slide and on its panels."""
    tone = TONES[name]
    for part, surface in (
        ("body", "background"),
        ("strong", "background"),
        ("muted", "background"),
        ("link", "background"),
        ("strong", "panel"),
        ("link", "panel"),
        ("alert", "panel"),
        ("figure", "panel"),
    ):
        assert ratio(getattr(tone, part), getattr(tone, surface)) >= 4.5, f"{part} on {surface}"
