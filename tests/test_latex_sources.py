"""Faults that ended a LaTeX build and that no LaTeX run in CI would show."""

from __future__ import annotations

import configparser
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
UPDATE_SCRIPT = Path("md2pdfLib/presentation/scripts/update_own_sty.sh")
TABLE_CAPTIONS = "md2pdfLib/common/latex/table-captions.tex"


@pytest.mark.skipif(os.name == "nt" or shutil.which("bash") is None, reason="needs a POSIX bash")
def test_update_own_sty_copies_from_the_submodules(tmp_path: Path):
    """It looked in a folder the themes had left, so it stopped after deleting the old copies."""
    modules = configparser.ConfigParser()
    modules.read_string((REPO_ROOT / ".gitmodules").read_text("utf-8").replace("\t", ""))
    for section in modules.sections():
        theme = tmp_path / modules[section]["path"]
        theme.mkdir(parents=True)
        (theme / "beamerthemeawesome.sty").write_text("theme", encoding="utf-8")
        (theme / "smile.sty").write_text("smile", encoding="utf-8")
    script = tmp_path / UPDATE_SCRIPT
    script.parent.mkdir(parents=True)
    shutil.copy(REPO_ROOT / UPDATE_SCRIPT, script)
    texhash = tmp_path / "bin" / "texhash"
    texhash.parent.mkdir()
    texhash.write_text("#!/usr/bin/env bash\n", encoding="utf-8")
    texhash.chmod(0o755)
    result = subprocess.run(
        ["bash", script.as_posix()],
        env={
            **os.environ,
            "TEXMFHOME": (tmp_path / "texmf").as_posix(),
            "PATH": os.pathsep.join([str(texhash.parent), os.environ["PATH"]]),
        },
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    copies = tmp_path / "texmf" / "tex" / "latex" / "commonstuff"
    assert (copies / "beamerthemeawesome.sty").is_file()
    assert (copies / "smile.sty").is_file()


@pytest.mark.parametrize("document", ["book", "example"])
def test_a_document_clears_pandocs_table_caption_setup(document: str):
    """Without a table caption nothing uses it, which fails the strict build."""
    header = (REPO_ROOT / "data" / document / "latex" / "main.tex").read_text("utf-8")
    assert f"\n\\input{{{TABLE_CAPTIONS}}}\n" in header
    captions = re.sub(r"(?<!\\)%.*", "", (REPO_ROOT / TABLE_CAPTIONS).read_text("utf-8"))
    assert captions.index("\\usepackage{caption}") < captions.index("\\clearcaptionsetup*{table}")
