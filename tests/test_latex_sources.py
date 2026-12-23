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
EXAMPLE_HEADER = REPO_ROOT / "data" / "example" / "latex" / "main.tex"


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


def test_the_example_clears_pandocs_table_caption_setup():
    """A document without a table caption leaves it unused, which fails the strict build."""
    header = re.sub(r"(?<!\\)%.*", "", EXAMPLE_HEADER.read_text("utf-8"))
    assert header.index("\\usepackage{caption}") < header.index("\\clearcaptionsetup{table}")
