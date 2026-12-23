"""A small deck shaped like pandoc's, and short ways to write what stands on its slides."""

from __future__ import annotations

import json
import re
import struct
import zipfile
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import NamedTuple
from xml.etree import ElementTree
from xml.sax.saxutils import escape

from md2pdfLib.presentation.pptx.components import MARKER_NAME
from md2pdfLib.presentation.pptx.content import (
    Bullets,
    Heading,
    Image,
    Item,
    Prose,
    Run,
    Spec,
    Table,
)
from md2pdfLib.presentation.pptx.context import Context
from md2pdfLib.presentation.pptx.geometry import Box
from md2pdfLib.presentation.pptx.pptx_common import brand_tokens
from md2pdfLib.presentation.pptx.slides import draw_slides
from md2pdfLib.presentation.pptx.tones import theme_colors

NAMESPACES = " ".join(
    f'xmlns:{prefix}="http://schemas.openxmlformats.org/{path}/2006/{name}"'
    for prefix, path, name in (
        ("a", "drawingml", "main"),
        ("p", "presentationml", "main"),
        ("r", "officeDocument", "relationships"),
    )
)
TYPES = (
    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
    '<Default Extension="xml" ContentType="application/xml"/>'
    '<Default Extension="rels" ContentType="r"/></Types>'
)
BODY = Box(548640, 1028700, 8046720, 3600450)
TITLE, SECTION, CONTENT = "Title Slide", "Section Header", "Title and Content"
TWO = "Two Content"
MakeContext = Callable[..., Context]
_FRAME_RE = re.compile(r'<a:off x="(-?\d+)" y="(-?\d+)"/><a:ext cx="(\d+)" cy="(\d+)"/>')


# Slides


class Slide(NamedTuple):
    """One slide: its layout, the shapes on it and its extra relationships."""

    layout: str
    body: str
    attrs: dict[str, str] = {}
    rels: str = ""


def placeholder(kind: str, text: str, name: str = "Placeholder", box: Box | None = None) -> str:
    """A placeholder as pandoc writes it, one paragraph for every line of *text*."""
    frame = "<p:spPr/>"
    if box:
        frame = (
            f'<p:spPr><a:xfrm><a:off x="{box.x}" y="{box.y}"/>'
            f'<a:ext cx="{box.cx}" cy="{box.cy}"/></a:xfrm></p:spPr>'
        )
    paragraphs = "".join(
        f"<a:p><a:pPr/><a:r><a:rPr/><a:t>{escape(line)}</a:t></a:r></a:p>"
        for line in text.split("\n")
    )
    return (
        f'<p:sp><p:nvSpPr><p:cNvPr id="2" name="{name}"/><p:cNvSpPr/><p:nvPr><p:ph {kind}/>'
        f"</p:nvPr></p:nvSpPr>{frame}<p:txBody><a:bodyPr/><a:lstStyle/>{paragraphs}"
        "</p:txBody></p:sp>"
    )


def content(title: str, *specs: Spec, lead: str = "", **attrs: str) -> Slide:
    """A content slide with *lead* as its own text and *specs* as its components.

    Its heading has an identifier, as every heading that went through components.lua.
    """
    attrs.setdefault("id", re.sub(r"\W+", "-", title.lower()).strip("-") or "section")
    body = placeholder('type="title"', title) + (placeholder('idx="1"', lead) if lead else "")
    return Slide(CONTENT, body + "".join(map(marker, specs)), attrs)


def section(title: str, **attrs: str) -> Slide:
    """A section slide."""
    return Slide(SECTION, placeholder('type="title"', title), attrs)


def title_slide(title: str, subtitle: str = "", *authors: str, date: str = "") -> Slide:
    """The title slide; pandoc puts the authors under the subtitle, after two line breaks."""
    text = f"<a:r><a:rPr/><a:t>{escape(subtitle)}</a:t></a:r><a:br/><a:br/>" if subtitle else ""
    text += "<a:br />".join(f"<a:r><a:rPr/><a:t>{escape(name)}</a:t></a:r>" for name in authors)
    below = placeholder('type="subTitle" idx="1"', "x").replace(
        "<a:r><a:rPr/><a:t>x</a:t></a:r>", text
    )
    dated = placeholder('type="dt" idx="10"', date) if date else ""
    return Slide(TITLE, placeholder('type="ctrTitle"', title) + below + dated)


