"""Read what components.lua wrote about a component; see docs/deck-components.md#how-it-works."""

from __future__ import annotations

import json
import sys
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from types import MappingProxyType
from typing import NamedTuple

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.drawing import ComponentError, positive  # noqa: E402

_NOTHING: Mapping[str, str] = MappingProxyType({})


class Run(NamedTuple):
    """A stretch of text in one style; *marks* and *attrs* come from a ``[bracketed]{.span}``."""

    text: str
    bold: bool = False
    code: bool = False
    italic: bool = False
    strike: bool = False
    link: str = ""
    marks: tuple[str, ...] = ()
    attrs: Mapping[str, str] = _NOTHING
    span: int = 0
    """Which span of the paragraph the run stands in, counted from 1; 0 for none."""
    color: str = ""
    """A brand colour that a component gives this run; Markdown never sets it."""


def plain(runs: Iterable[Run]) -> str:
    """The text of *runs* without its styling."""
    return "".join(run.text for run in runs)


def recolored(runs: Iterable[Run], colors: Mapping[str, str]) -> tuple[Run, ...]:
    """*runs* with those that carry a mark of *colors* in its colour."""
    return tuple(
        run._replace(color=next((colors[m] for m in run.marks if m in colors), run.color))
        for run in runs
    )


def _stripped(runs: tuple[Run, ...]) -> tuple[Run, ...]:
    """*runs* without the blanks at both ends."""
    out = [run for run in runs if run.text]
    if out:
        out[0] = out[0]._replace(text=out[0].text.lstrip(" \n"))
        out[-1] = out[-1]._replace(text=out[-1].text.rstrip(" \n"))
    return tuple(run for run in out if run.text)


@dataclass(frozen=True)
class Item:
    """A list item or a table cell: a head, the text after it and what marks it."""

    runs: tuple[Run, ...]
    images: tuple[Image, ...] = ()

    @property
    def _head_length(self) -> int:
        """How many runs open the item in bold, else how many its opening span has."""
        if not self.runs:
            return 0
        first = self.runs[0]
        opens = (lambda run: run.bold) if first.bold else (lambda run: run.span == first.span != 0)
        count = 0
        while count < len(self.runs) and opens(self.runs[count]):
            count += 1
        return count

    @property
    def head(self) -> tuple[Run, ...]:
        """The bold words, or the bracketed span, that the item opens with."""
        return _stripped(self.runs[: self._head_length])

    @property
    def body(self) -> tuple[Run, ...]:
        """What follows the head."""
        return _stripped(self.runs[self._head_length :])

    @property
    def text(self) -> str:
        """All of the item without styling."""
        return plain(self.runs).strip()

    @property
    def marks(self) -> tuple[str, ...]:
        """The classes of the span that the item opens with."""
        return self.runs[0].marks if self.runs else ()

    @property
    def attrs(self) -> Mapping[str, str]:
        """The attributes of the span that the item opens with."""
        return self.runs[0].attrs if self.runs else _NOTHING

    def marked(self, *known: str) -> str:
        """Which of *known* the item's opening span is marked with, "" for none of them."""
        for mark in self.marks:
            if mark not in known:
                raise ComponentError(f"unknown mark .{mark}; use one of {', '.join(known)}")
        return self.marks[0] if self.marks else ""


class Image(NamedTuple):
    """A picture as Markdown names it, its path relative to the deck's directory."""

    path: str
    alt: str = ""
    title: str = ""
    caption: tuple[Run, ...] = ()
    marks: tuple[str, ...] = ()
    attrs: Mapping[str, str] = _NOTHING


class Table(NamedTuple):
    """A Markdown table; every row has as many cells as *header*."""

    header: tuple[Item, ...]
    rows: tuple[tuple[Item, ...], ...]

    def texts(self) -> list[list[str]]:
        """Header and rows as plain text."""
        return [[cell.text for cell in row] for row in (self.header, *self.rows)]


class Bullets(NamedTuple):
    """A Markdown list."""

    items: tuple[Item, ...]
    ordered: bool = False


class Heading(NamedTuple):
    """A Markdown heading inside a component."""

    level: int
    runs: tuple[Run, ...]


class Prose(NamedTuple):
    """A plain paragraph."""

    runs: tuple[Run, ...]


