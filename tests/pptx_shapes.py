"""Ways to look at what a component drew: its shapes, their places, their texts and lines."""

from __future__ import annotations

import re
from typing import NamedTuple

from pptx_deck import boxes, named

from md2pdfLib.presentation.pptx.drawing import Drawn
from md2pdfLib.presentation.pptx.geometry import Box, points
from md2pdfLib.presentation.pptx.typeset import NATURAL_PITCH, Style, wrap


class Text(NamedTuple):
    """One paragraph of a text box."""

    text: str
    style: Style
    before: int


def everything(drawn: Drawn) -> str:
    """All that a component drew, the shapes behind the title first."""
    return "".join((*drawn.behind, *drawn.shapes))


def shapes(xml: str, start: str) -> list[str]:
    """Every shape whose name begins with *start*."""
    found = re.findall(r"<p:(?:sp|cxnSp)>.*?</p:(?:sp|cxnSp)>", xml, re.S)
    return [shape for shape in found if f'name="{start}' in shape]


def box_of(xml: str, name: str) -> Box:
    """The frame of the shape called *name*."""
    return boxes(named(xml, name))[0]


def figures(shape: str) -> int:
    """How many polygons or lines a freeform holds."""
    return shape.count("<a:moveTo>")


def text_colors(shape: str) -> list[str]:
    """The fill of every run of a text."""
    found = re.findall(r"<a:rPr[^>]*><a:solidFill>(.*?)</a:solidFill>", shape)
    assert found
    return found


def way(xml: str, name: str) -> list[tuple[float, float]]:
    """The points of the freeform line called *name*, where they stand on the slide."""
    shape = named(xml, name)
    box, size = boxes(shape)[0], re.search(r'<a:path w="(\d+)" h="(\d+)"', shape)
    assert size
    w, h = (int(n) or 1 for n in size.groups())
    return [
        (box.x + int(x) / w * box.cx, box.y + int(y) / h * box.cy)
        for x, y in re.findall(r'<a:pt x="(-?\d+)" y="(-?\d+)"/>', shape)
    ]


def paragraphs(shape: str) -> list[Text]:
    """The paragraphs of a text box with their size and pitch."""
    out = []
    for body in re.findall(r"<a:p>.*?</a:p>", shape, re.S):
        size, pitch, before = (
            int(re.findall(pattern, body)[0])
            for pattern in (r' sz="(\d+)"', r'spcPct val="(\d+)"', r'spcPts val="(\d+)"')
        )
        style = Style(size, "", bold=' b="1"' in body, pitch=pitch / 100000 * NATURAL_PITCH)
        out.append(Text("".join(re.findall(r"<a:t>([^<]*)", body)), style, points(before / 100)))
    return out


def text_lines(xml: str, name: str) -> list[Box]:
    """The room of every single line of the text box called *name*."""
    box = box_of(xml, name)
    out, y = [], box.y
    for number, (text, style, before) in enumerate(paragraphs(named(xml, name))):
        y += before if number else 0
        for width in wrap(text, style, box.cx) or []:
            out.append(Box(box.x, y, width, style.line))
            y += style.line
    return out


def touches(line: list[tuple[float, float]], box: Box) -> bool:
    """Whether a line of points runs through *box*."""
    steps = 400
    return any(
        box.x < x1 + n / steps * (x2 - x1) < box.right
        and box.y < y1 + n / steps * (y2 - y1) < box.bottom
        for (x1, y1), (x2, y2) in zip(line, line[1:], strict=False)
        for n in range(steps + 1)
    )
