"""Draw a Markdown list as cards, big numbers or a flow of steps."""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path
from xml.sax.saxutils import escape

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.drawing import (  # noqa: E402
    BOLD_ADVANCE,
    GAP,
    SHAPE_ID,
    SIZE_STEP,
    Box,
    ComponentError,
    Drawn,
    Run,
    body_properties,
    group,
    line_height,
    paragraph,
    parse_runs,
    plain,
    positive,
    runs_xml,
    scheme_fill,
    wrapped_lines,
)
from md2pdfLib.presentation.pptx.pptx_common import shape  # noqa: E402

PADDING = 100584  # 0.11in
CORNER = 64008  # 0.07in
ARROW_CX = 201168  # 0.22in
MAX_COLUMNS = 4
MAX_STEPS = 6

BODY_MAX, BODY_MIN = 1500, 1100
HEAD_EXTRA = 200
NUMBER_MAX, NUMBER_MIN = 3600, 2000
HEAD_GAP = 300
# A card grows to fill the slide only this far past its text; beyond it reads as an empty box.
MAX_GROWTH = 1.3


@dataclass(frozen=True)
class Tone:
    """The theme colours of one card style."""

    fill: str
    head: str
    text: str
    code: str


TONES = {
    "plain": Tone(scheme_fill("accent6"), "accent3", "dk1", "accent3"),
    "accent": Tone(scheme_fill("accent1"), "dk1", "dk1", "accent3"),
    "dark": Tone(scheme_fill("accent3"), "accent1", "lt1", "accent1"),
    "muted": Tone(scheme_fill("dk1", 8000), "dk1", "dk1", "accent3"),
}


@dataclass(frozen=True)
class Item:
    """One list item: its bold head, its text and how it is drawn."""

    head: str
    body: tuple[Run, ...]
    tone: str = "plain"
    span: int = 1

    def height(self, head_size: int, size: int, cx: int) -> int | None:
        """The card height its text needs in *cx*, or None when a word would break."""
        usable = cx - 2 * PADDING
        head = wrapped_lines(self.head, head_size, usable, BOLD_ADVANCE)
        body = wrapped_lines(plain(self.body), size, usable)
        if head is None or body is None:
            return None
        gap = line_height(HEAD_GAP) if head and body else 0
        return head * line_height(head_size) + gap + body * line_height(size) + 2 * PADDING


def parse_items(spec: dict) -> list[Item]:
    """The items of a component *spec*, with an unknown tone or span refused."""
    items: list[Item] = []
    for raw in spec["items"]:
        tone = raw.get("tone") or "plain"
        if tone not in TONES:
            raise ComponentError(f"unknown tone .{tone}; use one of {', '.join(TONES)}")
        span = int(positive(raw, "span"))
        items.append(Item(raw.get("head", ""), parse_runs(raw["body"]), tone, span))
    return items


def _rows(items: list[Item], columns: int) -> list[list[Item]]:
    """Fill rows of *columns* units, a card taking its span."""
    rows: list[list[Item]] = [[]]
    for item in items:
        if not 1 <= item.span <= columns:
            raise ComponentError(f"card '{item.head}' spans {item.span} of {columns} columns")
        if sum(i.span for i in rows[-1]) + item.span > columns:
            rows.append([])
        rows[-1].append(item)
    return rows


def _place(rows: list[list[Item]], box: Box, columns: int) -> list[list[Box]]:
    """The box of every card, row by row, on one shared column grid."""
    row_cy = (box.cy - GAP * (len(rows) - 1)) // len(rows)
    unit = (box.cx - GAP * (columns - 1)) / columns
    placed: list[list[Box]] = []
    for number, row in enumerate(rows):
        y = box.y + number * (row_cy + GAP)
        start = 0
        boxes: list[Box] = []
        for item in row:
            x = box.x + round(start * (unit + GAP))
            boxes.append(Box(x, y, round(item.span * unit + (item.span - 1) * GAP), row_cy))
            start += item.span
        placed.append(boxes)
    return placed


def _number_size(cards: list[tuple[Item, Box]]) -> int:
    """The largest size at which every head fits on one line."""
    for size in range(NUMBER_MAX, NUMBER_MIN - 1, -SIZE_STEP):
        if all(
            wrapped_lines(i.head, size, b.cx - 2 * PADDING, BOLD_ADVANCE) == 1 for i, b in cards
        ):
            return size
    raise ComponentError(f"a number is too long: {', '.join(i.head for i, _ in cards)}")


