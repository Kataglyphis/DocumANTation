"""A content slide: its tone, title, components and the line at its foot."""

from __future__ import annotations

import sys
from collections.abc import Mapping
from pathlib import Path

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx import source  # noqa: E402
from md2pdfLib.presentation.pptx.components import draw, draw_stack, take_markers  # noqa: E402
from md2pdfLib.presentation.pptx.context import Context  # noqa: E402
from md2pdfLib.presentation.pptx.deck_info import Deck, named_tone, title_shape  # noqa: E402
from md2pdfLib.presentation.pptx.drawing import (  # noqa: E402
    SHAPE_ID,
    ComponentError,
    Drawn,
)
from md2pdfLib.presentation.pptx.fit_titles import content_top, fit_title  # noqa: E402
from md2pdfLib.presentation.pptx.geometry import (  # noqa: E402
    CONTENT_BOTTOM,
    FOOT_BASELINE,
    LEFT,
    RIGHT,
    SLIDE,
    WIDTH,
    Box,
    across,
    down,
)
from md2pdfLib.presentation.pptx.plain_text import (  # noqa: E402
    pin_lead,
    set_plain_text,
    two_columns,
)
from md2pdfLib.presentation.pptx.pptx_common import DeckParts, shape  # noqa: E402
from md2pdfLib.presentation.pptx.slide_xml import (  # noqa: E402
    lay_behind,
    lay_on_top,
    set_background,
)
from md2pdfLib.presentation.pptx.title_slide import AUTHOR_BASELINE, credit_line  # noqa: E402
from md2pdfLib.presentation.pptx.tones import Tone, fill  # noqa: E402
from md2pdfLib.presentation.pptx.typeset import Style, body_properties  # noqa: E402

LAYOUTS = ("closing",)
# A fixed field GUID: any stable value is valid; viewers re-evaluate the field.
_SLDNUM_FLD_ID = "{93BE9E90-0A5C-4E0B-BA7A-1EDB98A1C7DE}"


def page_number(tone: Tone) -> str:
    """The slide's number as a live field at the right of the foot line."""
    style = Style(1100, tone.strong, bold=True, pitch=1.2)
    cx = across(0.035)
    paragraph = (
        f'<a:p><a:pPr algn="r"/><a:fld id="{_SLDNUM_FLD_ID}" type="slidenum">'
        f'<a:rPr lang="en-US" sz="{style.size}" b="1">{fill(style.color)}</a:rPr>'
        "<a:t>0</a:t></a:fld></a:p>"
    )
    return shape(
        shape_id=SHAPE_ID,
        name="Brand Slide Number",
        x=RIGHT - cx,
        y=FOOT_BASELINE - style.ascent,
        cx=cx,
        cy=style.line,
        body_pr=body_properties(wrapped=False),
        body=paragraph,
    )


def _draw_components(xml: str, context: Context, region: Box) -> tuple[str, Drawn]:
    """The slide without its markers, and everything that stands for them."""
    xml, specs = take_markers(xml)
    sources = [spec for spec in specs if spec.kind == "source"]
    main = [spec for spec in specs if spec.kind != "source"]
    if len(sources) > 1:
        raise ComponentError("a slide has one ::: source")
    if sources:
        top = source.source_top(sources[0], context.tone)
        region = region._replace(cy=min(region.bottom, top - down(0.02)) - region.y)
    if not main:
        drawn = Drawn([], 0)
        xml = set_plain_text(xml, context.parts, context.slide, context.tone)
    else:
        xml, region = pin_lead(xml, region)
        drawn = draw_stack(main, region, context)
    foot = context.on(drawn.foot or context.tone)
    lines = [shape for spec in sources for shape in draw(spec, SLIDE, foot).shapes]
    return xml, drawn._replace(shapes=[*drawn.shapes, *lines])


def _close(xml: str, deck: Deck, region: Box) -> str:
    """The closing slide's links in two columns, the author and the date under them."""
    region = region._replace(cy=down(AUTHOR_BASELINE - 0.08) - region.y)
    date = deck.meta.get("date", "")
    credits = credit_line(LEFT, down(AUTHOR_BASELINE), deck.meta.get("author", ""), date)
    return lay_on_top(two_columns(xml, region), credits)


def draw_content(
    xml: str, attrs: Mapping[str, str], parts: DeckParts, slide: str, deck: Deck
) -> str:
    """The content slide *xml* in the deck's look."""
    if misplaced := attrs.keys() - {"tone", "layout"}:
        raise ComponentError(f"{min(misplaced)}= belongs on a section, not on a slide")
    layout = attrs.get("layout", "")
    if layout and layout not in LAYOUTS:
        raise ComponentError(f"layout={layout} is unknown; use {' or '.join(LAYOUTS)}")
    tone = named_tone(attrs, "night" if layout == "closing" else "white")
    title = title_shape(xml)
    top = content_top(title)
    region = Box(LEFT, top, WIDTH, CONTENT_BOTTOM - top)
    if layout == "closing":
        if not tone.dark:
            raise ComponentError("layout=closing needs tone=night or tone=deep")
        xml, drawn = _close(xml, deck, region), Drawn([], 0)
    else:
        context = Context(parts, slide, tone, SLIDE, deck.folder, draw)
        xml, drawn = _draw_components(xml, context, region)
    xml = fit_title(xml, title, drawn.title)
    xml = lay_behind(xml, drawn.behind)
    xml = lay_on_top(xml, [*drawn.shapes, page_number(drawn.page or drawn.foot or tone)])
    return xml if tone.name == "white" else set_background(xml, tone)
