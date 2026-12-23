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

from md2pdfLib.presentation.pptx.pptx_common import (  # noqa: E402
    FLUSH_CENTERED_BODY,
    LAYOUT_RE,
    MASTER_RE,
    MD2PDF_ROOT,
    SP_RE,
    THEME_RE,
    USER_DRAWN,
    append_shapes,
    brand_tokens,
    declare_extension,
    geometry_of,
    layout_name,
    shape,
)

# The beamer title image; relative to the md2pdf root's parent, so host and container agree.
TITLE_BG_IMAGE = MD2PDF_ROOT.parent / "data/presentation/images/title-background.jpg"
TITLE_BG_REL_ID = "rIdBrandTitleBg"
TITLE_BG_MEDIA = "ppt/media/brandTitleBg.jpg"

# Pandoc's default 16:9 slide in EMU; build_reference fails loudly if it changes.
SLIDE_CX = 9144000
SLIDE_CY = 5143500

# The slanted title wedge; a test recomputes the srcRect crop from the image, so it cannot drift.
WEDGE_X = 5669280  # 62% across
WEDGE_CX = SLIDE_CX - WEDGE_X
WEDGE_SLANT = 25000  # left-edge slant, in 1/100000 of the wedge width
WEDGE_EDGE_EMU = 91440  # accent sliver peeking out along the slanted edge
TITLE_BG_SRCRECT_T = 8000
TITLE_BG_SRCRECT_B = 25390

# Layouts that get beamer's accent separator rule under the title.
SEPARATOR_LAYOUTS = (
    "Title and Content",
    "Two Content",
    "Comparison",
    "Title Only",
    "Content with Caption",
)
SEPARATOR_HEIGHT_EMU = 27432  # 0.03in, ~2.2pt -- a rule, not a banner

# The beamer footline; author and title come from the metadata file that feeds pandoc.
FOOTLINE_HEIGHT_EMU = 228600  # 0.238in
FOOTLINE_ACCENT_CX = 914400  # 1in accent block, right-aligned
FOOTLINE_Y = SLIDE_CY - FOOTLINE_HEIGHT_EMU
PRESENTATION_METADATA = MD2PDF_ROOT / "presentation/pandoc/metadata.yml"


class ReferenceBuildError(Exception):
    """Raised when the branded reference deck cannot be produced."""


def brand_theme_colors(brand: dict) -> dict[str, str]:
    """Map brand tokens onto the twelve Office theme colour slots; accent1 drives shapes."""
    colors = brand["colors"]
    return {
        "dk1": colors["text_main"],
        "lt1": colors["white"],
        "dk2": colors["accent_deep"],
        "lt2": colors["surface_soft"],
        "accent1": colors["accent"],
        "accent2": colors["accent_strong"],
        "accent3": colors["accent_deep"],
        "accent4": colors["link"],
        "accent5": colors["link_hover"],
        "accent6": colors["accent_soft"],
        "hlink": colors["link"],
        "folHlink": colors["link_active"],
    }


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


def _insert_bg(xml: str, bg: str) -> str:
    """Insert a <p:bg> as the first child of <p:cSld> (schema-required slot)."""
    new, count = re.subn(r"(<p:cSld[^>]*>)", rf"\1{bg}", xml, count=1)
    if count != 1:
        raise ReferenceBuildError("Layout has no <p:cSld> element to carry a background.")
    return new


def _sp_span(xml: str, ph_type: str) -> tuple[int, int]:
    """Return (start, end) of the <p:sp> block holding placeholder *ph_type*."""
    for m in SP_RE.finditer(xml):
        if f'<p:ph type="{ph_type}"' in m.group(0):
            return m.span()
    raise ReferenceBuildError(f'Layout has no "{ph_type}" placeholder to patch.')