def _fit(cards: list[tuple[Item, Box]], head_size: int | None) -> tuple[int, int, int]:
    """(head size, text size, tallest card) of the largest text that fits every card."""
    for size in range(BODY_MAX, BODY_MIN - 1, -SIZE_STEP):
        head = head_size or size + HEAD_EXTRA
        needed = [(item.height(head, size, box.cx), box.cy) for item, box in cards]
        heights = [cy for cy, limit in needed if cy is not None and cy <= limit]
        if len(heights) == len(cards):
            return head, size, max(heights)
    worst = max(cards, key=lambda c: len(plain(c[0].body)) / c[1].cx)[0]
    raise ComponentError(
        f"the text of '{worst.head or plain(worst.body)}' does not fit at "
        f"{BODY_MIN / 100:g} pt; shorten it or use fewer columns"
    )


def _card(item: Item, box: Box, head_size: int, size: int) -> str:
    """One rounded card."""
    tone = TONES[item.tone]
    paragraphs = []
    if item.head:
        head = runs_xml([Run(item.head, bold=True)], head_size, tone.head, tone.code)
        paragraphs.append(paragraph(head))
    if item.body:
        body = runs_xml(item.body, size, tone.text, tone.code)
        paragraphs.append(paragraph(body, space_before=HEAD_GAP if item.head else 0))
    adjust = min(50000, round(CORNER / min(box.cx, box.cy) * 100000))
    return shape(
        shape_id=SHAPE_ID,
        name=escape(f"Card {item.head}".strip(), {'"': "&quot;"}),
        x=box.x,
        y=box.y,
        cx=box.cx,
        cy=box.cy,
        geometry=(
            f'<a:prstGeom prst="roundRect"><a:avLst><a:gd name="adj" fmla="val {adjust}"/>'
            "</a:avLst></a:prstGeom>"
        ),
        fill=tone.fill,
        body_pr=body_properties(PADDING),
        body="".join(paragraphs) or "<a:p/>",
    )


def draw_cards(spec: dict, box: Box) -> Drawn:
    """Cards on a grid; ``stats`` turns each head into one big number."""
    items = parse_items(spec)
    stats = spec["kind"] == "stats"
    columns = int(positive(spec["attrs"], "columns", min(len(items), MAX_COLUMNS)))
    rows = _rows(items, columns)
    placed = _place(rows, box, columns)
    cards = [
        pair
        for row, boxes in zip(rows, placed, strict=True)
        for pair in zip(row, boxes, strict=True)
    ]
    head, size, needed = _fit(cards, _number_size(cards) if stats else None)
    row_cy = min(cards[0][1].cy, round(needed * MAX_GROWTH))
    shapes = [
        _card(item, card._replace(y=box.y + number * (row_cy + GAP), cy=row_cy), head, size)
        for number, (row, boxes) in enumerate(zip(rows, placed, strict=True))
        for item, card in zip(row, boxes, strict=True)
    ]
    used = len(rows) * row_cy + (len(rows) - 1) * GAP
    name = "Numbers" if stats else "Cards"
    return Drawn([group(name, box._replace(cy=used), shapes)], used)


def _arrow(x: int, middle: int) -> str:
    """The arrow between two steps, centred on *middle*."""
    return shape(
        shape_id=SHAPE_ID,
        name="Arrow",
        x=x,
        y=middle - ARROW_CX // 2,
        cx=ARROW_CX,
        cy=ARROW_CX,
        geometry='<a:prstGeom prst="rightArrow"><a:avLst/></a:prstGeom>',
        fill=scheme_fill("accent2"),
    )


def draw_flow(spec: dict, box: Box) -> Drawn:
    """Steps from left to right with an arrow between neighbours."""
    items = parse_items(spec)
    if not 2 <= len(items) <= MAX_STEPS:
        raise ComponentError(f"a flow has 2 to {MAX_STEPS} steps, not {len(items)}")
    gap = ARROW_CX + GAP
    boxes = box.columns([1] * len(items), gap)
    head, size, needed = _fit(list(zip(items, boxes, strict=True)), None)
    cy = min(box.cy, round(needed * MAX_GROWTH))
    shapes = [
        _card(item, step._replace(cy=cy), head, size)
        for item, step in zip(items, boxes, strict=True)
    ]
    shapes += [_arrow(b.x + b.cx + GAP // 2, box.y + cy // 2) for b in boxes[:-1]]
    return Drawn([group("Flow", box._replace(cy=cy), shapes)], cy)
