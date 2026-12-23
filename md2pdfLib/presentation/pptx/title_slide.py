"""The title slide: large type on night, over the deck's cover picture when it has one."""

from __future__ import annotations

import re
import sys
from collections.abc import Mapping, Sequence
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
from md2pdfLib.presentation.pptx.films import opening_film  # noqa: E402
from md2pdfLib.presentation.pptx.frames import detector_frame, tag_box  # noqa: E402
from md2pdfLib.presentation.pptx.geometry import (  # noqa: E402
    SLIDE,
    Box,
    across,
    around,
    down,
    points,
)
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
    CAP_HEIGHT,
    NATURAL_PITCH,
    Paragraph,
    Style,
    as_runs,
    body_properties,
    em,
    fit,
    largest,
    measure,
    settled,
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
AUTHOR_SIZE, AUTHOR_MIN = 1425, 1100
# Beside text on the left the picture starts here, in the night of the slide.
COVER_X = 0.294
_BREAKS_RE = re.compile(r"(?:<a:br\s*/>\s*){2}")
_RUN_RE = re.compile(r"<a:r>.*?</a:r>|<a:br\b[^>]*/>", re.S)


def _shade(side: str) -> list[str]:
    """What darkens the picture under the text."""
    if side == "right":
        fade = gradient([(0, NIGHT, 0), (0.25, NIGHT, 0.85), (1, NIGHT, 1)])
        return [rectangle("Shade", SLIDE.share(0.44, 0, 0.56, 1), fade)]
    beside = gradient([(0, NIGHT, 1), (0.30, NIGHT, 0.72), (1, NIGHT, 0)])
    below = gradient([(0, NIGHT, 0), (1, NIGHT, 0.8)], 90)
    return [
        rectangle("Shade", SLIDE.share(COVER_X, 0, 0.73 - COVER_X, 1), beside),
        rectangle("Shade below", SLIDE.share(0, 0.667, 1, 0.333), below),
    ]


def _cover(parts: DeckParts, slide: str, deck: Deck, side: str) -> tuple[list[str], Box | None]:
    """The picture, the shade on it and the frame on what matters, and where that frame is."""
    meta = deck.meta
    picture = embed(parts, slide, deck.folder, meta["cover"])
    area = SLIDE.share(COVER_X, 0, 1 - COVER_X, 1) if side == "left" else SLIDE
    placement = picture.placed(area, focus_point(meta.get("cover-focus")))
    shapes = [placement.xml(meta.get("cover-alt", "")), *_shade(side)]
    if "cover-box" not in meta:
        return shapes, None
    marked, tag = region(meta["cover-box"], "cover-box"), meta.get("cover-tag", "")
    if not placement.shows(marked):
        raise ComponentError(
            "cover-box leaves the visible part of the cover; move cover-focus or cover-box"
        )
    frame = placement.to_slide(marked)
    outer = around(frame, tag_box(frame, tag)) if tag else frame
    return [*shapes, detector_frame(frame, tag)], outer


def _check_metadata(meta: Mapping[str, str]) -> None:
    """Refuse a key that nothing would read."""
    lonely = sorted(key for key in meta if key.startswith("cover-"))
    if lonely and "cover" not in meta:
        raise ComponentError(f"{lonely[0]}: describes the cover, and cover: is missing")
    if "cover-tag" in meta and "cover-box" not in meta:
        raise ComponentError("cover-tag: names the frame, and cover-box: is missing")


def _refuse_covered(frame: Box | None, texts: Sequence[tuple[str, Box]]) -> None:
    """Refuse a frame that runs through one of the slide's *texts*."""
    for what, text in texts:
        if frame is not None and frame.meets(text):
            raise ComponentError(f"the frame of cover-box runs through the {what}; move it")


def title_spacing(text: str, lines: int) -> tuple[float, float]:
    """The pitch and the last baseline: close, unless letters would touch the line below them."""
    return LOOSE if lines > 2 or not _DESCENDERS.isdisjoint(text) else TIGHT


def _title(sp: str, x: float, cx: int) -> tuple[str, Box]:
    """The title placeholder with its last line on a fixed baseline, and where its letters are."""
    text = slide_text(sp)

    def lines(size: int) -> list[int] | None:
        return wrap(text, Style(size, WHITE, bold=True), cx)

    def fits(size: int) -> bool:
        wrapped = lines(size)
        if not wrapped:
            return False
        pitch, baseline = title_spacing(text, len(wrapped))
        return len(wrapped) * Style(size, "", pitch=pitch).line <= down(baseline - TITLE_TOP)

    size = largest(TITLE_MAX, TITLE_MIN, fits)
    if size is None:
        raise ComponentError(f"the deck's title does not fit at {TITLE_MIN / 100:g} pt")
    wrapped = lines(size) or [0]
    pitch, baseline = title_spacing(text, len(wrapped))
    style = Style(size, WHITE, bold=True, pitch=pitch)
    first = down(baseline) - (len(wrapped) - 1) * style.line
    wide = settled([Paragraph(as_runs(text), style)], cx)
    left, top = across(x - OPTICAL_SHIFT), first - style.ascent
    body = TXBODY_RE.search(sp)
    runs = flush(recolor(sized_runs(body.group(2), size), WHITE)) if body else ""
    spacing = f'<a:lnSpc><a:spcPct val="{round(pitch / 1.2 * 100000)}"/></a:lnSpc>'
    runs = re.sub(r"(<a:pPr\b[^>]*>)", rf"\1{spacing}", runs)
    capitals = first - em(size, CAP_HEIGHT)
    letters = Box(across(x), capitals, max(wrapped), down(baseline) - capitals)
    return place(refill(sp, runs), Box(left, top, wide, (len(wrapped) + 1) * style.line)), letters


