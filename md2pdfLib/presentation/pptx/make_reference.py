"""Build the brand reference.pptx at build time; a committed binary cannot be drift-checked."""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.deck_info import SECTION_LAYOUT, TITLE_LAYOUT  # noqa: E402
from md2pdfLib.presentation.pptx.fit_titles import (  # noqa: E402
    TITLE_PITCH,
    TITLE_SIZE,
    title_box,
    title_size,
)
from md2pdfLib.presentation.pptx.geometry import (  # noqa: E402
    CONTENT_BOTTOM,
    LEFT,
    RIGHT,
    SLIDE_CX,
    SLIDE_CY,
    WIDTH,
    Box,
    across,
    down,
)
from md2pdfLib.presentation.pptx.plain_text import (  # noqa: E402
    BODY_INDENT,
    BODY_PITCH,
    BODY_SIZES,
    BODY_SPACE,
)
from md2pdfLib.presentation.pptx.pptx_common import (  # noqa: E402
    LAYOUT_RE,
    MASTER_RE,
    SP_RE,
    THEME_RE,
    brand_tokens,
    layout_name,
)
from md2pdfLib.presentation.pptx.section_slide import SECTION_PITCH  # noqa: E402
from md2pdfLib.presentation.pptx.slide_xml import place, set_background  # noqa: E402
from md2pdfLib.presentation.pptx.tones import TONES, theme_colors  # noqa: E402
from md2pdfLib.presentation.pptx.typeset import NATURAL_PITCH  # noqa: E402

# Text and pictures that no component places start here, clear of a title on two lines.
PLAIN_TOP = down(0.20)
_HALF_CX = across(0.42)
_RIGHT_HALF = across(0.52)
_HEAD_CY = down(0.07)

CONTENT_BOX = Box(LEFT, PLAIN_TOP, WIDTH, CONTENT_BOTTOM - PLAIN_TOP)
_BELOW_HEAD = PLAIN_TOP + down(0.08)

# Where each layout keeps its placeholders, by the ``idx`` that a slide inherits from.
CONTENT_LAYOUTS: dict[str, dict[int, Box]] = {
    "Title and Content": {1: CONTENT_BOX},
    "Two Content": {
        1: CONTENT_BOX._replace(cx=_HALF_CX),
        2: CONTENT_BOX._replace(x=_RIGHT_HALF, cx=_HALF_CX),
    },
    "Comparison": {
        1: Box(LEFT, PLAIN_TOP, _HALF_CX, _HEAD_CY),
        2: Box(LEFT, _BELOW_HEAD, _HALF_CX, CONTENT_BOTTOM - _BELOW_HEAD),
        3: Box(_RIGHT_HALF, PLAIN_TOP, _HALF_CX, _HEAD_CY),
        4: Box(_RIGHT_HALF, _BELOW_HEAD, _HALF_CX, CONTENT_BOTTOM - _BELOW_HEAD),
    },
    "Title Only": {},
    "Content with Caption": {
        1: CONTENT_BOX._replace(x=across(0.44), cx=RIGHT - across(0.44)),
        2: CONTENT_BOX._replace(cx=across(0.34)),
    },
}
_TITLE_BOX = title_box(title_size("A title of the usual length, on one line"))


class ReferenceBuildError(Exception):
    """Raised when the branded reference deck cannot be produced."""


def _hex(value: str) -> str:
    """'#6af0ad' -> '6AF0AD'. OOXML wants bare uppercase hex."""
    return value.lstrip("#").upper()