def contents(*chapters: tuple[str, int]) -> Slide:
    """The slide pandoc writes for ``--toc``: a link to the slide of every chapter."""
    links = "".join(
        f'<a:p><a:r><a:rPr><a:hlinkClick r:id="rId{n + 1}" action="ppaction://hlinksldjump"/>'
        f"</a:rPr><a:t>{escape(name)}</a:t></a:r></a:p>"
        for name, n in chapters
    )
    title = placeholder('type="title"', "Table of Contents")
    body = placeholder('idx="1"', "x").replace(
        "<a:p><a:pPr/><a:r><a:rPr/><a:t>x</a:t></a:r></a:p>", links
    )
    targets = "".join(
        f'<Relationship Id="rId{n + 1}" Type="x" Target="slide{n}.xml"/>' for _, n in chapters
    )
    # Without a chapter pandoc leaves the content out.
    return Slide(CONTENT, title + (body if chapters else ""), rels=targets)


def _layout(name: str) -> str:
    if name == TITLE:
        body = placeholder('type="ctrTitle"', "") + placeholder('type="subTitle" idx="1"', "")
    else:
        body = placeholder('type="title"', "") + placeholder('idx="1"', "", box=BODY)
    if name == TWO:
        left, right = BODY.columns([1, 1], 228600)
        body = placeholder('type="title"', "") + placeholder('idx="1"', "", box=left)
        body += placeholder('idx="2"', "", box=right)
    return _part("p:sldLayout", f'<p:cSld name="{name}">{_tree(body)}</p:cSld>')


def _tree(body: str) -> str:
    return (
        '<p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
        f"<p:grpSpPr/>{body}</p:spTree>"
    )


def _part(tag: str, body: str) -> str:
    return f"<{tag} {NAMESPACES}>{body}</{tag}>"


def _presentation(count: int) -> dict[str, str]:
    """The parts that name every slide of a deck of *count* slides."""
    entries = "".join(f'<p:sldId id="{255 + n}" r:id="rId{n}"/>' for n in range(1, count + 1))
    relations = "".join(
        f'<Relationship Id="rId{n}" Type="slide" Target="slides/slide{n}.xml"/>'
        for n in range(1, count + 1)
    )
    overrides = "".join(
        f'<Override PartName="/ppt/slides/slide{n}.xml" ContentType="s"/>'
        for n in range(1, count + 1)
    )
    return {
        "[Content_Types].xml": TYPES.replace("</Types>", f"{overrides}</Types>"),
        "ppt/presentation.xml": _part("p:presentation", f"<p:sldIdLst>{entries}</p:sldIdLst>"),
        "ppt/_rels/presentation.xml.rels": f"<Relationships>{relations}</Relationships>",
    }


def write_deck(path: Path, *slides: Slide) -> Path:
    """Write *slides* as a deck to *path*."""
    layouts = (TITLE, SECTION, CONTENT, TWO)
    master = placeholder('type="title"', "") + placeholder('type="body" idx="1"', "", box=BODY)
    with zipfile.ZipFile(path, "w") as z:
        for name, text in _presentation(len(slides)).items():
            z.writestr(name, text)
        z.writestr(
            "ppt/slideMasters/slideMaster1.xml",
            _part("p:sldMaster", f"<p:cSld>{_tree(master)}</p:cSld>"),
        )
        for number, name in enumerate(layouts, 1):
            z.writestr(f"ppt/slideLayouts/slideLayout{number}.xml", _layout(name))
        for number, (layout, body, attrs, rels) in enumerate(slides, 1):
            if attrs:
                comment = f"<!--Brand Slide {json.dumps(attrs)}-->"
                body = body.replace("</a:p>", f"{comment}</a:p>", 1)
            z.writestr(
                f"ppt/slides/slide{number}.xml", _part("p:sld", f"<p:cSld>{_tree(body)}</p:cSld>")
            )
            target = f"../slideLayouts/slideLayout{layouts.index(layout) + 1}.xml"
            z.writestr(
                f"ppt/slides/_rels/slide{number}.xml.rels",
                f'<Relationships><Relationship Id="rId1" Type="x" Target="{target}"/>'
                f"{rels}</Relationships>",
            )
    return path


def draw_deck(folder: Path, *slides: Slide, yml: str = "") -> Path:
    """A drawn deck whose deck.yml holds *yml* and lies beside ``photo.jpg``, 900 by 2000."""
    (folder / "deck.yml").write_text(f"title: Deck\n{yml}", encoding="utf-8")
    (folder / "photo.jpg").write_bytes(jpeg(900, 2000))
    deck = write_deck(folder / "deck.pptx", *slides)
    draw_slides(deck, folder / "deck.yml")
    return deck


def slide_xml(deck: Path, number: int = 1) -> str:
    """One slide's XML, which must parse."""
    xml = part(deck, f"ppt/slides/slide{number}.xml")
    ElementTree.fromstring(xml)
    return xml


def part(deck: Path, name: str) -> str:
    """One part of the deck as text."""
    with zipfile.ZipFile(deck) as z:
        return z.read(name).decode("utf-8")


def boxes(xml: str) -> list[Box]:
    """Every shape's frame, in source order."""
    return [Box(*map(int, found)) for found in _FRAME_RE.findall(xml)]