def _style_placeholder_text(
    xml: str,
    ph_type: str,
    *,
    scheme: str | None = None,
    bold: bool = False,
    small_caps: bool = False,
    align_left: bool = False,
    align_center: bool = False,
    size_hundredths: int | None = None,
    anchor_center: bool = False,
) -> str:
    """Replace a placeholder's whole level-1 list style; unset properties inherit the master."""
    start, end = _sp_span(xml, ph_type)
    block = xml[start:end]
    attrs = (
        (f' sz="{size_hundredths}"' if size_hundredths else "")
        + (' b="1"' if bold else "")
        + (' cap="small"' if small_caps else "")
    )
    fill = f'<a:solidFill><a:schemeClr val="{scheme}"/></a:solidFill>' if scheme else ""
    algn = ' algn="l"' if align_left else (' algn="ctr"' if align_center else "")
    lvl = f"<a:lvl1pPr{algn}><a:defRPr{attrs}>{fill}</a:defRPr></a:lvl1pPr>"
    style = f"<a:lstStyle>{lvl}</a:lstStyle>"
    if "<a:lstStyle/>" in block:
        patched = block.replace("<a:lstStyle/>", style, 1)
    elif "<a:lstStyle>" in block:
        patched = re.sub(r"<a:lstStyle>.*?</a:lstStyle>", style, block, count=1, flags=re.S)
    else:
        raise ReferenceBuildError(f'"{ph_type}" has no <a:lstStyle> to style.')
    if anchor_center:
        patched = re.sub(r"<a:bodyPr(?![^>]*anchor)", '<a:bodyPr anchor="ctr"', patched, count=1)
    return xml[:start] + patched + xml[end:]


def _set_placeholder_xfrm(xml: str, ph_type: str, x: int, y: int, cx: int, cy: int) -> str:
    """Move/size a placeholder by replacing (or inserting) its <a:xfrm>."""
    start, end = _sp_span(xml, ph_type)
    block = xml[start:end]
    xfrm = f'<a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
    if "<a:xfrm>" in block:
        patched = re.sub(r"<a:xfrm>.*?</a:xfrm>", xfrm, block, count=1, flags=re.S)
    elif "<p:spPr/>" in block:
        patched = block.replace("<p:spPr/>", f"<p:spPr>{xfrm}</p:spPr>", 1)
    elif "<p:spPr>" in block:
        patched = block.replace("<p:spPr>", f"<p:spPr>{xfrm}", 1)
    else:
        raise ReferenceBuildError(f'"{ph_type}" has no <p:spPr> to position.')
    return xml[:start] + patched + xml[end:]


def _append_shape(xml: str, shape_xml: str) -> str:
    """Add one shape to a layout's shape tree, raising when it has none."""
    patched = append_shapes(xml, [shape_xml])
    if patched is None:
        raise ReferenceBuildError("Layout has no <p:spTree> to receive a shape.")
    return patched


def _rect(shape_id: int, name: str, x: int, y: int, cx: int, cy: int, fill: str) -> str:
    """A plain filled rectangle: the separator rules and the footline blocks."""
    return shape(shape_id=shape_id, name=name, x=x, y=y, cx=cx, cy=cy, fill=fill, nv_pr=USER_DRAWN)


def deck_metadata(override: Path | None = None) -> dict[str, str]:
    """Author and title for the footline, *override* winning; both are single-line scalars."""
    out: dict[str, str] = {}
    for source in (PRESENTATION_METADATA, override):
        if source is None or not source.is_file():
            continue
        text = source.read_text("utf-8")
        for key in ("author", "title"):
            if m := re.search(rf"^{key}:\s*([\"']?)(\S.*?)\1\s*$", text, re.M):
                out[key] = m.group(2)
    return out


def _text_shape(
    shape_id: int,
    name: str,
    x: int,
    y: int,
    cx: int,
    cy: int,
    text: str,
    scheme: str,
    *,
    align: str = "l",
) -> str:
    """A borderless, fill-less text shape for footline labels."""
    safe = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    paragraph = (
        f'<a:p><a:pPr algn="{align}"/>'
        f'<a:r><a:rPr lang="en-US" sz="900"><a:solidFill><a:schemeClr val="{scheme}"/>'
        f"</a:solidFill></a:rPr><a:t>{safe}</a:t></a:r></a:p>"
    )
    return shape(
        shape_id=shape_id,
        name=name,
        x=x,
        y=y,
        cx=cx,
        cy=cy,
        nv_pr=USER_DRAWN,
        body_pr=FLUSH_CENTERED_BODY,
        body=paragraph,
    )