def patch_theme_xml(xml: str, colors: dict[str, str], font: str) -> str:
    """Return *xml* in brand colours and font; a missing slot raises rather than half-brand."""
    for slot, value in colors.items():
        # dk1/lt1 ship as sysClr, the rest as srgbClr; replace either with the brand value.
        pattern = re.compile(rf"(<a:{slot}>)\s*<a:(?:sysClr|srgbClr)\b[^/]*?/>\s*(</a:{slot}>)")
        xml, count = pattern.subn(rf'\1<a:srgbClr val="{_hex(value)}"/>\2', xml)
        if count != 1:
            raise ReferenceBuildError(
                f"Expected exactly one <a:{slot}> colour slot in the theme, found {count}. "
                "Pandoc's default reference.pptx layout changed; update this patcher."
            )

    # The default theme's shadows are black, which is no brand colour.
    xml = re.sub(
        r'<a:srgbClr val="000000">(.*?)</a:srgbClr>',
        r'<a:schemeClr val="dk1">\1</a:schemeClr>',
        xml,
    )

    for role in ("majorFont", "minorFont"):
        pattern = re.compile(rf'(<a:{role}>\s*<a:latin typeface=")[^"]*(")')
        xml, count = pattern.subn(rf"\1{font}\2", xml)
        if count != 1:
            raise ReferenceBuildError(
                f"Expected exactly one <a:{role}> latin typeface, found {count}."
            )

    return xml


# Placeholders

_FLUSH = ' lIns="0" tIns="0" rIns="0" bIns="0"'
_INSET_RE = re.compile(r'\s[ltrb]Ins="\d+"')
_LST_STYLE_RE = re.compile(r"<a:lstStyle\s*/>|<a:lstStyle>.*?</a:lstStyle>", re.S)


def _placeholder(xml: str, *, kind: str = "", idx: int | None = None) -> str:
    """The ``<p:sp>`` of the placeholder with this type, or else with this ``idx``."""
    wanted = f' type="{kind}"' if kind else f' idx="{idx}"'
    for sp in SP_RE.findall(xml):
        if (found := re.search(r"<p:ph\b[^>]*>", sp)) and wanted in found.group(0):
            return sp
    raise ReferenceBuildError(f"{layout_name(xml) or 'Master'} has no placeholder with{wanted}.")


def _styled(sp: str, *, style: str = "", anchor: str = "t") -> str:
    """Placeholder *sp* without insets, its own list style replaced by *style*."""
    listed = f"<a:lstStyle>{style}</a:lstStyle>" if style else "<a:lstStyle/>"
    sp = _LST_STYLE_RE.sub(lambda _: listed, sp, count=1)

    def flush(match: re.Match[str]) -> str:
        attrs = re.sub(r'\sanchor="\w+"', "", _INSET_RE.sub("", match.group(1)))
        return f'<a:bodyPr{attrs}{_FLUSH} anchor="{anchor}"{match.group(2)}>'

    return re.sub(r"<a:bodyPr\b([^>]*?)(/?)>", flush, sp, count=1)


def _spacing(pitch: float) -> str:
    return f'<a:lnSpc><a:spcPct val="{round(pitch / NATURAL_PITCH * 100000)}"/></a:lnSpc>'


def _level_one(size: int, *, pitch: float, bold: bool = True) -> str:
    """The first level of a placeholder without a bullet."""
    weight = 1 if bold else 0
    return (
        f'<a:lvl1pPr marL="0" indent="0" algn="l">{_spacing(pitch)}<a:buNone/>'
        f'<a:defRPr sz="{size}" b="{weight}" cap="none"/></a:lvl1pPr>'
    )


# Master and layouts


def _title_style(xml: str) -> str:
    """The master's title style: bold, left, two lines close together."""
    xml, count = re.subn(
        r'(<p:titleStyle>\s*<a:lvl1pPr\b[^>]*?) algn="\w+"([^>]*>)(.*?<a:defRPr) sz="\d+"',
        rf'\1 algn="l"\2{_spacing(TITLE_PITCH)}\3 sz="{TITLE_SIZE}" b="1"',
        xml,
        count=1,
        flags=re.S,
    )
    if count != 1:
        raise ReferenceBuildError("The slide master has no title style to set.")
    return xml


