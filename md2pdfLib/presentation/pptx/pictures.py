"""Put a picture file into the deck and place it, cropped around a focus point."""

from __future__ import annotations

import functools
import hashlib
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote
from xml.sax.saxutils import quoteattr

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.drawing import SHAPE_ID, ComponentError  # noqa: E402
from md2pdfLib.presentation.pptx.geometry import Box  # noqa: E402
from md2pdfLib.presentation.pptx.package import declare_default, relate  # noqa: E402
from md2pdfLib.presentation.pptx.pptx_common import (  # noqa: E402
    MD2PDF_ROOT,
    RECT_GEOMETRY,
    DeckParts,
)

# A photo with more pixels than this only makes the file bigger.
MAX_SIDE = 2000
JPEG_QUALITY = 88
# How far a frame may reach over the crop, as shares are written with few digits.
CROP_SLACK = 0.005
_MIME = {"jpg": "image/jpeg", "png": "image/png"}
CENTER = (0.5, 0.5)
# Office's own flag, with which a screen reader passes the picture over.
_DECORATIVE = (
    '<a:ext uri="{C183D7F6-B498-43B3-948B-1728B52AA6E4}"><adec:decorative val="1" '
    'xmlns:adec="http://schemas.microsoft.com/office/drawing/2017/decorative"/></a:ext>'
)
Region = tuple[float, float, float, float]
WHOLE: Region = (0.0, 0.0, 1.0, 1.0)


