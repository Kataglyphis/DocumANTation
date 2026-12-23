"""Relate parts of the .pptx package to a slide, and declare what they are."""

from __future__ import annotations

import re
import sys
from collections.abc import Mapping
from pathlib import Path
from xml.sax.saxutils import quoteattr, unescape

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.drawing import ComponentError  # noqa: E402
from md2pdfLib.presentation.pptx.pptx_common import (  # noqa: E402
    CONTENT_TYPES,
    DeckParts,
    declare_extension,
    rels_part,
)
from md2pdfLib.presentation.pptx.typeset import LINK_PREFIX  # noqa: E402

REL_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_LINK_RE = re.compile(rf'r:id="{LINK_PREFIX}([^"]*)"')
_REL_ID_RE = re.compile(r'\bId="rIdBrand(\d+)"')
SLIDE_JUMP = "ppaction://hlinksldjump"
_PRESENTATION = "ppt/presentation.xml"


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


def relate_links(parts: DeckParts, slide: str, xml: str, anchors: Mapping[str, str]) -> str:
    """*xml* with a relationship for every address that typeset.py wrote into it.

    *anchors* names the slide file behind each ``#heading``.
    """

    def related(match: re.Match[str]) -> str:
        url = unescape(match.group(1), {"&quot;": '"'})
        if not url.startswith("#"):
            return f'r:id="{relate(parts, slide, "hyperlink", url, external=True)}"'
        if url[1:] not in anchors:
            raise ComponentError(f"no slide has the heading that the link {url} names")
        rel_id = relate(parts, slide, "slide", anchors[url[1:]])
        return f'r:id="{rel_id}" action="{SLIDE_JUMP}"'

    return _LINK_RE.sub(related, xml)


def drop_slide(parts: DeckParts, slide: str) -> None:
    """Take *slide* and every mention of it out of the deck."""
    target = f"slides/{slide.rsplit('/', 1)[-1]}"
    rels = parts.read(rels_part(_PRESENTATION))
    relation = re.search(rf'<Relationship\b[^>]*Target="{re.escape(target)}"[^>]*>', rels)
    rel_id = re.search(r'\bId="([^"]+)"', relation.group(0)) if relation else None
    if relation is None or rel_id is None:
        raise ComponentError(f"the deck does not name its slide {target}")
    entry = rf'<p:sldId\b[^>]*r:id="{re.escape(rel_id.group(1))}"[^>]*>'
    override = rf'<Override\b[^>]*PartName="/{re.escape(slide)}"[^>]*>'
    for part, text in (
        (rels_part(_PRESENTATION), rels.replace(relation.group(0), "")),
        (_PRESENTATION, re.sub(entry, "", parts.read(_PRESENTATION))),
        (CONTENT_TYPES, re.sub(override, "", parts.read(CONTENT_TYPES))),
    ):
        parts.added[part] = text.encode()
    parts.removed |= {slide, rels_part(slide)}


def declare_default(parts: DeckParts, extension: str, mime: str) -> None:
    """Declare the content type of every part with *extension*."""
    types = declare_extension(parts.read(CONTENT_TYPES), extension, mime)
    parts.added[CONTENT_TYPES] = types.encode()


def declare_part(parts: DeckParts, name: str, mime: str) -> None:
    """Declare the content type of the one part *name*."""
    override = f'<Override PartName="/{name}" ContentType="{mime}"/>'
    types = parts.read(CONTENT_TYPES).replace("</Types>", f"{override}</Types>")
    parts.added[CONTENT_TYPES] = types.encode()
