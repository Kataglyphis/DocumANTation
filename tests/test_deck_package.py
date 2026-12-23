"""The .pptx package as a whole: its slides and its parts, in decks that real pandoc wrote."""

from __future__ import annotations

import re
import shutil
import subprocess
import zipfile
from collections.abc import Callable
from pathlib import Path

import pytest
from pptx_deck import part

from md2pdfLib.pandoc_builder import build_pandoc_cmd
from md2pdfLib.presentation.pptx.finalize_deck import finalize
from md2pdfLib.presentation.pptx.make_reference import build_reference
from md2pdfLib.presentation.pptx.package import drop_unused_themes
from md2pdfLib.presets import PPTX_REFERENCE, deck

REPO_ROOT = Path(__file__).resolve().parents[1]
needs_pandoc = pytest.mark.skipif(
    shutil.which("pandoc") is None, reason="needs pandoc (it lives in the image)"
)
Build = Callable[..., Path]


@pytest.fixture
def build(tmp_path: Path) -> Build:
    """Build Markdown with the deck preset and finalize it."""

    def run(markdown: str, contents: str = "Contents") -> Path:
        source, yml = tmp_path / "deck.md", tmp_path / "deck.yml"
        source.write_text(markdown, encoding="utf-8")
        meta = f'title: T\nsubtitle: S\ndate: ""\ntoc-title: {contents}\n'
        yml.write_text(meta, encoding="utf-8")
        config, out = deck(), tmp_path / "deck.pptx"
        config.log_file, config.extra_metadata_files = "", [str(yml)]
        reference = str(build_reference(tmp_path / "reference.pptx"))
        config.extra_args = [reference if a == PPTX_REFERENCE else a for a in config.extra_args]
        command = build_pandoc_cmd(config, [str(source)], str(out))
        subprocess.run(command, cwd=REPO_ROOT, check=True)
        finalize(out, yml)
        return out

    return run


def _slides(path: Path) -> list[str]:
    """The first text on every slide, in the order of the deck."""
    order = re.findall(r'<p:sldId\b[^>]*r:id="(\w+)"', part(path, "ppt/presentation.xml"))
    rels = part(path, "ppt/_rels/presentation.xml.rels")
    relations = [tag for tag in re.findall(r"<Relationship\b[^>]*>", rels) if "slides/" in tag]
    files = {re.findall(r'Id="(\w+)"', r)[0]: re.findall(r"slide\d+\.xml", r)[0] for r in relations}
    slides = [part(path, f"ppt/slides/{files[rel_id]}") for rel_id in order]
    return [re.findall(r"<a:t>([^<]*)</a:t>", xml)[0] for xml in slides]


def _themes(path: Path) -> list[str]:
    with zipfile.ZipFile(path) as z:
        return sorted(name for name in z.namelist() if name.startswith("ppt/theme/"))


def _unnamed(path: Path) -> list[str]:
    """Every part that no relationship leads to, which a strict reader calls corrupt."""
    with zipfile.ZipFile(path) as z:
        named = "".join(z.read(name).decode() for name in z.namelist() if name.endswith(".rels"))
        parts = [
            name for name in z.namelist() if not name.endswith((".rels", "[Content_Types].xml"))
        ]
    targets = {target.rsplit("/", 1)[-1] for target in re.findall(r'Target="([^"]+)"', named)}
    return [name for name in parts if name.rsplit("/", 1)[-1] not in targets]


def test_only_a_theme_that_no_part_names_leaves_the_deck(tmp_path: Path):
    path = tmp_path / "deck.pptx"
    names = [f"ppt/theme/theme{n}.xml" for n in (1, 2, 11)]
    overrides = "".join(f'<Override PartName="/{name}" ContentType="t"/>' for name in names)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("[Content_Types].xml", f"<Types>{overrides}</Types>")
        for name, target in (("presentation.xml", "theme1"), ("notesMasters/n.xml", "theme11")):
            folder, _, file = f"ppt/{name}".rpartition("/")
            relation = f'<Relationship Id="rId1" Target="../theme/{target}.xml"/>'
            z.writestr(f"{folder}/_rels/{file}.rels", relation)
        for name in names:
            z.writestr(name, "<a:theme/>")
    assert drop_unused_themes(path) == 1
    assert _themes(path) == ["ppt/theme/theme1.xml", "ppt/theme/theme11.xml"]
    assert "theme2.xml" not in part(path, "[Content_Types].xml")
    assert "theme11.xml" in part(path, "[Content_Types].xml")
    assert drop_unused_themes(path) == 0


@needs_pandoc
@pytest.mark.parametrize(("notes", "themes"), [("", 1), ("::: notes\nSay it.\n:::\n", 2)])
def test_a_built_deck_holds_no_part_that_nothing_names(notes: str, themes: int, build: Build):
    built = build(f"# One\n\n## A slide\n\n- a\n\n{notes}")
    assert _unnamed(built) == []
    assert len(_themes(built)) == themes, "the speaker notes have a theme of their own"


@needs_pandoc
@pytest.mark.parametrize("contents", ["Contents", '"What\'s inside -- and **why**"'])
def test_a_deck_without_a_section_has_no_contents_slide(contents: str, build: Build):
    """Pandoc sets quotes and dashes in the title, so its words are no way to find the slide."""
    built = build("## One\n\n- a\n\n## Two\n\n- b\n", contents)
    assert _slides(built) == ["T", "One", "Two"]
    assert _unnamed(built) == []


@needs_pandoc
def test_a_deck_with_a_section_keeps_its_contents_slide(build: Build):
    assert _slides(build("# Part\n\n## One\n\n- a\n")) == ["T", "Contents", "1", "One"]