@dataclass(frozen=True)
class Spec:
    """One component as the author wrote it."""

    kind: str
    marks: tuple[str, ...] = ()
    """The classes after the component's name."""
    attrs: Mapping[str, str] = _NOTHING
    blocks: tuple[Bullets | Table | Image | Heading | Prose | Spec, ...] = field(default=())
    """What the div holds, in source order."""

    def takes(self, *attrs: str, marks: Iterable[str] = ()) -> None:
        """Refuse an attribute or a class the component never reads: it is a typo."""
        for name, known, sign in (
            *((key, (*attrs, *_LAYOUT_ATTRS), "") for key in self.attrs),
            *((mark, tuple(marks), ".") for mark in self.marks),
        ):
            if name not in known:
                allowed = ", ".join(sign + each for each in known) or "none"
                raise ComponentError(f"does not know {sign}{name}; it takes {allowed}")

    def number(self, key: str, default: float = 1) -> float:
        """The number attribute *key* holds, refusing one no layout can use."""
        return positive(self.attrs, key, default)

    def choice(self, key: str, choices: Iterable[str]) -> str:
        """The value of attribute *key*, the first of *choices* when it is missing."""
        known = tuple(choices)
        value = self.attrs.get(key) or known[0]
        if value not in known:
            raise ComponentError(f"{key}={value} is unknown; use one of {', '.join(known)}")
        return value

    def holds(self, *types: type) -> None:
        """Refuse a block of any type but *types*, so nothing vanishes from a slide."""
        for block in self.blocks:
            if not isinstance(block, types):
                allowed = ", ".join(_NAMES[kind] for kind in types)
                raise ComponentError(f"holds only {allowed}, not {_NAMES[type(block)]}")

    def all[T](self, kind: type[T]) -> list[T]:
        """Every block of one type, in source order."""
        return [block for block in self.blocks if isinstance(block, kind)]

    def items(self) -> tuple[Item, ...]:
        """The items of the component's one list."""
        lists = self.all(Bullets)
        if len(lists) != 1:
            raise ComponentError("holds exactly one list")
        return lists[0].items

    def table(self) -> Table:
        """The component's one table."""
        tables = self.all(Table)
        if len(tables) != 1:
            raise ComponentError("holds exactly one table")
        return tables[0]

    def runs(self) -> tuple[Run, ...]:
        """All plain paragraphs as one text."""
        out: list[Run] = []
        for prose in self.all(Prose):
            out += [Run(" "), *prose.runs] if out else prose.runs
        return tuple(out)


# rows.py and components.py read these on every component.
_LAYOUT_ATTRS = ("width", "height")

_NAMES: dict[type, str] = {
    Bullets: "a list",
    Table: "a table",
    Image: "a picture",
    Heading: "a heading",
    Prose: "text",
    Spec: "a component",
}


def parse_runs(raw: Iterable[dict]) -> tuple[Run, ...]:
    """The runs of a JSON list; Lua writes an empty table as a list, hence ``dict()``."""
    return tuple(
        Run(
            r["text"],
            bool(r.get("bold")),
            bool(r.get("code")),
            bool(r.get("italic")),
            bool(r.get("strike")),
            r.get("link") or "",
            tuple(r.get("marks") or ()),
            dict(r.get("attrs") or {}),
            r.get("span") or 0,
        )
        for r in raw
    )


def _parse_image(raw: dict) -> Image:
    return Image(
        raw["path"],
        raw.get("alt", ""),
        raw.get("title", ""),
        parse_runs(raw.get("caption") or ()),
        tuple(raw.get("marks") or ()),
        dict(raw.get("attrs") or {}),
    )


def _parse_item(raw: dict) -> Item:
    return Item(
        parse_runs(raw.get("runs") or ()), tuple(map(_parse_image, raw.get("images") or ()))
    )


def _parse_block(raw: dict) -> Bullets | Table | Image | Heading | Prose | Spec:
    match raw["type"]:
        case "list":
            return Bullets(tuple(map(_parse_item, raw["items"])), bool(raw.get("ordered")))
        case "table":
            rows = tuple(tuple(map(_parse_item, row)) for row in raw["rows"])
            return Table(tuple(map(_parse_item, raw["header"])), rows)
        case "image":
            return _parse_image(raw)
        case "heading":
            return Heading(raw["level"], parse_runs(raw["runs"]))
        case "text":
            return Prose(parse_runs(raw["runs"]))
        case _:
            return parse_spec(raw)


def parse_spec(raw: dict | str) -> Spec:
    """The component that components.lua described as JSON."""
    data = json.loads(raw) if isinstance(raw, str) else raw
    return Spec(
        data["kind"],
        tuple(data.get("marks") or ()),
        dict(data.get("attrs") or {}),
        tuple(map(_parse_block, data.get("content") or ())),
    )
