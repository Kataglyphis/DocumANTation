"""The five colour schemes of a slide, and the one way a brand colour becomes a fill."""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.pptx_common import brand_tokens  # noqa: E402


def _hex(value: str) -> str:
    """'#6af0ad' -> '6AF0AD'. OOXML wants bare uppercase hex."""
    return value.lstrip("#").upper()


_BRAND = brand_tokens()
_COLORS = {name: _hex(value) for name, value in _BRAND["colors"].items()}
_LIGHT = {name: _hex(pair[0]) for name, pair in _BRAND["roles"].items()}
_DARK = {name: _hex(pair[1]) for name, pair in _BRAND["roles"].items()}

WHITE = _COLORS["white"]
SOFT = _COLORS["accent_soft"]
ACCENT = _COLORS["accent"]
STRONG = _COLORS["accent_strong"]
DEEP = _COLORS["accent_deep"]
INK = _COLORS["text_main"]
NIGHT = _DARK["page"]
GOLD = _LIGHT["sky_sun"]
MUTED = _LIGHT["text_muted"]
MIST = _DARK["text_muted"]
PALE = _DARK["text"]
MINT = _LIGHT["line"]
FOREST = _DARK["sky_horizon"]
SLATE = _DARK["line"]
MOSS = _DARK["tint"]
PINE = _DARK["sky_zenith"]

# The brand palette behind each Office theme slot; accent1 drives new shapes.
SLOT_COLORS = {
    "dk1": "text_main",
    "lt1": "white",
    "dk2": "accent_deep",
    "lt2": "surface_soft",
    "accent1": "accent",
    "accent2": "accent_strong",
    "accent3": "accent_deep",
    "accent4": "link",
    "accent5": "link_hover",
    "accent6": "accent_soft",
    "hlink": "link",
    "folHlink": "link_active",
}
# An accent slot wins over dk2, so a figure recolours with the accents in PowerPoint.
_SLOTS = {
    _COLORS[name]: slot
    for slot, name in SLOT_COLORS.items()
    if slot not in ("dk2", "hlink", "folHlink")
}


def theme_colors(brand: dict) -> dict[str, str]:
    """The twelve theme slots with the colours of *brand*."""
    return {slot: brand["colors"][name] for slot, name in SLOT_COLORS.items()}


def color_xml(color: str, alpha: float | None = None) -> str:
    """A brand colour as a theme slot where one holds it; *alpha* from 0 to 1."""
    color = _hex(color)
    tag, value = ("schemeClr", _SLOTS[color]) if color in _SLOTS else ("srgbClr", color)
    if alpha is None:
        return f'<a:{tag} val="{value}"/>'
    return f'<a:{tag} val="{value}"><a:alpha val="{round(alpha * 100000)}"/></a:{tag}>'


def fill(color: str, alpha: float | None = None) -> str:
    """A solid fill in a brand colour."""
    return f"<a:solidFill>{color_xml(color, alpha)}</a:solidFill>"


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
    dark: bool = False


TONES = {
    tone.name: tone
    for tone in (
        Tone("white", WHITE, INK, MUTED, INK, MUTED, DEEP, DEEP, DEEP, MUTED, MINT, GOLD, SOFT),
        Tone("soft", SOFT, INK, MUTED, INK, MUTED, DEEP, DEEP, DEEP, MUTED, MIST, GOLD, WHITE),
        Tone("accent", ACCENT, INK, INK, INK, INK, DEEP, DEEP, DEEP, MUTED, STRONG, INK, STRONG),
        Tone(
            "deep",
            DEEP,
            WHITE,
            WHITE,
            WHITE,
            MINT,
            ACCENT,
            ACCENT,
            WHITE,
            MIST,
            PINE,
            GOLD,
            FOREST,
            dark=True,
        ),
        Tone(
            "night",
            NIGHT,
            WHITE,
            MIST,
            WHITE,
            MIST,
            ACCENT,
            ACCENT,
            WHITE,
            MUTED,
            SLATE,
            GOLD,
            MOSS,
            dark=True,
        ),
    )
}