def _wedge(shape_id: int, name: str, x: int, fill: str) -> str:
    """A full-height quad whose left edge slants -- the beamer title wedge."""
    geometry = (
        "<a:custGeom><a:avLst/><a:gdLst/><a:ahLst/><a:cxnLst/>"
        '<a:rect l="0" t="0" r="100000" b="100000"/>'
        f'<a:pathLst><a:path w="100000" h="100000"><a:moveTo><a:pt x="{WEDGE_SLANT}" y="0"/>'
        '</a:moveTo><a:lnTo><a:pt x="100000" y="0"/></a:lnTo>'
        '<a:lnTo><a:pt x="100000" y="100000"/></a:lnTo>'
        '<a:lnTo><a:pt x="0" y="100000"/></a:lnTo><a:close/></a:path></a:pathLst>'
        "</a:custGeom>"
    )
    return shape(
        shape_id=shape_id,
        name=name,
        x=x,
        y=0,
        cx=WEDGE_CX,
        cy=SLIDE_CY,
        geometry=geometry,
        fill=fill,
        nv_pr=USER_DRAWN,
    )


def _title_geometry(layout_xml: str, master_xml: str) -> tuple[int, int, int, int]:
    """(x, y, cx, cy) of the title placeholder, from the master when the layout inherits it."""
    for xml in (layout_xml, master_xml):
        try:
            start, end = _sp_span(xml, "title")
        except ReferenceBuildError:
            continue
        geometry = geometry_of(xml[start:end])
        if geometry is not None:
            return geometry
    raise ReferenceBuildError("No title geometry found in layout or master.")


def patch_title_slide_layout(xml: str) -> str:
    """The beamer title page: white, title over an accent rule, image in a slanted wedge."""
    bg = (
        '<p:bg><p:bgPr><a:solidFill><a:schemeClr val="lt1"/></a:solidFill>'
        "<a:effectLst/></p:bgPr></p:bg>"
    )
    xml = _insert_bg(xml, bg)

    # The image quad sits shifted right on an accent quad, leaving an accent sliver on the slant.
    accent_fill = '<a:solidFill><a:schemeClr val="accent1"/></a:solidFill>'
    image_fill = (
        f'<a:blipFill rotWithShape="1"><a:blip r:embed="{TITLE_BG_REL_ID}"/>'
        f'<a:srcRect t="{TITLE_BG_SRCRECT_T}" b="{TITLE_BG_SRCRECT_B}"/>'
        "<a:stretch><a:fillRect/></a:stretch></a:blipFill>"
    )
    xml = _append_shape(
        xml, _wedge(9101, "Brand Wedge Edge", WEDGE_X - WEDGE_EDGE_EMU, accent_fill)
    )
    xml = _append_shape(xml, _wedge(9102, "Brand Wedge", WEDGE_X, image_fill))

    # Title and subtitle move left of the wedge, in the frametitle treatment.
    text_cx = WEDGE_X - int(WEDGE_SLANT / 100000 * WEDGE_CX) - 2 * 457200
    xml = _set_placeholder_xfrm(xml, "ctrTitle", 457200, 1097280, text_cx, 1600200)
    xml = _style_placeholder_text(xml, "ctrTitle", bold=True, small_caps=True, align_left=True)
    xml = _set_placeholder_xfrm(xml, "subTitle", 457200, 2856230, text_cx, 1500000)
    xml = _style_placeholder_text(xml, "subTitle", scheme="tx2", align_left=True)

    # The accent rule between title and subtitle, like the beamer title page.
    xml = _append_shape(
        xml,
        _rect(
            9103, "Brand Title Rule", 457200, 2742690, text_cx, SEPARATOR_HEIGHT_EMU, accent_fill
        ),
    )
    return xml


