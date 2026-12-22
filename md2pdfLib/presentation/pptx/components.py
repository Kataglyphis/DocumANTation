"""Draw the markers components.lua leaves in a deck; see docs/deck-components.md#how-it-works."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from xml.sax.saxutils import unescape

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.cards import draw_cards, draw_flow  # noqa: E402
from md2pdfLib.presentation.pptx.charts import draw_chart  # noqa: E402
from md2pdfLib.presentation.pptx.drawing import (  # noqa: E402
    GAP,
    SHAPE_ID,
    Box,
    ComponentError,
    Drawn,
    body_properties,
    line_height,
    paragraph,
    parse_runs,
    plain,
    positive,
    runs_xml,
    wrapped_lines,
)
from md2pdfLib.presentation.pptx.make_reference import FOOTLINE_Y  # noqa: E402
from md2pdfLib.presentation.pptx.pptx_common import (  # noqa: E402
    SP_RE,
    TEXT_RE,
    TXBODY_RE,
    DeckParts,
    append_shapes,
    edit_slides,
    run_cli,
    shape,
    sized_runs,
)
from md2pdfLib.presentation.pptx.style_code import placeholder_box  # noqa: E402
from md2pdfLib.presentation.pptx.tables import draw_table  # noqa: E402

MARKER_NAME = "Brand Component Marker"
_DESCR_RE = re.compile(r'\bdescr="([^"]*)"')
_CONTENT_PH = '<p:ph idx="1"/>'
_CONTENT_PH_RE = re.compile(r'<p:ph\b(?![^>]*\btype=)[^>]*\bidx="\d+"')

LEAD_SIZE = 1600
SOURCE_SIZE = 1000
# Clear of the rule under the title and of the footline.
MARGIN = 91440


def marker_spec(sp: str) -> dict:
    """The component a marker shape describes."""
    found = _DESCR_RE.search(sp)
    if found is None:
        raise ComponentError("a component marker carries no description")
    spec = json.loads(unescape(found.group(1), {"&quot;": '"'}))
    return _normalised(spec)


def _normalised(spec: dict) -> dict:
    """*spec* with real dicts, as Lua writes an empty table as a list."""
    spec["attrs"] = dict(spec.get("attrs") or {})
    spec["children"] = [_normalised(child) for child in spec.get("children") or []]
    return spec


def _draw_source(spec: dict, box: Box) -> Drawn:
    """The small line that says where a slide's facts come from."""
    runs = parse_runs(spec["body"])
    content = paragraph(runs_xml(runs, SOURCE_SIZE, "dk1", "accent3"))
    return Drawn(
        [
            shape(
                shape_id=SHAPE_ID,
                name="Source",
                x=box.x,
                y=box.y,
                cx=box.cx,
                cy=box.cy,
                cnv_sp_pr='<p:cNvSpPr txBox="1"/>',
                body_pr=body_properties(0, "b"),
                body=content,
            )
        ],
        box.cy,
    )


def _source_height(spec: dict, cx: int) -> int:
    """The strip a source line needs at the foot of the slide."""
    lines = wrapped_lines(plain(parse_runs(spec["body"])), SOURCE_SIZE, cx)
    return (lines or 1) * line_height(SOURCE_SIZE)


def _draw_row(spec: dict, box: Box, parts: DeckParts, slide: str) -> Drawn:
    """Components side by side, split by each child's ``width``."""
    children = spec["children"]
    if len(children) < 2:
        raise ComponentError("a row holds at least two components")
    boxes = box.columns([positive(c["attrs"], "width") for c in children], 2 * GAP)
    drawn = [draw(c, b, parts, slide) for c, b in zip(children, boxes, strict=True)]
    return Drawn([s for d in drawn for s in d.shapes], max(d.cy for d in drawn))


def draw(spec: dict, box: Box, parts: DeckParts, slide: str) -> Drawn:
    """Draw one component into *box*."""
    match spec["kind"]:
        case "cards" | "stats":
            return draw_cards(spec, box)
        case "flow":
            return draw_flow(spec, box)
        case "table":
            return draw_table(spec, box)
        case "chart":
            return draw_chart(spec, box, parts, slide)
        case "row":
            return _draw_row(spec, box, parts, slide)
        case "source":
            return _draw_source(spec, box)
        case kind:
            raise ComponentError(f"unknown component '{kind}'")