def named(xml: str, name: str) -> str:
    """The shape called *name*."""
    for shape in re.findall(r"<p:(?:sp|pic|cxnSp)>.*?</p:(?:sp|pic|cxnSp)>", xml, re.S):
        if f'name="{name}"' in shape:
            return shape
    raise AssertionError(f"no shape named {name}")


def png(cx: int, cy: int) -> bytes:
    """The head of a PNG, which is all the deck reads of a picture."""
    return b"\x89PNG\r\n\x1a\n" + struct.pack(">I4sII", 13, b"IHDR", cx, cy) + b"\x08\x06\0\0\0"


def jpeg(cx: int, cy: int) -> bytes:
    """The head of a JPEG: one table to skip, then the frame with the size."""
    table = struct.pack(">HH", 0xFFDB, 4) + b"\0\0"
    return b"\xff\xd8" + table + struct.pack(">HHBHH", 0xFFC0, 17, 8, cy, cx) + bytes(12)


def _luminance(color: str) -> float:
    channels = [int(color[at : at + 2], 16) / 255 for at in (0, 2, 4)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def ratio(one: str, other: str) -> float:
    """The WCAG contrast of two bare hex colours."""
    pair = _luminance(one), _luminance(other)
    return (max(pair) + 0.05) / (min(pair) + 0.05)


def contrast(color: str, background: str) -> float:
    """The WCAG contrast of an OOXML colour, theme slot or literal, on a brand colour."""
    slots = {slot: value.lstrip("#") for slot, value in theme_colors(brand_tokens()).items()}
    found = re.search(r'<a:(schemeClr|srgbClr) val="(\w+)"', color)
    assert found, color
    tag, value = found.groups()
    return ratio(slots[value] if tag == "schemeClr" else value, background)


# Components


def item(head: str, text: str = "", *marks: str, **attrs: str) -> Item:
    """A list item with its head in bold, the *marks* and *attrs* on the head."""
    span = 1 if marks or attrs else 0
    runs = [Run(head, bold=True, marks=marks, attrs=attrs, span=span)]
    return Item((*runs, Run(f" {text}")) if text else tuple(runs))


def listed(kind: str, *items: Item, **attrs: str) -> Spec:
    """A component that holds one list."""
    return Spec(kind, attrs=attrs, blocks=(Bullets(items),))


def table(kind: str, header: Iterable[str], *rows: Iterable[str], **attrs: str) -> Spec:
    """A component that holds one table of plain text."""

    def cells(texts: Iterable[str]) -> tuple[Item, ...]:
        return tuple(Item((Run(text),) if text else ()) for text in texts)

    return Spec(kind, attrs=attrs, blocks=(Table(cells(header), tuple(map(cells, rows))),))


def source(text: str) -> Spec:
    """The line at the foot of a slide."""
    return Spec("source", blocks=(Prose((Run(text),)),))


def _raw_runs(runs: Iterable[Run]) -> list[dict]:
    return [run._asdict() | {"attrs": dict(run.attrs)} for run in runs]


def _raw_image(image: Image) -> dict:
    changed = {"attrs": dict(image.attrs), "caption": _raw_runs(image.caption)}
    return {"type": "image", **image._asdict(), **changed}


def _raw_item(one: Item) -> dict:
    return {"runs": _raw_runs(one.runs), "images": [_raw_image(image) for image in one.images]}


def raw(spec: Spec) -> dict:
    """*spec* as components.lua writes it."""
    blocks = []
    for block in spec.blocks:
        match block:
            case Bullets(items, ordered):
                items = [_raw_item(one) for one in items]
                blocks.append({"type": "list", "ordered": ordered, "items": items})
            case Table(header, rows):
                cells = [[_raw_item(one) for one in row] for row in (header, *rows)]
                blocks.append({"type": "table", "header": cells[0], "rows": cells[1:]})
            case Prose(runs):
                blocks.append({"type": "text", "runs": _raw_runs(runs)})
            case Heading(level, runs):
                blocks.append({"type": "heading", "level": level, "runs": _raw_runs(runs)})
            case Image():
                blocks.append(_raw_image(block))
            case Spec():
                blocks.append(raw(block))
            case _:
                raise TypeError(f"raw() cannot write a {type(block).__name__}")
    return {
        "type": "component",
        "kind": spec.kind,
        "marks": list(spec.marks),
        "attrs": dict(spec.attrs),
        "content": blocks,
    }


def marker(spec: Spec) -> str:
    """The shape that carries *spec* through pandoc."""
    descr = escape(json.dumps(raw(spec)), {'"': "&quot;"})
    return (
        f'<p:sp><p:nvSpPr><p:cNvPr id="9700" name="{MARKER_NAME}" descr="{descr}"/>'
        "<p:cNvSpPr/><p:nvPr/></p:nvSpPr><p:spPr/></p:sp>"
    )
