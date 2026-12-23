"""A content slide: its tone, title, components and the line at its foot."""

from __future__ import annotations

import sys
from collections.abc import Mapping, Sequence
from pathlib import Path

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx import source  # noqa: E402
from md2pdfLib.presentation.pptx.components import draw, draw_stack, take_markers  # noqa: E402
from md2pdfLib.presentation.pptx.content import Spec  # noqa: E402
from md2pdfLib.presentation.pptx.context import Context  # noqa: E402
from md2pdfLib.presentation.pptx.deck_info import (  # noqa: E402
    Deck,
    named_tone,
    slide_title,
    title_shape,
)
from md2pdfLib.presentation.pptx.drawing import (  # noqa: E402
    SHAPE_ID,
    ComponentError,
    Drawn,
)
from md2pdfLib.presentation.pptx.fit_titles import (  # noqa: E402
    content_top,
    fit_title,
    title_words,
)
from md2pdfLib.presentation.pptx.frames import crossings, keep_off  # noqa: E402
from md2pdfLib.presentation.pptx.geometry import (  # noqa: E402
    CONTENT_BOTTOM,
    FOOT_BASELINE,
    GAP,
    LEFT,
    RIGHT,
    SLIDE,
    WIDTH,
    Box,
    across,
    down,
)
from md2pdfLib.presentation.pptx.plain_layout import (  # noqa: E402
    COLUMN_LAYOUTS,
    set_plain_slide,
)
from md2pdfLib.presentation.pptx.plain_text import (  # noqa: E402
    pin_lead,
    set_inline_code,
    two_columns,
)
from md2pdfLib.presentation.pptx.pptx_common import DeckParts, shape  # noqa: E402
from md2pdfLib.presentation.pptx.slide_xml import (  # noqa: E402
    lay_behind,
    lay_on_top,
    set_background,
)
from md2pdfLib.presentation.pptx.style_code import CODE_BOX_NAME  # noqa: E402
from md2pdfLib.presentation.pptx.title_slide import AUTHOR_BASELINE, credit_line  # noqa: E402
from md2pdfLib.presentation.pptx.tones import Tone, fill  # noqa: E402
from md2pdfLib.presentation.pptx.typeset import Style, body_properties  # noqa: E402

LAYOUTS = ("closing",)
LEAD_GAP = down(0.035)
# A title in less than this breaks after every word.
CLEAR_MIN = across(0.2)
PAGE_STYLE = Style(1100, "", bold=True, pitch=1.2)
PAGE_BOX = Box(
    RIGHT - across(0.035), FOOT_BASELINE - PAGE_STYLE.ascent, across(0.035), PAGE_STYLE.line
)
# A fixed field GUID: any stable value is valid; viewers re-evaluate the field.
_SLDNUM_FLD_ID = "{93BE9E90-0A5C-4E0B-BA7A-1EDB98A1C7DE}"


def page_number(tone: Tone) -> str:
    """The slide's number as a live field at the right of the foot line."""
    paragraph = (
        f'<a:p><a:pPr algn="r"/><a:fld id="{_SLDNUM_FLD_ID}" type="slidenum">'
        f'<a:rPr lang="en-US" sz="{PAGE_STYLE.size}" b="1">{fill(tone.strong)}</a:rPr>'
        "<a:t>0</a:t></a:fld></a:p>"
    )
    return shape(
        shape_id=SHAPE_ID,
        name="Brand Slide Number",
        x=PAGE_BOX.x,
        y=PAGE_BOX.y,
        cx=PAGE_BOX.cx,
        cy=PAGE_BOX.cy,
        body_pr=body_properties(wrapped=False),
        body=paragraph,
    )


def _split_source(specs: Sequence[Spec]) -> tuple[Spec | None, list[Spec]]:
    """The slide's source line, if it has one, and the other components."""
    sources = [spec for spec in specs if spec.kind == "source"]
    if len(sources) > 1:
        raise ComponentError("a slide has one ::: source")
    return sources[0] if sources else None, [spec for spec in specs if spec.kind != "source"]


def _refuse_covered(xml: str, context: Context) -> None:
    """Refuse what pandoc has already placed where the components of the slide will stand."""
    if any(mark in xml for mark in ("<p:pic>", "<p:graphicFrame>", CODE_BOX_NAME)):
        raise ComponentError(
            "a picture, a table or code cannot stand beside a component; "
            "use ::: photo or ::: table, or a slide of its own"
        )
    if context.parts.layout_name(context.slide) in COLUMN_LAYOUTS:
        raise ComponentError("a component cannot stand in columns; use ::: row")


