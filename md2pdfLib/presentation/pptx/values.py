"""Numbers as their author wrote them, for every component that draws them to scale."""

from __future__ import annotations

import re
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import NamedTuple

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.drawing import ComponentError  # noqa: E402

_BLANK = {"", "-", "–", "—", "n/a"}
_NUMBER_RE = re.compile(r"(?:\d{1,3}(,\d{3})+|\d+)(?:\.(\d+))?")
# These stand before their number, all other units behind it.
_CURRENCIES = "$€£¥"
_AMOUNT_RE = re.compile(rf"(?P<number>{_NUMBER_RE.pattern})\s*(?P<unit>\D+)")
_NAMED_RE = re.compile(rf"(?P<number>{_NUMBER_RE.pattern})(?:,\s*(?P<name>\S.*))?")
_BYTES = {"B": 1.0, "kB": 1e3, "KB": 1e3, "MB": 1e6, "GB": 1e9, "TB": 1e12}


class Value(NamedTuple):
    """One number and how its author wrote it."""

    number: float
    text: str

    def with_unit(self, unit: str) -> str:
        """The number as text, with *unit* where a reader expects it."""
        if unit in _CURRENCIES:
            return f"{unit}{self.text}"
        return f"{self.text} {unit}".rstrip()

    def number_format(self, unit: str = "") -> str:
        """The Excel format that shows the number as it was written, with *unit*."""
        found = _NUMBER_RE.fullmatch(self.text)
        grouped, decimals = found.groups() if found else (None, None)
        whole = "#,##0" if grouped else "0"
        code = f"{whole}.{'0' * len(decimals)}" if decimals else whole
        if not unit:
            return code
        # A quote ends the literal text, so it stands outside, escaped by a backslash.
        literal = (unit if unit in _CURRENCIES else f" {unit}").replace('"', '"\\""')
        return f'"{literal}"{code}' if unit in _CURRENCIES else f'{code}"{literal}"'


def _number(text: str) -> float:
    return float(text.replace(",", ""))


def parse_value(cell: str) -> Value | None:
    """A table cell as a number, or None for a gap."""
    text = cell.strip()
    if text.lower() in _BLANK:
        return None
    if re.match(r"[-−]\s*\d", text):
        raise ComponentError(f"cell '{cell}' is negative, but a length starts at zero")
    if not _NUMBER_RE.fullmatch(text):
        raise ComponentError(f"cell '{cell}' is no number; put the unit in unit=")
    return Value(_number(text), text)


def amount(cell: str, name: str) -> Value:
    """The number of *cell*, refusing a gap or a zero, which would have no size."""
    value = parse_value(cell)
    if value is None or not value.number:
        raise ComponentError(f"'{name}' needs a number above zero, not '{cell}'")
    return value


def in_full(number: float) -> str:
    """A calculated *number* in full, its thousands apart as an author writes them."""
    return f"{number:,.6f}".rstrip("0").rstrip(".")


def times(large: str, small: str) -> float | None:
    """How often the amount *small* goes into *large*, None when their units do not compare."""
    much, little = (_AMOUNT_RE.fullmatch(text.strip()) for text in (large, small))
    if not much or not little:
        return None
    units = [each["unit"] for each in (much, little)]
    if units[0] != units[1] and not _BYTES.keys() >= set(units):
        return None
    of, by = (_BYTES.get(unit, 1.0) for unit in units)
    return _number(much["number"]) * of / (amount(little["number"], small).number * by)


def named_value(text: str, key: str) -> tuple[Value, str]:
    """The number and the name that ``key="13, At rest"`` holds; the name may be missing."""
    found = _NAMED_RE.fullmatch(text.strip())
    if found is None:
        raise ComponentError(
            f'{key}="{text}" needs a number, a comma and its name, as in {key}="13, At rest"; '
            "the unit belongs into unit="
        )
    return amount(found["number"], f"{key}="), found["name"] or ""


def chosen(text: str, names: Sequence[str], key: str = "highlight") -> frozenset[str]:
    """The rows that attribute *key* names, one name with commas or several between them."""
    wanted = ({text} if text in names else {name.strip() for name in text.split(",")}) - {""}
    if unknown := wanted - set(names):
        raise ComponentError(f"{key} names no row of the figure: {', '.join(sorted(unknown))}")
    return frozenset(wanted)
