"""Edit the XML of a slide that pandoc wrote: its background, placeholders and layers."""

from __future__ import annotations

import re
import sys
from collections.abc import Iterable
from pathlib import Path

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.drawing import ComponentError  # noqa: E402
from md2pdfLib.presentation.pptx.geometry import Box  # noqa: E402
from md2pdfLib.presentation.pptx.pptx_common import (  # noqa: E402
    RPR_RE,
    SPTREE_CLOSE,
    TXBODY_RE,
    append_shapes,
)
from md2pdfLib.presentation.pptx.tones import Tone, fill  # noqa: E402
from md2pdfLib.presentation.pptx.typeset import body_properties  # noqa: E402

_SP_PR_RE = re.compile(r"<p:spPr\s*/>|<p:spPr>.*?</p:spPr>", re.S)
_TREE_HEAD_RE = re.compile(r"<p:grpSpPr\s*/>|<p:grpSpPr>.*?</p:grpSpPr>", re.S)
_COLOR_MAP_RE = re.compile(r"<p:clrMapOvr>.*?</p:clrMapOvr>", re.S)

# Text and links that carry no colour of their own follow the theme's text slot, so swap it.
DARK_COLOR_MAP = (
    '<p:clrMapOvr><a:overrideClrMapping bg1="dk1" tx1="lt1" bg2="dk2" tx2="lt2" '
    'accent1="accent1" accent2="accent2" accent3="accent3" accent4="accent4" '
    'accent5="accent5" accent6="accent6" hlink="accent1" folHlink="accent1"/></p:clrMapOvr>'
)


def set_background(xml: str, tone: Tone) -> str:
    """The slide or layout *xml* on *tone*, its uncoloured text turned light on a dark one."""
    background = f"<p:bg><p:bgPr>{fill(tone.background)}<a:effectLst/></p:bgPr></p:bg>"
    xml, count = re.subn(r"(<p:cSld\b[^>]*>)", lambda m: m.group(1) + background, xml, count=1)
    if count != 1:
        raise ComponentError("the slide has no <p:cSld> to carry a background")
    if not tone.dark:
        return xml
    if _COLOR_MAP_RE.search(xml):
        return _COLOR_MAP_RE.sub(DARK_COLOR_MAP, xml, count=1)
    return xml.replace("</p:cSld>", f"</p:cSld>{DARK_COLOR_MAP}", 1)


def place(sp: str, box: Box) -> str:
    """Placeholder *sp* moved to *box*."""
    x, y, cx, cy = box
    frame = (
        f'<p:spPr><a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm></p:spPr>'
    )
    return _SP_PR_RE.sub(frame, sp, count=1)


def refill(sp: str, body: str) -> str:
    """Placeholder *sp* with another text body."""
    found = TXBODY_RE.search(sp)
    if found is None:
        raise ComponentError("the slide has a placeholder without text")
    return sp[: found.start(2)] + body + sp[found.end(2) :]


_BODY_PR_RE = re.compile(r"<a:bodyPr\b[^>]*/>|<a:bodyPr\b[^>]*>.*?</a:bodyPr>", re.S)


def flush(body: str) -> str:
    """A text body without insets, its text at the top, whatever its layout says."""
    return _BODY_PR_RE.sub(body_properties(), body, count=1)


def lay_behind(xml: str, shapes: Iterable[str]) -> str:
    """*xml* with *shapes* below everything else on the slide."""
    head = _TREE_HEAD_RE.search(xml)
    if head is None:
        raise ComponentError("the slide has no shape tree")
    return xml[: head.end()] + "".join(shapes) + xml[head.end() :]


def lay_on_top(xml: str, shapes: Iterable[str]) -> str:
    """*xml* with *shapes* above everything else on the slide."""
    out = append_shapes(xml, shapes)
    if out is None:
        raise ComponentError("the slide has no shape tree")
    return out


def replace_shapes(xml: str, shapes: Iterable[str]) -> str:
    """*xml* with *shapes* instead of all that pandoc put on the slide."""
    head = _TREE_HEAD_RE.search(xml)
    if head is None or SPTREE_CLOSE not in xml:
        raise ComponentError("the slide has no shape tree")
    return xml[: head.end()] + "".join(shapes) + xml[xml.rindex(SPTREE_CLOSE) :]


def recolor(fragment: str, color: str) -> str:
    """Every run of *fragment* in *color*, but those that have a fill of their own."""

    def colored(match: re.Match[str]) -> str:
        attrs, closed = match.groups()
        if not closed and fragment.startswith("<a:solidFill>", match.end()):
            return match.group(0)
        return f"<a:rPr{attrs.rstrip()}>{fill(color)}" + ("</a:rPr>" if closed else "")

    return RPR_RE.sub(colored, fragment)
