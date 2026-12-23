"""Write roboto-widths.json, so text is measured the same where the font is missing."""

from __future__ import annotations

import struct
import sys
from pathlib import Path

WIDTHS = Path(__file__).with_name("roboto-widths.json")
# Latin, then punctuation, currency, letter-like signs, arrows and mathematical operators.
RANGES = ((0x20, 0x17F), (0x2010, 0x203A), (0x20AC, 0x20AC), (0x2122, 0x2122), (0x2190, 0x2265))


def _tables(font: bytes) -> dict[str, int]:
    """The offset of every table of a TrueType file."""
    count = struct.unpack_from(">H", font, 4)[0]
    records = (struct.unpack_from(">4sIII", font, 12 + 16 * i) for i in range(count))
    return {tag.decode(): offset for tag, _, offset, _ in records}


def _glyphs(font: bytes, cmap: int) -> dict[int, int]:
    """Code point to glyph, from the font's format 4 character map."""
    count = struct.unpack_from(">H", font, cmap + 2)[0]
    starts = {struct.unpack_from(">I", font, cmap + 8 + 8 * i)[0] for i in range(count)}
    table = next(
        cmap + s for s in sorted(starts) if struct.unpack_from(">H", font, cmap + s)[0] == 4
    )
    segments = struct.unpack_from(">H", font, table + 6)[0] // 2

    def column(number: int, kind: str) -> tuple[int, ...]:
        skip = 2 if number else 0
        return struct.unpack_from(
            f">{segments}{kind}", font, table + 14 + skip + 2 * number * segments
        )

    ends, firsts, deltas, offsets = column(0, "H"), column(1, "H"), column(2, "h"), column(3, "H")
    base = table + 16 + 6 * segments
    glyphs: dict[int, int] = {}
    for index, (first, end) in enumerate(zip(firsts, ends, strict=True)):
        for code in range(first, end + 1):
            glyph = code
            if offsets[index]:
                at = base + 2 * index + offsets[index] + 2 * (code - first)
                glyph = struct.unpack_from(">H", font, at)[0]
            glyphs[code] = (glyph + deltas[index]) & 0xFFFF
    return glyphs


def advances(font: bytes) -> dict[int, int]:
    """Code point to advance width, in thousandths of an em."""
    tables = _tables(font)
    em = struct.unpack_from(">H", font, tables["head"] + 18)[0]
    count = struct.unpack_from(">H", font, tables["hhea"] + 34)[0]
    out: dict[int, int] = {}
    for code, glyph in _glyphs(font, tables["cmap"]).items():
        if glyph and any(first <= code <= last for first, last in RANGES):
            at = tables["hmtx"] + 4 * min(glyph, count - 1)
            out[code] = round(struct.unpack_from(">H", font, at)[0] * 1000 / em)
    return out


def main() -> None:
    if len(sys.argv) != 3:
        print(f"Usage: {Path(sys.argv[0]).name} <Regular.ttf> <Bold.ttf>", file=sys.stderr)
        sys.exit(2)
    regular, bold = (advances(Path(name).read_bytes()) for name in sys.argv[1:])
    rows = [f'  "{code}": [{regular[code]}, {bold[code]}]' for code in sorted(regular)]
    # One pair a line; json.dumps would take four.
    text = "{\n" + ",\n".join(rows) + "\n}\n"
    WIDTHS.write_text(text, encoding="utf-8", newline="\n")
    print(f"Wrote {len(rows)} widths to {WIDTHS}")


if __name__ == "__main__":
    main()
