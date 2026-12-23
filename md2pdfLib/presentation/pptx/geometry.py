"""The slide's size, margins and boxes, shared by the template and every component."""

from __future__ import annotations

from collections.abc import Sequence
from typing import NamedTuple

EMU_PER_INCH = 914400
EMU_PER_POINT = 12700

# Pandoc's default 16:9 slide in EMU; build_reference fails loudly if it changes.
SLIDE_CX = 9144000
SLIDE_CY = 5143500


def across(share: float) -> int:
    """*share* of the slide's width, in EMU."""
    return round(share * SLIDE_CX)


def down(share: float) -> int:
    """*share* of the slide's height, in EMU."""
    return round(share * SLIDE_CY)


def points(value: float) -> int:
    """*value* points in EMU."""
    return round(value * EMU_PER_POINT)


GAP = 109728  # 0.12in between neighbours
LEFT = across(0.06)
RIGHT = across(0.94)
WIDTH = RIGHT - LEFT
CONTENT_BOTTOM = down(0.90)
FOOT_BASELINE = down(0.951)


class Box(NamedTuple):
    """A rectangle on the slide, in EMU."""

    x: int
    y: int
    cx: int
    cy: int

    @property
    def right(self) -> int:
        """The x of the right edge."""
        return self.x + self.cx

    @property
    def bottom(self) -> int:
        """The y of the lower edge."""
        return self.y + self.cy

    def columns(self, weights: Sequence[float], gap: int = GAP) -> list[Box]:
        """Split into side-by-side boxes in proportion to *weights*."""
        usable = self.cx - gap * (len(weights) - 1)
        boxes: list[Box] = []
        x = self.x
        for weight in weights:
            cx = int(usable * weight / sum(weights))
            boxes.append(Box(x, self.y, cx, self.cy))
            x += cx + gap
        return boxes

    def share(self, x: float, y: float, cx: float, cy: float) -> Box:
        """The box at these shares of this one."""
        return Box(
            self.x + round(x * self.cx),
            self.y + round(y * self.cy),
            round(cx * self.cx),
            round(cy * self.cy),
        )

    def meets(self, other: Box) -> bool:
        """Whether the two boxes share more than an edge."""
        return (
            self.x < other.right
            and other.x < self.right
            and self.y < other.bottom
            and other.y < self.bottom
        )

    def common(self, other: Box) -> Box:
        """The part both boxes share; its sides are 0 where they do not meet."""
        x, y = max(self.x, other.x), max(self.y, other.y)
        right, bottom = min(self.right, other.right), min(self.bottom, other.bottom)
        return Box(x, y, max(0, right - x), max(0, bottom - y))

    def inset(self, by: int) -> Box:
        """This box, smaller by *by* on every side."""
        return Box(self.x + by, self.y + by, self.cx - 2 * by, self.cy - 2 * by)


def around(*boxes: Box) -> Box:
    """The smallest box that holds all *boxes*."""
    x, y = min(box.x for box in boxes), min(box.y for box in boxes)
    right, bottom = max(box.right for box in boxes), max(box.bottom for box in boxes)
    return Box(x, y, right - x, bottom - y)


SLIDE = Box(0, 0, SLIDE_CX, SLIDE_CY)
