"""Short ways to write a slide of photos, bands and rows, and to find what stands on it."""

from __future__ import annotations

import re
from pathlib import Path

from pptx_deck import boxes, item, jpeg, listed, named, png

from md2pdfLib.presentation.pptx.content import Bullets, Image, Item, Run, Spec
from md2pdfLib.presentation.pptx.geometry import Box

TEXT = listed("points", item("A", "text"), item("B", "text"), columns="1")


def write_pictures(folder: Path) -> None:
    """A high photo and a still of a film in *folder*."""
    (folder / "photo.jpg").write_bytes(jpeg(900, 2000))
    (folder / "still.png").write_bytes(png(1920, 1080))


def photo(
    *frames: Item, path: str = "photo.jpg", caption: str = "A line", alt: str = "", **attrs: str
) -> Spec:
    """A photo component with *frames* on it."""
    runs = (Run(caption),) if caption else ()
    image = Image(path, caption, caption=runs, attrs={"alt": alt} if alt else {})
    return Spec("photo", attrs=attrs, blocks=(image, *([Bullets(frames)] if frames else [])))


def mark(name: str, box: str, *marks: str) -> Item:
    """The item that draws the frame *name* on *box* of the picture."""
    return Item((Run(name, marks=marks, attrs={"box": box}, span=1),))


def row(*specs: Spec, **attrs: str) -> Spec:
    """Components beside each other."""
    return Spec("row", attrs=attrs, blocks=specs)


def band(*specs: Spec, **attrs: str) -> Spec:
    """Components on a ground of their own."""
    return Spec("band", attrs=attrs, blocks=specs)


def one(xml: str, name: str) -> Box:
    """The frame of the shape called *name*."""
    return boxes(named(xml, name))[0]


def picture(xml: str) -> Box:
    """The frame of the only picture."""
    found = re.findall(r"<p:pic>.*?</p:pic>", xml, re.S)
    assert len(found) == 1
    return boxes(found[0])[0]


def texts(xml: str) -> list[str]:
    """Every shape that is no picture; the page number is the last one."""
    return re.findall(r"<p:sp>.*?</p:sp>", xml, re.S)


def title(xml: str) -> Box:
    """The frame of the slide's title."""
    return boxes(next(sp for sp in texts(xml) if 'type="title"' in sp))[0]


def text_color(shape: str) -> str:
    """The colour of the first words of *shape*."""
    return re.findall(r"<a:rPr[^>]*><a:solidFill>(.*?)</a:solidFill>", shape)[0]


def text_size(shape: str) -> int:
    """The size of the first words of *shape*, in hundredths of a point."""
    return int(re.findall(r'<a:rPr[^>]* sz="(\d+)"', shape)[0])