def _body_style(xml: str) -> str:
    """The master's bullets: hanging by one indent a level, in the deep accent."""
    found = re.search(r"<p:bodyStyle>.*?</p:bodyStyle>", xml, re.S)
    if found is None:
        raise ReferenceBuildError("The slide master has no body style to set.")
    space = f'<a:spcBef><a:spcPts val="{BODY_SPACE * 100}"/></a:spcBef>'
    bullet = '<a:buClr><a:schemeClr val="tx2"/></a:buClr>'

    def level(match: re.Match[str]) -> str:
        depth = int(match.group(1)) - 1
        size = BODY_SIZES[min(depth, len(BODY_SIZES) - 1)]
        text = re.sub(r'\bmarL="\d+"', f'marL="{(depth + 1) * BODY_INDENT}"', match.group(0))
        text = re.sub(r'\bindent="-?\d+"', f'indent="-{BODY_INDENT}"', text)
        text = re.sub(r"<a:spcBef>.*?</a:spcBef>", _spacing(BODY_PITCH) + space + bullet, text)
        return re.sub(r'(<a:defRPr\b[^>]*?) sz="\d+"', rf'\1 sz="{size}"', text)

    style = re.sub(r"<a:lvl(\d)pPr\b.*?</a:lvl\1pPr>", level, found.group(0), flags=re.S)
    return xml.replace(found.group(0), style, 1)


def patch_master(xml: str) -> str:
    """The title and body that every layout inherits."""
    title, body = _placeholder(xml, kind="title"), _placeholder(xml, kind="body")
    xml = xml.replace(title, place(_styled(title), _TITLE_BOX), 1)
    xml = xml.replace(body, place(_styled(body), CONTENT_BOX), 1)
    return _body_style(_title_style(xml))


def patch_title_slide_layout(xml: str) -> str:
    """The title slide on night; title_slide.py places its text over the deck's cover."""
    title, subtitle = _placeholder(xml, kind="ctrTitle"), _placeholder(xml, kind="subTitle")
    box = Box(LEFT, down(0.30), WIDTH, down(0.36))
    styled = _styled(title, style=_level_one(6000, pitch=1.0), anchor="b")
    xml = xml.replace(title, place(styled, box), 1)
    box = Box(LEFT, down(0.70), across(0.5), down(0.16))
    styled = _styled(subtitle, style=_level_one(2000, pitch=1.2, bold=False))
    xml = xml.replace(subtitle, place(styled, box), 1)
    return set_background(xml, TONES["night"])


def patch_section_header_layout(xml: str) -> str:
    """A section on deep green; section_slide.py adds the number, the sentence and the picture."""
    title, body = _placeholder(xml, kind="title"), _placeholder(xml, kind="body")
    styled = _styled(title, style=_level_one(4200, pitch=SECTION_PITCH), anchor="b")
    xml = xml.replace(title, place(styled, Box(LEFT, down(0.56), WIDTH, down(0.32))), 1)
    styled = _styled(body, style=_level_one(1700, pitch=1.2, bold=False))
    xml = xml.replace(body, place(styled, Box(LEFT, down(0.89), WIDTH, down(0.06))), 1)
    return set_background(xml, TONES["deep"])


def patch_content_layout(xml: str, boxes: dict[int, Box]) -> str:
    """A content slide: the master's title, and the placeholders in *boxes* by their ``idx``."""
    title = _placeholder(xml, kind="title")
    xml = xml.replace(title, place(_styled(title), _TITLE_BOX), 1)
    for idx, box in boxes.items():
        sp = _placeholder(xml, idx=idx)
        # A "body" placeholder is a head or a note beside the content, so it has no bullet.
        head = ' type="body"' in sp
        style = _level_one(1600, pitch=1.2, bold=box.cy <= _HEAD_CY) if head else ""
        xml = xml.replace(sp, place(_styled(sp, style=style), box), 1)
    return xml


def default_reference_pptx(dest: Path) -> None:
    """Ask pandoc for its own default reference deck."""
    try:
        data = subprocess.run(
            ["pandoc", "--print-default-data-file", "reference.pptx"],
            check=True,
            capture_output=True,
        ).stdout
    except (subprocess.CalledProcessError, FileNotFoundError) as exc:
        raise ReferenceBuildError(f"Could not read pandoc's default reference.pptx: {exc}") from exc
    dest.write_bytes(data)