@dataclass(frozen=True)
class Picture:
    """A picture in the deck: its file name, its relationship id and its size in pixels."""

    name: str
    rel_id: str
    cx: int
    cy: int

    def fitted(self, box: Box) -> Box:
        """The largest box of the picture's own shape, centred in *box*."""
        scale = min(box.cx / self.cx, box.cy / self.cy)
        cx, cy = round(self.cx * scale), round(self.cy * scale)
        return Box(box.x + (box.cx - cx) // 2, box.y + (box.cy - cy) // 2, cx, cy)

    def placed(self, box: Box, focus: tuple[float, float] = CENTER) -> Placement:
        """The picture filling *box*, cropped so that *focus* is as central as it can be."""
        wide = min(1.0, box.cx / box.cy * self.cy / self.cx)
        high = min(1.0, box.cy / box.cx * self.cx / self.cy)
        left = min(max(0.0, focus[0] - wide / 2), 1 - wide)
        top = min(max(0.0, focus[1] - high / 2), 1 - high)
        return Placement(self, box, (left, top, wide, high))


@dataclass(frozen=True)
class Placement:
    """A picture on the slide; *window* is the shown part as x, y, width, height shares."""

    picture: Picture
    box: Box
    window: Region

    def to_slide(self, region: Region) -> Box:
        """Where a region of the original picture lies on the slide, crop included."""
        left, top, wide, high = self.window
        x, y, cx, cy = region
        return self.box.share((x - left) / wide, (y - top) / high, cx / wide, cy / high)

    def shows(self, region: Region) -> bool:
        """Whether the crop leaves all of *region* visible."""
        left, top, wide, high = self.window
        x, y, cx, cy = region
        return (
            x >= left - CROP_SLACK
            and y >= top - CROP_SLACK
            and x + cx <= left + wide + CROP_SLACK
            and y + cy <= top + high + CROP_SLACK
        )

    def xml(self, alt: str = "", *, decorative: bool = False) -> str:
        """The native picture; its file name stays in ``descr`` and ``title`` to find it by.

        A *decorative* one says nothing, as the group around it speaks for it.
        """
        left, top, wide, high = (round(value * 100000) for value in self.window)
        crop = "".join(
            f' {side}="{value}"'
            for side, value in zip(
                "ltrb", (left, top, 100000 - left - wide, 100000 - top - high), strict=True
            )
            if value > 0
        )
        name = self.picture.name
        described = quoteattr(f"{alt} ({name})" if alt and alt != name else name)
        words = f"descr={described} title={quoteattr(name)}/>"
        if decorative:
            words = f'descr=""><a:extLst>{_DECORATIVE}</a:extLst></p:cNvPr>'
        x, y, cx, cy = self.box
        return (
            f'<p:pic><p:nvPicPr><p:cNvPr id="{SHAPE_ID}" name={quoteattr(f"Picture {name}")} '
            f"{words}"
            '<p:cNvPicPr><a:picLocks noChangeAspect="1"/></p:cNvPicPr><p:nvPr/></p:nvPicPr>'
            f'<p:blipFill><a:blip r:embed="{self.picture.rel_id}"/><a:srcRect{crop}/>'
            "<a:stretch><a:fillRect/></a:stretch></p:blipFill>"
            f'<p:spPr><a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
            f"{RECT_GEOMETRY}</p:spPr></p:pic>"
        )


def shares(text: str, count: int, what: str) -> tuple[float, ...]:
    """*count* comma-separated numbers from 0 to 1, as ``focus=`` and ``box=`` hold them."""
    try:
        values = tuple(float(part) for part in text.split(","))
    except ValueError:
        values = ()
    if len(values) != count or not all(0 <= value <= 1 for value in values):
        raise ComponentError(f'{what}="{text}" needs {count} shares from 0 to 1')
    return values


def focus_point(text: str | None) -> tuple[float, float]:
    """The point that ``focus="x,y"`` names, the middle without one."""
    if not text:
        return CENTER
    x, y = shares(text, 2, "focus")
    return x, y


def region(text: str, what: str = "box") -> Region:
    """The rectangle that ``box="x,y,width,height"`` names."""
    x, y, cx, cy = shares(text, 4, what)
    return x, y, cx, cy


def pixel_size(data: bytes) -> tuple[str, int, int]:
    """(extension, width, height) of a PNG or JPEG, from its header."""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png", *struct.unpack_from(">II", data, 16)
    if data.startswith(b"\xff\xd8"):
        at = 2
        while at + 9 < len(data):
            marker, length = struct.unpack_from(">HH", data, at)
            # Every start-of-frame marker but the three that carry other tables.
            if 0xFFC0 <= marker <= 0xFFCF and marker not in (0xFFC4, 0xFFC8, 0xFFCC):
                cy, cx = struct.unpack_from(">HH", data, at + 5)
                return "jpg", cx, cy
            at += 2 + length
    raise ComponentError("a picture is a PNG or a JPEG file")


@functools.cache
def _shrunk(path: Path, digest: str) -> bytes:
    """A photo with its long side at MAX_SIDE, upright and without its camera data.

    *digest* names the file's content, as a deck draws one photo more than once.
    """
    # "convert" is a disk tool on Windows, so it counts only elsewhere.
    names = ("magick",) if sys.platform == "win32" else ("magick", "convert")
    tool = next(filter(None, map(shutil.which, names)), None)
    if tool is None:
        raise ComponentError(
            f"{path.name} has a side over {MAX_SIDE} pixels, and ImageMagick is missing"
        )
    with tempfile.TemporaryDirectory() as folder:
        small = Path(folder) / "small.jpg"
        size = f"{MAX_SIDE}x{MAX_SIDE}>"
        options = ["-auto-orient", "-resize", size, "-strip", "-quality", str(JPEG_QUALITY)]
        done = subprocess.run([tool, path, *options, small], capture_output=True, check=False)
        if done.returncode or not small.is_file():
            raise ComponentError(
                f"{path.name} cannot be made smaller: {done.stderr.decode()[:200]}"
            )
        return small.read_bytes()


def embed(parts: DeckParts, slide: str, folder: Path, source: str) -> Picture:
    """Put *source*, from the deck's *folder* or the repository's root, on *slide*, stored once."""
    name = unquote(source)
    path = next((p for p in (folder / name, MD2PDF_ROOT.parent / name) if p.is_file()), None)
    if path is None:
        raise ComponentError(f"no picture {source} in the deck's directory or the repository")
    data = path.read_bytes()
    extension, cx, cy = pixel_size(data)
    stem = re.sub(r"[^A-Za-z0-9]+", "-", path.stem).strip("-") or "picture"
    digest = hashlib.sha256(data).hexdigest()[:8]
    part = f"ppt/media/brand-{stem}-{digest}.{extension}"
    if parts.has(part):
        data = parts.added.get(part, data)
    elif extension == "jpg" and max(cx, cy) > MAX_SIDE:
        data = _shrunk(path, digest)
    _, cx, cy = pixel_size(data)
    parts.added[part] = data
    declare_default(parts, extension, _MIME[extension])
    rel_id = relate(parts, slide, "image", f"../media/{part.rsplit('/', 1)[-1]}")
    return Picture(path.name, rel_id, cx, cy)