def _subtitle(sp: str, x: float, cx: int) -> tuple[str, Box]:
    """The subtitle placeholder with its links and bold words, and where its text is."""
    text = slide_text(sp)
    style = fit(text, Style(2000, PALE, pitch=1.2), cx, smallest=1400, lines=3)
    lines = wrap(text, style, cx) or [0]
    top = down(SUBTITLE_BASELINE) - style.ascent
    spacing = f'<a:spcPct val="{round(style.pitch / NATURAL_PITCH * 100000)}"/>'
    runs = "".join(match.group(0) for match in _RUN_RE.finditer(sp))
    paragraph = (
        f'<a:p><a:pPr marL="0" indent="0"><a:lnSpc>{spacing}</a:lnSpc><a:buNone/></a:pPr>'
        f"{recolor(sized_runs(runs, style.size), PALE)}</a:p>"
    )
    wide = settled([Paragraph(as_runs(text), style)], cx)
    placed = place(
        refill(sp, f"{body_properties()}<a:lstStyle/>{paragraph}"),
        Box(across(x), top, wide, 3 * style.line),
    )
    return placed, Box(across(x), top, max(lines), len(lines) * style.line)


def credit_line(x: int, baseline: int, cx: int, author: str, date: str) -> list[str]:
    """The author in bold and the date beside the name in *cx*, on a dark slide."""
    bold, plain = Style(AUTHOR_SIZE, WHITE, bold=True), Style(AUTHOR_SIZE, MIST)
    gap = points(12.75) if author and date else 0

    def fits(size: int) -> bool:
        return measure(author, bold.at(size)) + gap + measure(date, plain.at(size)) <= cx

    size = largest(AUTHOR_SIZE, AUTHOR_MIN, fits)
    if size is None:
        raise ComponentError(f"the line '{author} {date}' does not fit; shorten author: or date:")
    shapes = [text_at("Author", x, baseline, author, bold.at(size))] if author else []
    if date:
        after = x + measure(author, bold.at(size)) + gap
        shapes.append(text_at("Date", after, baseline, date, plain.at(size)))
    return shapes


def _names(fragment: str) -> str:
    """The authors, whom pandoc writes on a line each, as one list."""
    return ", ".join(filter(None, map(str.strip, slide_text(fragment).split("\n"))))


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
                author = _names(pieces.pop())
                subtitle = refill(sp, "<a:br/>".join(pieces))
            elif deck.meta.get("subtitle"):
                subtitle = sp
            else:
                author = _names(sp)
    return subtitle, author, date


def draw_title(xml: str, parts: DeckParts, slide: str, deck: Deck) -> str:
    """The title slide *xml* in the deck's look."""
    _check_metadata(deck.meta)
    side = deck.meta.get("cover-text", "left")
    if side not in TEXT_X:
        raise ComponentError(f"cover-text: {side} is unknown; use left or right")
    covered = "cover" in deck.meta
    title, x = title_shape(xml), TEXT_X[side] if covered else TEXT_X["left"]
    subtitle, author, date = _parts(xml, deck)
    # Pandoc drops the \today of the shared metadata.
    date = date or deck.meta.get("date", "")
    shapes, frame = _cover(parts, slide, deck, side) if covered else ([], None)
    texts: list[tuple[str, Box]] = []
    cx = across(TITLE_CX[side] if covered else 0.88)
    if title is not None:
        drawn, letters = _title(title, x, cx)
        shapes.append(drawn)
        texts.append(("title", letters))
    if subtitle is not None and slide_text(subtitle).strip():
        drawn, letters = _subtitle(
            subtitle, x, across(SUBTITLE_CX if covered else SUBTITLE_CX_ALONE)
        )
        shapes.append(drawn)
        texts.append(("subtitle", letters))
    _refuse_covered(frame, texts)
    shapes += credit_line(across(x), down(AUTHOR_BASELINE), cx, author, date)
    shapes += opening_film(parts, slide, deck.folder, deck.meta)
    return set_background(replace_shapes(xml, shapes), TONES["night"])