def _draw_stack(
    xml: str, specs: Sequence[Spec], context: Context, region: Box
) -> tuple[str, Drawn]:
    """The slide's own text and its components under it."""
    _refuse_covered(xml, context)
    pinned, rest = pin_lead(xml, region, LEAD_GAP)
    try:
        return pinned, draw_stack(specs, rest, context)
    except ComponentError:
        if rest == region:
            raise
        # A full slide does with less room under its text.
        pinned, rest = pin_lead(xml, region, GAP)
        return pinned, draw_stack(specs, rest, context)


def _region(title: str | None, cx: int = WIDTH) -> Box:
    """The room for text and figures under a *title* that is *cx* wide."""
    top = content_top(title, cx)
    return Box(LEFT, top, WIDTH, CONTENT_BOTTOM - top)


def _rooms(clear: Box | None) -> tuple[Box, Box]:
    """Where the title and the source line stand, off what fills the rest of the slide."""
    whole = SLIDE._replace(x=LEFT, cx=WIDTH)
    if clear is None:
        return whole, whole
    above = clear.y <= 0
    if above and clear.cx < CLEAR_MIN:
        raise ComponentError(
            "nothing is left for the title beside the photos and bands; let it run over them: "
            "give the slide tone=night or tone=deep, and each photo scrim=top"
        )
    return clear if above else whole, clear


def _draw_body(xml: str, context: Context, region: Box, foot: Box = SLIDE) -> tuple[str, Drawn]:
    """What stands between the title and the foot: the components, or the slide's plain text."""
    xml, specs = take_markers(xml)
    sourced, main = _split_source(specs)
    if sourced:
        top = source.source_top(sourced, context.tone, source.source_box(foot).cx)
        region = region._replace(cy=min(region.bottom, top - down(0.02)) - region.y)
    if main:
        xml, drawn = _draw_stack(xml, main, context, region)
    else:
        xml = set_plain_slide(xml, context, region)
        drawn = Drawn([], 0)
    if sourced:
        keep_off(drawn.frames, "source line", source.source_words(sourced, context.tone, foot))
    lines = _source_line(sourced, context.on(drawn.foot or context.tone), foot)
    return xml, drawn._replace(shapes=[*drawn.shapes, *lines])


def _source_line(spec: Spec | None, context: Context, foot: Box = SLIDE) -> list[str]:
    return draw(spec, foot, context).shapes if spec else []


def _draw_around(xml: str, context: Context, title: str | None) -> tuple[str, Drawn]:
    """The body of a slide, drawn again when it leaves only a part for the title and the source."""
    added = dict(context.parts.added)
    body, drawn = _draw_body(xml, context, _region(title))
    if drawn.clear is None:
        return body, drawn
    context.parts.added = added
    head, foot = _rooms(drawn.clear)
    return _draw_body(xml, context, _region(title, head.cx), foot)


def _close(xml: str, context: Context, deck: Deck, region: Box) -> tuple[str, Drawn]:
    """The closing slide's links in two columns, the author and the date under them."""
    xml, specs = take_markers(xml)
    sourced, others = _split_source(specs)
    if others:
        raise ComponentError(f"layout=closing holds a list, not ::: {others[0].kind}")
    region = region._replace(cy=down(AUTHOR_BASELINE - 0.08) - region.y)
    author, date = deck.meta.get("author", ""), deck.meta.get("date", "")
    credits = credit_line(LEFT, down(AUTHOR_BASELINE), WIDTH, author, date)
    return two_columns(xml, region), Drawn([*credits, *_source_line(sourced, context)], 0)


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
    xml = set_inline_code(xml, tone.figure)
    title = title_shape(xml)
    context = Context(parts, slide, tone, SLIDE, deck.folder, draw, deck.drawn_charts)
    if layout == "closing":
        if not tone.dark:
            raise ComponentError("layout=closing needs tone=night or tone=deep")
        xml, drawn = _close(xml, context, deck, _region(title))
    else:
        xml, drawn = _draw_around(xml, context, title)
    for note in (*drawn.notes, *crossings(drawn.frames)):
        print(f"Note: slide '{slide_title(xml)}': {note}", file=sys.stderr)
    head, _ = _rooms(drawn.clear)
    keep_off(drawn.frames, "title", title_words(title, head.x, head.cx))
    keep_off(drawn.frames, "page number", PAGE_BOX)
    xml = fit_title(xml, title, drawn.title, head.x, head.cx)
    xml = lay_behind(xml, drawn.behind)
    xml = lay_on_top(xml, [*drawn.shapes, page_number(drawn.page or drawn.foot or tone)])
    # A white slide keeps the background picture that pandoc may have given it.
    return xml if tone.name == "white" else set_background(xml, tone, keep="tone" not in attrs)
