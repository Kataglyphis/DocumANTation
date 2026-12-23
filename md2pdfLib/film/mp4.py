"""Read the size and the length of an MP4 or MOV film from its header."""

from __future__ import annotations

import struct
from collections.abc import Iterator
from pathlib import Path
from typing import BinaryIO, NamedTuple

from md2pdfLib.pandoc_builder import BuildError

# The boxes that hold the ones we read.
_FOLDERS = (b"moov", b"trak")


class Film(NamedTuple):
    """A film's frame size in pixels and its length in seconds."""

    cx: int
    cy: int
    seconds: float


def _boxes(file: BinaryIO, end: int) -> Iterator[tuple[bytes, bytes]]:
    """The kind and content of each header box up to *end*; the film's own data is skipped."""
    while file.tell() + 8 <= end:
        start = file.tell()
        size, kind = struct.unpack(">I4s", file.read(8))
        if size == 1:
            size = struct.unpack(">Q", file.read(8))[0]
        stop = start + size if size else end
        if stop <= start or stop > end:
            return
        if kind in _FOLDERS:
            yield from _boxes(file, stop)
        elif kind in (b"mvhd", b"tkhd"):
            yield kind, file.read(stop - file.tell())
        file.seek(stop)


def read_film(path: Path) -> Film:
    """The size and length of the film at *path*."""
    seconds, sizes = 0.0, [(0, 0)]
    with path.open("rb") as file:
        try:
            for kind, data in _boxes(file, path.stat().st_size):
                # Version 1 of a box has 64-bit times.
                long = data[0] == 1
                if kind == b"mvhd":
                    scale, length = struct.unpack_from(
                        ">IQ" if long else ">II", data, 20 if long else 12
                    )
                    seconds = length / scale
                else:
                    wide, high = struct.unpack_from(">II", data, 88 if long else 76)
                    sizes.append((wide >> 16, high >> 16))
        except (struct.error, IndexError, ZeroDivisionError) as exc:
            raise BuildError(f"{path.name} has a broken film header") from exc
    cx, cy = max(sizes)
    if not cx or not cy or not seconds:
        raise BuildError(f"{path.name} is no MP4 film with a picture")
    return Film(cx, cy, seconds)