def patch_section_header_layout(xml: str) -> str:
    """Section pages go accent-on-dark, like the beamer theme's section slides."""
    bg = (
        '<p:bg><p:bgPr><a:solidFill><a:schemeClr val="dk1"/></a:solidFill>'
        "<a:effectLst/></p:bgPr></p:bg>"
    )
    xml = _insert_bg(xml, bg)
    xml = _style_placeholder_text(
        xml, "title", scheme="accent1", bold=True, small_caps=True, align_left=True
    )
    xml = _style_placeholder_text(xml, "body", scheme="lt2", align_left=True)
    return xml


def patch_content_layout(
    xml: str, master_xml: str, shape_id: int, author: str = "", deck_title: str = ""
) -> str:
    """Content slides take the beamer frame: small-caps title, accent rule, and the footline."""
    x, y, cx, cy = _title_geometry(xml, master_xml)
    accent_fill = '<a:solidFill><a:schemeClr val="accent1"/></a:solidFill>'
    xml = _style_placeholder_text(xml, "title", bold=True, small_caps=True, align_left=True)
    xml = _append_shape(
        xml, _rect(shape_id, "Brand Separator", x, y + cy, cx, SEPARATOR_HEIGHT_EMU, accent_fill)
    )
    xml = _append_footline(xml, shape_id, accent_fill, author, deck_title)
    return _place_slide_number(xml)


def _append_footline(
    xml: str, shape_id: int, accent_fill: str, author: str, deck_title: str
) -> str:
    """The beamer footline: a grey strip, the accent block, and the optional author and title."""
    # Grey by alpha over text-black, so the footline strip needs no colour slot of its own.
    grey_fill = (
        '<a:solidFill><a:schemeClr val="dk1"><a:alpha val="8000"/></a:schemeClr></a:solidFill>'
    )
    xml = _append_shape(
        xml,
        _rect(
            shape_id + 100,
            "Brand Footline",
            0,
            FOOTLINE_Y,
            SLIDE_CX,
            FOOTLINE_HEIGHT_EMU,
            grey_fill,
        ),
    )
    xml = _append_shape(
        xml,
        _rect(
            shape_id + 200,
            "Brand Footline Accent",
            SLIDE_CX - FOOTLINE_ACCENT_CX,
            FOOTLINE_Y,
            FOOTLINE_ACCENT_CX,
            FOOTLINE_HEIGHT_EMU,
            accent_fill,
        ),
    )
    if author:
        xml = _append_shape(
            xml,
            _text_shape(
                shape_id + 300,
                "Brand Footline Author",
                182880,
                FOOTLINE_Y,
                2286000,
                FOOTLINE_HEIGHT_EMU,
                author,
                "tx1",
            ),
        )
    if deck_title:
        xml = _append_shape(
            xml,
            _text_shape(
                shape_id + 400,
                "Brand Footline Title",
                (SLIDE_CX - 4114800) // 2,
                FOOTLINE_Y,
                4114800,
                FOOTLINE_HEIGHT_EMU,
                deck_title,
                "hlink",
                align="ctr",
            ),
        )
    return xml


def _place_slide_number(xml: str) -> str:
    """Put the sldNum placeholder on the footline's accent block."""
    # Pandoc never instantiates sldNum on slides; finalize_deck.py adds the per-slide number.
    xml = _set_placeholder_xfrm(
        xml,
        "sldNum",
        SLIDE_CX - FOOTLINE_ACCENT_CX,
        FOOTLINE_Y,
        FOOTLINE_ACCENT_CX,
        FOOTLINE_HEIGHT_EMU,
    )
    xml = _style_placeholder_text(
        xml,
        "sldNum",
        scheme="lt1",
        bold=True,
        align_center=True,
        size_hundredths=1000,
        anchor_center=True,
    )
    return xml


