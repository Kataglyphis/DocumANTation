"""Relate parts of the .pptx package to a slide, and declare what they are."""

from __future__ import annotations

import re
import sys
from pathlib import Path
from xml.sax.saxutils import quoteattr, unescape

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.pptx_common import (  # noqa: E402
    CONTENT_TYPES,
    DeckParts,
    declare_extension,
)
from md2pdfLib.presentation.pptx.typeset import LINK_PREFIX  # noqa: E402

REL_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_LINK_RE = re.compile(rf'r:id="{LINK_PREFIX}([^"]*)"')
_REL_ID_RE = re.compile(r'\bId="rIdBrand(\d+)"')


def rels_part(slide: str) -> str:
    """The relationships part of slide part *slide*."""
    folder, name = slide.rsplit("/", 1)
    return f"{folder}/_rels/{name}.rels"


def relate(parts: DeckParts, slide: str, kind: str, target: str, *, external: bool = False) -> str:
    """The id of *slide*'s relationship to *target*, added when it is not there yet."""
    part = rels_part(slide)
    rels = parts.read(part)
    mode = ' TargetMode="External"' if external else ""
    link = f'Type="{REL_NS}/{kind}" Target={quoteattr(target)}{mode}/>'
    if found := re.search(rf'Id="(rIdBrand\d+)" {re.escape(link)}', rels):
        return found.group(1)
    rel_id = f"rIdBrand{1 + max(map(int, _REL_ID_RE.findall(rels)), default=0)}"
    relation = f'<Relationship Id="{rel_id}" {link}'
    parts.added[part] = rels.replace("</Relationships>", f"{relation}</Relationships>").encode()
    return rel_id


def relate_links(parts: DeckParts, slide: str, xml: str) -> str:
    """*xml* with a relationship for every web address that typeset.py wrote into it."""

    def related(match: re.Match[str]) -> str:
        url = unescape(match.group(1), {"&quot;": '"'})
        return f'r:id="{relate(parts, slide, "hyperlink", url, external=True)}"'

    return _LINK_RE.sub(related, xml)


def declare_default(parts: DeckParts, extension: str, mime: str) -> None:
    """Declare the content type of every part with *extension*."""
    types = declare_extension(parts.read(CONTENT_TYPES), extension, mime)
    parts.added[CONTENT_TYPES] = types.encode()


def declare_part(parts: DeckParts, name: str, mime: str) -> None:
    """Declare the content type of the one part *name*."""
    override = f'<Override PartName="/{name}" ContentType="{mime}"/>'
    types = parts.read(CONTENT_TYPES).replace("</Types>", f"{override}</Types>")
    parts.added[CONTENT_TYPES] = types.encode()