def _draw_stack(specs: list[dict], region: Box, parts: DeckParts, slide: str) -> list[str]:
    """Stack components from the top, the space one leaves going to those after it."""
    shapes: list[str] = []
    for index, spec in enumerate(specs):
        weights = [positive(s["attrs"], "height") for s in specs[index:]]
        usable = region.cy - 2 * GAP * (len(weights) - 1)
        share = int(usable * weights[0] / sum(weights))
        drawn = draw(spec, region._replace(cy=share), parts, slide)
        shapes += drawn.shapes
        step = drawn.cy + 2 * GAP
        region = region._replace(y=region.y + step, cy=region.cy - step)
    return shapes


def _pin_lead(xml: str, region: Box) -> tuple[str, Box]:
    """Set the slide's own text above its components; return the slide and what is left."""
    leads = [
        sp
        for sp in SP_RE.findall(xml)
        if _CONTENT_PH_RE.search(sp) and "".join(TEXT_RE.findall(sp)).strip()
    ]
    if not leads:
        return xml, region
    if len(leads) > 1:
        raise ComponentError("text must stand before the components, not between or after them")
    body = TXBODY_RE.search(leads[0])
    if body is None:
        return xml, region
    text = "".join(TEXT_RE.findall(body.group(2)))
    cy = (wrapped_lines(text, LEAD_SIZE, region.cx) or 1) * line_height(LEAD_SIZE)
    frame = (
        f'<p:spPr><a:xfrm><a:off x="{region.x}" y="{region.y}"/>'
        f'<a:ext cx="{region.cx}" cy="{cy}"/></a:xfrm></p:spPr>'
    )
    sized = sized_runs(body.group(2), LEAD_SIZE)
    sized = re.sub(
        r"<a:bodyPr\s*/>|<a:bodyPr>.*?</a:bodyPr>", body_properties(0), sized, flags=re.S
    )
    lead = leads[0][: body.start(2)] + sized + leads[0][body.end(2) :]
    lead = re.sub(r"<p:spPr\s*/>", frame, lead, count=1)
    used = cy + GAP + MARGIN
    return xml.replace(leads[0], lead, 1), region._replace(y=region.y + used, cy=region.cy - used)


def _render_slide(parts: DeckParts, name: str, xml: str) -> str | None:
    """Replace the markers of one slide with drawn shapes; None when it has none."""
    markers = [sp for sp in SP_RE.findall(xml) if MARKER_NAME in sp]
    if not markers:
        return None
    content = placeholder_box(_CONTENT_PH, parts.layout(name), parts.master())
    if content is None:
        raise ComponentError("the slide's layout has no content area")
    x, y, cx, _ = content
    region = Box(x, y, cx, FOOTLINE_Y - MARGIN - y)
    for marker in markers:
        xml = xml.replace(marker, "", 1)
    specs = [marker_spec(marker) for marker in markers]
    main = [spec for spec in specs if spec["kind"] != "source"]
    shapes: list[str] = []
    for spec in (s for s in specs if s["kind"] == "source"):
        cy = _source_height(spec, cx)
        strip = Box(x, region.y + region.cy - cy, cx, cy)
        shapes += draw(spec, strip, parts, name).shapes
        region = region._replace(cy=region.cy - cy - GAP)
    xml, region = _pin_lead(xml, region)
    return append_shapes(xml, _draw_stack(main, region, parts, name) + shapes)


def slide_title(xml: str) -> str:
    """The slide's title, which names it in an error."""
    for sp in SP_RE.findall(xml):
        if '"title"' in sp or '"ctrTitle"' in sp:
            return "".join(TEXT_RE.findall(sp))
    return "without a title"


def render_components(deck: Path) -> int:
    """Draw every component in *deck*; return how many slides changed."""

    def transform(parts: DeckParts, name: str, xml: str) -> str | None:
        try:
            return _render_slide(parts, name, xml)
        except ComponentError as exc:
            raise ComponentError(f"slide '{slide_title(xml)}': {exc}") from exc

    return edit_slides(deck, transform)


def main() -> None:
    run_cli(
        lambda deck: f"{deck.name}: components drawn on {render_components(deck)} slides.",
        errors=(ComponentError,),
    )


if __name__ == "__main__":
    main()