def _register_media(content_types: str, rels: str) -> tuple[str, str]:
    """Declare the jpg media type and the title layout's image relationship."""
    content_types = declare_extension(content_types, "jpg", "image/jpeg")
    if 'Extension="jpg"' not in content_types:
        raise ReferenceBuildError("[Content_Types].xml has no <Types> element.")
    rel = (
        f'<Relationship Id="{TITLE_BG_REL_ID}" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" '
        f'Target="../media/{TITLE_BG_MEDIA.rsplit("/", 1)[-1]}"/>'
    )
    rels, count = re.subn(r"</Relationships>", f"{rel}</Relationships>", rels, count=1)
    if count != 1:
        raise ReferenceBuildError("Title layout rels part has no </Relationships> close tag.")
    return content_types, rels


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
    colors = brand_theme_colors(brand)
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


def _first_master(parts: dict[str, bytes]) -> str:
    """The slide master's XML, which content layouts inherit their title geometry from."""
    masters = sorted(n for n in parts if MASTER_RE.fullmatch(n))
    if not masters:
        raise ReferenceBuildError("No slide master found in pandoc's reference.pptx.")
    return parts[masters[0]].decode("utf-8")


def _embed_title_image(parts: dict[str, bytes], layout_part: str) -> None:
    """Add the title background image and the title layout's relationship to it."""
    rels_name = f"ppt/slideLayouts/_rels/{layout_part.rsplit('/', 1)[-1]}.rels"
    if rels_name not in parts:
        raise ReferenceBuildError(f"Title Slide layout has no rels part ({rels_name}).")
    ct, rels = _register_media(
        parts["[Content_Types].xml"].decode("utf-8"), parts[rels_name].decode("utf-8")
    )
    parts["[Content_Types].xml"] = ct.encode("utf-8")
    parts[rels_name] = rels.encode("utf-8")
    if not TITLE_BG_IMAGE.is_file():
        raise ReferenceBuildError(f"Title background image missing: {TITLE_BG_IMAGE}")
    parts[TITLE_BG_MEDIA] = TITLE_BG_IMAGE.read_bytes()


def _patch_layouts(parts: dict[str, bytes], master_xml: str, meta: dict[str, str]) -> set[str]:
    """Patch the layouts pandoc selects by name and return the names patched."""
    seen: set[str] = set()
    for name in sorted(parts):
        if not LAYOUT_RE.fullmatch(name):
            continue
        xml = parts[name].decode("utf-8")
        layout = layout_name(xml)
        if layout == "Title Slide":
            xml = patch_title_slide_layout(xml)
            _embed_title_image(parts, name)
        elif layout == "Section Header":
            xml = patch_section_header_layout(xml)
        elif layout in SEPARATOR_LAYOUTS:
            # Stable per-layout ids far above the deck's own shape ids.
            xml = patch_content_layout(
                xml,
                master_xml,
                9000 + len(seen),
                author=meta.get("author", ""),
                deck_title=meta.get("title", ""),
            )
        else:
            continue
        seen.add(layout or name)
        parts[name] = xml.encode("utf-8")
    return seen


def build_reference(output: Path, brand: dict | None = None, metadata: Path | None = None) -> Path:
    """Write a brand-themed reference deck to *output*, its footline from *metadata*."""
    parts = _read_default_parts(output)
    _patch_themes(parts, brand if brand is not None else brand_tokens())
    _assert_slide_size(parts)
    # Layouts are found by the names pandoc selects them with, never by file number.
    seen = _patch_layouts(parts, _first_master(parts), deck_metadata(metadata))
    missing = {"Title Slide", "Section Header", *SEPARATOR_LAYOUTS} - seen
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
    if len(sys.argv) not in (2, 3):
        print(f"Usage: {Path(sys.argv[0]).name} <output.pptx> [deck.yml]", file=sys.stderr)
        sys.exit(2)
    if shutil.which("pandoc") is None:
        print("Error: pandoc is not on PATH.", file=sys.stderr)
        sys.exit(1)
    try:
        metadata = Path(sys.argv[2]) if len(sys.argv) == 3 else None
        out = build_reference(Path(sys.argv[1]).resolve(), metadata=metadata)
    except ReferenceBuildError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)
    print(f"Wrote brand-themed reference deck: {out}")


if __name__ == "__main__":
    main()