def _read_default_parts(output: Path) -> dict[str, bytes]:
    """Every part of pandoc's default deck, fetched beside *output* and removed again."""
    output.parent.mkdir(parents=True, exist_ok=True)
    source = output.with_suffix(".default.pptx")
    default_reference_pptx(source)
    try:
        with zipfile.ZipFile(source) as src:
            return {i.filename: src.read(i.filename) for i in src.infolist()}
    finally:
        source.unlink(missing_ok=True)


def _patch_themes(parts: dict[str, bytes], brand: dict) -> None:
    """Brand every theme part; the notes master has its own."""
    colors = theme_colors(brand)
    font = brand["fonts"]["main"]
    themes = [name for name in parts if THEME_RE.fullmatch(name)]
    if not themes:
        raise ReferenceBuildError("No ppt/theme/*.xml found in pandoc's reference.pptx.")
    for name in themes:
        parts[name] = patch_theme_xml(parts[name].decode("utf-8"), colors, font).encode("utf-8")


def _assert_slide_size(parts: dict[str, bytes]) -> None:
    """Every patcher positions in SLIDE_CX/CY, so a changed slide size must fail here."""
    pres = parts["ppt/presentation.xml"].decode("utf-8")
    size = re.search(r'<p:sldSz cx="(\d+)" cy="(\d+)"', pres)
    if not size or (int(size.group(1)), int(size.group(2))) != (SLIDE_CX, SLIDE_CY):
        raise ReferenceBuildError(
            f"Slide size changed (expected {SLIDE_CX}x{SLIDE_CY}, "
            f"got {size.groups() if size else 'none'}); update the layout patchers."
        )


def _patch_masters(parts: dict[str, bytes]) -> None:
    """Set the title and body of every slide master."""
    masters = [name for name in parts if MASTER_RE.fullmatch(name)]
    if not masters:
        raise ReferenceBuildError("No slide master found in pandoc's reference.pptx.")
    for name in masters:
        parts[name] = patch_master(parts[name].decode("utf-8")).encode("utf-8")


def _patch_layouts(parts: dict[str, bytes]) -> set[str]:
    """Patch the layouts pandoc selects by name and return the names patched."""
    seen: set[str] = set()
    for name in sorted(parts):
        if not LAYOUT_RE.fullmatch(name):
            continue
        xml = parts[name].decode("utf-8")
        layout = layout_name(xml)
        if layout == TITLE_LAYOUT:
            xml = patch_title_slide_layout(xml)
        elif layout == SECTION_LAYOUT:
            xml = patch_section_header_layout(xml)
        elif layout in CONTENT_LAYOUTS:
            xml = patch_content_layout(xml, CONTENT_LAYOUTS[layout])
        else:
            continue
        seen.add(layout)
        parts[name] = xml.encode("utf-8")
    return seen


def build_reference(output: Path, brand: dict | None = None) -> Path:
    """Write a brand-themed reference deck to *output*."""
    parts = _read_default_parts(output)
    _patch_themes(parts, brand if brand is not None else brand_tokens())
    _assert_slide_size(parts)
    _patch_masters(parts)
    # Layouts are found by the names pandoc selects them with, never by file number.
    missing = {TITLE_LAYOUT, SECTION_LAYOUT, *CONTENT_LAYOUTS} - _patch_layouts(parts)
    if missing:
        raise ReferenceBuildError(
            f"Layouts not found in pandoc's reference.pptx: {sorted(missing)}. "
            "Pandoc's default deck changed; update this patcher."
        )
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as out:
        for name, payload in parts.items():
            out.writestr(name, payload)
    return output


def main() -> None:
    if len(sys.argv) != 2:
        print(f"Usage: {Path(sys.argv[0]).name} <output.pptx>", file=sys.stderr)
        sys.exit(2)
    if shutil.which("pandoc") is None:
        print("Error: pandoc is not on PATH.", file=sys.stderr)
        sys.exit(1)
    try:
        out = build_reference(Path(sys.argv[1]).resolve())
    except ReferenceBuildError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)
    print(f"Wrote brand-themed reference deck: {out}")


if __name__ == "__main__":
    main()
