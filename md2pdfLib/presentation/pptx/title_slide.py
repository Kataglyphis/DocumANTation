"""The title slide: large type on night, over the deck's cover picture when it has one."""

from __future__ import annotations

import re
import sys
from pathlib import Path

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.deck_info import Deck, slide_text, title_shape  # noqa: E402
from md2pdfLib.presentation.pptx.drawing import (  # noqa: E402
    ComponentError,
    gradient,
    rectangle,
)
from md2pdfLib.presentation.pptx.frames import detector_frame  # noqa: E402
from md2pdfLib.presentation.pptx.geometry import SLIDE, Box, across, down, points  # noqa: E402
from md2pdfLib.presentation.pptx.pictures import embed, focus_point, region  # noqa: E402
from md2pdfLib.presentation.pptx.pptx_common import (  # noqa: E402
    SP_RE,
    TXBODY_RE,
    DeckParts,
    sized_runs,
)
from md2pdfLib.presentation.pptx.slide_xml import (  # noqa: E402
    flush,
    place,
    recolor,
    refill,
    replace_shapes,
    set_background,
)
from md2pdfLib.presentation.pptx.tones import MIST, NIGHT, PALE, TONES, WHITE  # noqa: E402
from md2pdfLib.presentation.pptx.typeset import (  # noqa: E402
    Paragraph,
    Style,
    as_runs,
    body_properties,
    fit,
    largest,
    measure,
    paragraph_xml,
    text_at,
    wrap,
)

# The left edge of the text by ``cover-text``, and how much room the title has there.
TEXT_X = {"left": 0.06, "right": 0.4885}
TITLE_CX = {"left": 0.58, "right": 0.5}
# Large type carries more white at its left side than small type.
OPTICAL_SHIFT = 0.0042
TITLE_MAX, TITLE_MIN = 9650, 4000
TITLE_TOP = 0.10
# The distance between two lines in em, and the last baseline as a share of the slide.
TIGHT, LOOSE = (0.907, 0.630), (1.0, 0.600)
_DESCENDERS = frozenset("gjpqy()[]{}|@")
SUBTITLE_BASELINE = 0.715
# Beside a cover the subtitle must stay off the picture.
SUBTITLE_CX, SUBTITLE_CX_ALONE = 0.41, 0.70
AUTHOR_BASELINE = 0.878
AUTHOR_SIZE = 1425
_BREAKS_RE = re.compile(r"(?:<a:br\s*/>\s*){2}")


def _cover(parts: DeckParts, slide: str, deck: Deck, side: str) -> list[str]:
    """The picture over the whole slide, the shade under the text and the frame on what matters."""
    picture = embed(parts, slide, deck.folder, deck.meta["cover"])
    placement = picture.placed(SLIDE, focus_point(deck.meta.get("cover-focus")))
    shapes = [placement.xml(deck.meta.get("cover-alt", ""))]
    if side == "left":
        fade = gradient([(0, NIGHT, 1), (0.4, NIGHT, 1), (0.58, NIGHT, 0.72), (1, NIGHT, 0)])
        shapes.append(rectangle("Shade", Box(0, 0, across(0.73), SLIDE.cy), fade))
        fade = gradient([(0, NIGHT, 0), (1, NIGHT, 0.8)], 90)
        shapes.append(rectangle("Shade below", SLIDE.share(0, 0.667, 1, 0.333), fade))
    else:
        fade = gradient([(0, NIGHT, 0), (0.25, NIGHT, 0.85), (1, NIGHT, 1)])
        shapes.append(rectangle("Shade", SLIDE.share(0.44, 0, 0.56, 1), fade))
    if box := deck.meta.get("cover-box"):
        framed = region(box, "cover-box")
        if not placement.shows(framed):
            raise ComponentError("the crop cuts cover-box off; move cover-focus or cover-box")
        target = placement.to_slide(framed)
        shapes.append(detector_frame(target, deck.meta.get("cover-tag", "")))
    return shapes


def title_spacing(text: str, lines: int) -> tuple[float, float]:
    """The pitch and the last baseline: close, unless letters would touch the line below them."""
    return LOOSE if lines > 2 or not _DESCENDERS.isdisjoint(text) else TIGHT


