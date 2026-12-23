"""The five colour schemes of a slide, one table for PowerPoint and for LaTeX."""

from __future__ import annotations

from dataclasses import dataclass


def bare_hex(value: str) -> str:
    """'#6af0ad' -> '6AF0AD'. OOXML and xcolor want bare uppercase hex."""
    return value.lstrip("#").upper()


def palette(brand: dict) -> dict[str, str]:
    """The colours of *brand* by the names the slides use; its aliases must be resolved."""
    colors = {name: bare_hex(value) for name, value in brand["colors"].items()}
    light = {name: bare_hex(pair[0]) for name, pair in brand["roles"].items()}
    dark = {name: bare_hex(pair[1]) for name, pair in brand["roles"].items()}
    return {
        "white": colors["white"],
        "soft": colors["accent_soft"],
        "accent": colors["accent"],
        "strong": colors["accent_strong"],
        "deep": colors["accent_deep"],
        "ink": colors["text_main"],
        "link": colors["link"],
        "night": dark["page"],
        "gold": light["sky_sun"],
        "muted": light["text_muted"],
        "mist": dark["text_muted"],
        "pale": dark["text"],
        "mint": light["line"],
        "forest": dark["sky_horizon"],
        "slate": dark["line"],
        "moss": dark["tint"],
        "leaf": bare_hex(brand["syntax"]["attribute"]),
        "amber": light["warning"],
        "sun": dark["warning"],
    }


@dataclass(frozen=True)
class Tone:
    """What each part of a slide is coloured on one background."""

    name: str
    background: str
    title: str
    body: str
    strong: str
    """Heads and bold words."""
    muted: str
    """The source line, axis labels and small notes."""
    figure: str
    """Large numbers and a head in the accent."""
    mark: str
    """The filled part of a figure: a bar, a dot, a finished block."""
    outline: str
    """The line round a mark or an open shape."""
    idle: str
    """A part that is there but does not matter now, at 3:1 or better."""
    line: str
    """Hairlines and grids that may recede."""
    key: str
    """The one thing that matters most, once per slide."""
    panel: str
    """A quiet fill one step off the background."""
    link: str
    """A link in running text."""
    alert: str
    """The head of a warning, readable on the background's panel."""
    dark: bool = False


# The names of palette() behind each tone, in the order of Tone's fields.
_TONE_COLORS = {
    "white": "white ink muted ink muted deep deep deep muted mint gold soft link amber",
    "soft": "soft ink muted ink muted deep deep deep muted mist gold white link amber",
    "accent": "accent ink ink ink ink deep deep deep muted strong ink soft deep amber",
    "deep": "deep white white white mint accent accent white mist leaf gold forest accent sun",
    "night": "night white mist white mist accent accent white muted slate gold moss accent sun",
}
_DARK_TONES = ("deep", "night")


def tones_of(brand: dict) -> dict[str, Tone]:
    """The five tones in the colours of *brand*, for PowerPoint and for LaTeX."""
    names = palette(brand)
    return {
        tone: Tone(tone, *(names[color] for color in colors.split()), dark=tone in _DARK_TONES)
        for tone, colors in _TONE_COLORS.items()
    }
