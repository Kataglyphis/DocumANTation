"""Finish an emitted deck; see docs/build-pipeline.md § Presentation."""

from __future__ import annotations

import re
import sys
from pathlib import Path

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.drawing import ComponentError  # noqa: E402
from md2pdfLib.presentation.pptx.package import drop_unused_themes  # noqa: E402
from md2pdfLib.presentation.pptx.pptx_common import edit_slides, run_cli  # noqa: E402
from md2pdfLib.presentation.pptx.slides import draw_slides  # noqa: E402
from md2pdfLib.presentation.pptx.style_code import (  # noqa: E402
    CodeStyleError,
    style_code_blocks,
)

_CNVPR_ID_RE = re.compile(r'(<p:cNvPr\b[^>]*?\bid=")(\d+)(")')


def _renumber_duplicate_ids(xml: str) -> str | None:
    """Give repeat ids in one slide part fresh ones; None when already unique."""
    ids = [int(i) for _, i, _ in _CNVPR_ID_RE.findall(xml)]
    if len(ids) == len(set(ids)):
        return None
    seen: set[int] = set()
    highest = max(ids)

    def _fresh(match: re.Match[str]) -> str:
        nonlocal highest
        current = int(match.group(2))
        if current not in seen:
            seen.add(current)
            return match.group(0)
        highest += 1
        seen.add(highest)
        return f"{match.group(1)}{highest}{match.group(3)}"

    return _CNVPR_ID_RE.sub(_fresh, xml)


def dedupe_shape_ids(deck: Path) -> int:
    """Make shape ids unique per slide, first claimant keeping its id; return slides changed."""
    return edit_slides(deck, lambda parts, name, xml: _renumber_duplicate_ids(xml))


_ALTERNATE_RE = re.compile(r"<mc:AlternateContent([^>]*)>(.*?)</mc:AlternateContent>", re.S)
_CHOICE_RE = re.compile(r"<mc:Choice([^>]*)>(.*?)</mc:Choice>", re.S)
_XMLNS_RE = re.compile(r'\sxmlns:([A-Za-z_][\w.-]*)\s*=\s*"([^"]*)"')
_SLD_ROOT_RE = re.compile(r"(<p:sld\b)([^>]*)(>)")


def _rebind_namespaces(xml: str, carried: dict[str, str]) -> str:
    """Re-declare on ``<p:sld>`` each *carried* prefix -> URI the root lacks."""
    root = _SLD_ROOT_RE.search(xml)
    if root is None or not carried:
        return xml
    declared = dict(_XMLNS_RE.findall(root.group(2)))
    missing = {p: uri for p, uri in carried.items() if p not in declared}
    if not missing:
        return xml
    added = "".join(f' xmlns:{p}="{uri}"' for p, uri in sorted(missing.items()))
    return xml[: root.start(3)] + added + xml[root.start(3) :]


def _promote_alternate_content(xml: str) -> str | None:
    """Promote every mc:Choice out of its wrapper; None when there is none."""
    if "<mc:AlternateContent" not in xml:
        return None
    carried: dict[str, str] = {}

    def _promote(match: re.Match[str]) -> str:
        carried.update(_XMLNS_RE.findall(match.group(1)))
        promoted: list[str] = []
        for attrs, body in _CHOICE_RE.findall(match.group(2)):
            carried.update(_XMLNS_RE.findall(attrs))
            promoted.append(body)
        return "".join(promoted)

    new = _ALTERNATE_RE.sub(_promote, xml)
    return _rebind_namespaces(new, carried) if new != xml else None


def unwrap_alternate_content(deck: Path) -> int:
    """Promote each a14 mc:Choice, whose Fallback other viewers show; return slides changed."""
    return edit_slides(deck, lambda parts, name, xml: _promote_alternate_content(xml))


def finalize(deck: Path, metadata: Path | None = None) -> list[str]:
    """Give the deck pandoc wrote its look; *metadata* is its deck.yml. Return what was done."""
    done: list[str] = []
    if unwrapped := unwrap_alternate_content(deck):
        done.append(f"AlternateContent unwrapped on {unwrapped} slides")
    # After the unwrap, so code inside a promoted mc:Choice is seen too.
    if boxed := style_code_blocks(deck):
        done.append(f"code blocks boxed on {boxed} slides")
    # After the boxes, so a text block whose text is all code is not boxed as a listing.
    if drawn := draw_slides(deck, metadata):
        done.append(f"{drawn} slides drawn")
    if dropped := drop_unused_themes(deck):
        done.append(f"{dropped} unused themes dropped")
    # Last, so every shape this module added is covered too.
    if renumbered := dedupe_shape_ids(deck):
        done.append(f"shape ids deduped on {renumbered} slides")
    return done


def main() -> None:
    def summary(deck: Path, metadata: Path | None = None) -> str:
        done = finalize(deck, metadata)
        if not done:
            return f"{deck.name}: nothing to finalize."
        return f"{deck.name}: finalized: {', '.join(done)}"

    run_cli(summary, errors=(CodeStyleError, ComponentError), optional="deck.yml")


if __name__ == "__main__":
    main()