def _title(sp: str, x: float, cx: int) -> str:
    """The title placeholder, its last line on a fixed baseline."""
    text = slide_text(sp)

    def lines(size: int) -> int | None:
        wrapped = wrap(text, Style(size, WHITE, bold=True), cx)
        return None if wrapped is None else len(wrapped)

    def fits(size: int) -> bool:
        count = lines(size)
        if count is None:
            return False
        pitch, baseline = title_spacing(text, count)
        return count * Style(size, "", pitch=pitch).line <= down(baseline - TITLE_TOP)

    size = largest(TITLE_MAX, TITLE_MIN, fits)
    if size is None:
        raise ComponentError(f"the deck's title does not fit at {TITLE_MIN / 100:g} pt")
    count = lines(size) or 1
    pitch, baseline = title_spacing(text, count)
    style = Style(size, WHITE, bold=True, pitch=pitch)
    first = down(baseline) - (count - 1) * style.line
    box = Box(across(x - OPTICAL_SHIFT), first - style.ascent, cx, (count + 1) * style.line)
    body = TXBODY_RE.search(sp)
    runs = flush(recolor(sized_runs(body.group(2), size), WHITE)) if body else ""
    spacing = f'<a:lnSpc><a:spcPct val="{round(pitch / 1.2 * 100000)}"/></a:lnSpc>'
    runs = re.sub(r"(<a:pPr\b[^>]*>)", rf"\1{spacing}", runs)
    return place(refill(sp, runs), box)


def _subtitle(sp: str, x: float, cx: int) -> str:
    """The subtitle placeholder without the author, whom pandoc puts under it."""
    style = Style(2000, PALE, pitch=1.2)
    text = slide_text(sp)
    style = fit(text, style, cx, smallest=1400, lines=3)
    top = down(SUBTITLE_BASELINE) - style.ascent
    box = Box(across(x), top, cx, 3 * style.line)
    paragraph = paragraph_xml(Paragraph(as_runs(text), style))
    return place(refill(sp, f"{body_properties()}<a:lstStyle/>{paragraph}"), box)


def credit_line(x: int, baseline: int, author: str, date: str) -> list[str]:
    """The author in bold and the date beside the name, on a dark slide."""
    bold = Style(AUTHOR_SIZE, WHITE, bold=True)
    shapes = [text_at("Author", x, baseline, author, bold)] if author else []
    if date:
        after = x + measure(author, bold) + points(12.75) if author else x
        shapes.append(text_at("Date", after, baseline, date, Style(AUTHOR_SIZE, MIST)))
    return shapes


def _parts(xml: str, deck: Deck) -> tuple[str | None, str, str]:
    """The subtitle placeholder without its author, the author and the date."""
    subtitle, author, date = None, "", ""
    for sp in SP_RE.findall(xml):
        if 'type="dt"' in sp:
            date = slide_text(sp).strip()
        elif 'type="subTitle"' in sp:
            body = TXBODY_RE.search(sp)
            pieces = _BREAKS_RE.split(body.group(2)) if body else []
            if len(pieces) > 1:
                author = slide_text(pieces.pop()).strip()
                subtitle = refill(sp, "<a:br/>".join(pieces))
            elif deck.meta.get("subtitle"):
                subtitle = sp
            else:
                author = slide_text(sp).strip()
    return subtitle, author, date


def draw_title(xml: str, parts: DeckParts, slide: str, deck: Deck) -> str:
    """The title slide *xml* in the deck's look."""
    side = deck.meta.get("cover-text", "left")
    if side not in TEXT_X:
        raise ComponentError(f"cover-text: {side} is unknown; use left or right")
    covered = "cover" in deck.meta
    title, x = title_shape(xml), TEXT_X[side] if covered else TEXT_X["left"]
    subtitle, author, date = _parts(xml, deck)
    # Pandoc drops the \today of the shared metadata.
    date = date or deck.meta.get("date", "")
    shapes = _cover(parts, slide, deck, side) if covered else []
    if title is not None:
        shapes.append(_title(title, x, across(TITLE_CX[side] if covered else 0.88)))
    if subtitle is not None and slide_text(subtitle).strip():
        cx = across(SUBTITLE_CX if covered else SUBTITLE_CX_ALONE)
        shapes.append(_subtitle(subtitle, x, cx))
    shapes += credit_line(across(x), down(AUTHOR_BASELINE), author, date)
    return set_background(replace_shapes(xml, shapes), TONES["night"])
