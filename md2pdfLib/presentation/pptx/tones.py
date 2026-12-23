"""The tones in the brand's colours, and the one way a brand colour becomes a fill."""

from __future__ import annotations

import sys
from pathlib import Path

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.pptx_common import brand_tokens  # noqa: E402
from md2pdfLib.presentation.tone_table import Tone, bare_hex, palette, tones_of  # noqa: E402

_BRAND = brand_tokens()
_COLORS = {name: bare_hex(value) for name, value in _BRAND["colors"].items()}
_PALETTE = palette(_BRAND)

WHITE, INK, NIGHT = _PALETTE["white"], _PALETTE["ink"], _PALETTE["night"]
ACCENT, STRONG, DEEP = _PALETTE["accent"], _PALETTE["strong"], _PALETTE["deep"]
PALE, MIST, GOLD = _PALETTE["pale"], _PALETTE["mist"], _PALETTE["gold"]
MUTED, MINT, SLATE = _PALETTE["muted"], _PALETTE["mint"], _PALETTE["slate"]
FOREST, PINE, MOSS = _PALETTE["forest"], _PALETTE["pine"], _PALETTE["moss"]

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
    color = bare_hex(color)
    tag, value = ("schemeClr", _SLOTS[color]) if color in _SLOTS else ("srgbClr", color)
    if alpha is None:
        return f'<a:{tag} val="{value}"/>'
    return f'<a:{tag} val="{value}"><a:alpha val="{round(alpha * 100000)}"/></a:{tag}>'


def fill(color: str, alpha: float | None = None) -> str:
    """A solid fill in a brand colour."""
    return f"<a:solidFill>{color_xml(color, alpha)}</a:solidFill>"


TONES: dict[str, Tone] = tones_of(_BRAND)
