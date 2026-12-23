"""Tests for the generated pptx reference deck, a binary no diff would show falling back."""

from __future__ import annotations

import json
import re
import zipfile
from pathlib import Path

import pytest

from md2pdfLib.presentation.pptx.make_reference import (
    CONTENT_LAYOUTS,
    ReferenceBuildError,
    build_reference,
    patch_theme_xml,
    patch_title_slide_layout,
)
from md2pdfLib.presentation.pptx.pptx_common import undeclared_parts
from md2pdfLib.presentation.pptx.tones import NIGHT, fill
from md2pdfLib.presentation.pptx.tones import theme_colors as brand_theme_colors
from md2pdfLib.presentation.pptx.verify_brand import (
    BrandCheckError,
    brand_hexes,
    off_brand_colors,
)
from md2pdfLib.presets import pptx

REPO_ROOT = Path(__file__).resolve().parents[1]
BRAND = json.loads((REPO_ROOT / "style" / "brand.tokens.json").read_text("utf-8"))

# Pandoc's shape (dk1/lt1 sysClr, the rest srgbClr); the real file has its own test below.
THEME_XML = (
    "<a:theme><a:themeElements><a:clrScheme name='Office'>"
    '<a:dk1><a:sysClr val="windowText" lastClr="000000"/></a:dk1>'
    '<a:lt1><a:sysClr val="window" lastClr="FFFFFF"/></a:lt1>'
    '<a:dk2><a:srgbClr val="1F497D"/></a:dk2>'
    '<a:lt2><a:srgbClr val="EEECE1"/></a:lt2>'
    '<a:accent1><a:srgbClr val="4F81BD"/></a:accent1>'
    '<a:accent2><a:srgbClr val="C0504D"/></a:accent2>'
    '<a:accent3><a:srgbClr val="9BBB59"/></a:accent3>'
    '<a:accent4><a:srgbClr val="8064A2"/></a:accent4>'
    '<a:accent5><a:srgbClr val="4BACC6"/></a:accent5>'
    '<a:accent6><a:srgbClr val="F79646"/></a:accent6>'
    '<a:hlink><a:srgbClr val="0000FF"/></a:hlink>'
    '<a:folHlink><a:srgbClr val="800080"/></a:folHlink>'
    "</a:clrScheme>"
    '<a:fontScheme name="Office">'
    '<a:majorFont><a:latin typeface="Calibri"/></a:majorFont>'
    '<a:minorFont><a:latin typeface="Calibri"/></a:minorFont>'
    "</a:fontScheme></a:themeElements></a:theme>"
)


def _colors(xml: str) -> dict[str, str]:
    return dict(re.findall(r'<a:(\w+)><a:srgbClr val="([0-9A-F]{6})"/></a:\1>', xml))


# The brand -> Office mapping


def test_every_office_slot_is_brand_defined():
    """All twelve, so nothing is left at an Office default."""
    mapped = brand_theme_colors(BRAND)
    assert set(mapped) == {
        "dk1", "lt1", "dk2", "lt2",
        "accent1", "accent2", "accent3", "accent4", "accent5", "accent6",
        "hlink", "folHlink",
    }  # fmt: skip
    brand_values = set(BRAND["colors"].values())
    for slot, value in mapped.items():
        assert value in brand_values, f"{slot} is not a brand colour"


def test_accent1_is_the_brand_accent():
    """accent1 is what shapes and headings pick up by default."""
    assert brand_theme_colors(BRAND)["accent1"] == BRAND["colors"]["accent"]


def test_links_match_the_other_documents():
    """The CV, book and slides all use brandLink; the deck must not differ."""
    assert brand_theme_colors(BRAND)["hlink"] == BRAND["colors"]["link"]


# Theme patching


def test_patch_replaces_colours_and_font():
    out = patch_theme_xml(THEME_XML, brand_theme_colors(BRAND), BRAND["fonts"]["main"])
    got = _colors(out)
    assert got["accent1"] == BRAND["colors"]["accent"].lstrip("#").upper()
    assert got["hlink"] == BRAND["colors"]["link"].lstrip("#").upper()
    assert out.count(f'typeface="{BRAND["fonts"]["main"]}"') == 2


def test_patch_converts_syscolour_slots_to_literal_brand_colours():
    """dk1/lt1 ship as sysClr (windowText/window) and must not stay that way."""
    out = patch_theme_xml(THEME_XML, brand_theme_colors(BRAND), BRAND["fonts"]["main"])
    assert "sysClr" not in out
    assert _colors(out)["dk1"] == BRAND["colors"]["text_main"].lstrip("#").upper()


def test_no_stock_office_value_survives():
    out = patch_theme_xml(THEME_XML, brand_theme_colors(BRAND), BRAND["fonts"]["main"])
    for stale in ("4F81BD", "1F497D", "C0504D", "0000FF", "800080", "Calibri"):
        assert stale not in out


def test_patch_is_idempotent():
    once = patch_theme_xml(THEME_XML, brand_theme_colors(BRAND), BRAND["fonts"]["main"])
    twice = patch_theme_xml(once, brand_theme_colors(BRAND), BRAND["fonts"]["main"])
    assert once == twice


def test_a_missing_slot_fails_loudly():
    """Half-branded is worse than failed: pandoc changing its default must break the build."""
    without_accent1 = THEME_XML.replace('<a:accent1><a:srgbClr val="4F81BD"/></a:accent1>', "")
    with pytest.raises(ReferenceBuildError, match="accent1"):
        patch_theme_xml(without_accent1, brand_theme_colors(BRAND), BRAND["fonts"]["main"])


def test_a_missing_font_slot_fails_loudly():
    without_font = THEME_XML.replace('<a:majorFont><a:latin typeface="Calibri"/></a:majorFont>', "")
    with pytest.raises(ReferenceBuildError, match="majorFont"):
        patch_theme_xml(without_font, brand_theme_colors(BRAND), BRAND["fonts"]["main"])


# End to end, against pandoc's real reference deck


@pytest.mark.skipif(
    __import__("shutil").which("pandoc") is None,
    reason="pandoc not on PATH (it lives in the image)",
)
def test_build_reference_against_real_pandoc(tmp_path):
    """Guards the assumption the patcher rests on: pandoc's actual file layout."""
    out = build_reference(tmp_path / "reference.pptx", BRAND)
    assert out.is_file()
    with zipfile.ZipFile(out) as z:
        assert z.testzip() is None
        themes = [n for n in z.namelist() if re.fullmatch(r"ppt/theme/theme\d+\.xml", n)]
        assert themes, "no theme part in pandoc's reference.pptx"
        for name in themes:
            xml = z.read(name).decode()
            assert _colors(xml)["accent1"] == BRAND["colors"]["accent"].lstrip("#").upper()
            assert BRAND["fonts"]["main"] in xml
        layouts = {
            m.group(1): z.read(n).decode()
            for n in z.namelist()
            if n.startswith("ppt/slideLayouts/slideLayout")
            and n.endswith(".xml")
            and (m := re.search(r'<p:cSld name="([^"]+)"', z.read(n).decode()))
        }
        assert fill(NIGHT) in layouts["Title Slide"]
        assert layouts.keys() >= CONTENT_LAYOUTS.keys()
    assert not (tmp_path / "reference.default.pptx").exists(), "temp file left behind"


# The on-brand gate


def _deck(path: Path, theme: str = "", slide: str = "") -> Path:
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("ppt/theme/theme1.xml", f"<a:theme>{theme}</a:theme>")
        z.writestr("ppt/slides/slide1.xml", f"<p:sld>{slide}</p:sld>")
    return path


def test_brand_hexes_covers_colours_and_syntax():
    """Slides carry syntax colours, so a colours-only allowlist would reject them."""
    hexes = brand_hexes(BRAND)
    assert BRAND["colors"]["accent"].lstrip("#").upper() in hexes
    assert BRAND["syntax_dark"]["keyword"].lstrip("#").upper() in hexes


def test_gate_passes_an_on_brand_deck(tmp_path):
    accent = BRAND["colors"]["accent"].lstrip("#").upper()
    kw = BRAND["syntax_dark"]["keyword"].lstrip("#").upper()
    deck = _deck(
        tmp_path / "ok.pptx",
        theme=f'<a:srgbClr val="{accent}"/>',
        slide=f'<a:srgbClr val="{kw}"/>',
    )
    assert off_brand_colors(deck, brand_hexes(BRAND)) == {}


def test_gate_catches_stock_office_blue_in_the_theme(tmp_path):
    """The failure this gate exists for: --reference-doc silently not applied."""
    deck = _deck(tmp_path / "bad.pptx", theme='<a:srgbClr val="4F81BD"/>')
    assert off_brand_colors(deck, brand_hexes(BRAND)) == {"ppt/theme/theme1.xml": {"4F81BD"}}


def test_gate_catches_an_off_brand_colour_on_a_slide(tmp_path):
    """e.g. --syntax-highlighting dropped, so code renders in stock colours."""
    deck = _deck(tmp_path / "bad.pptx", slide='<a:srgbClr val="123456"/>')
    assert off_brand_colors(deck, brand_hexes(BRAND)) == {"ppt/slides/slide1.xml": {"123456"}}


def test_gate_is_case_insensitive_about_hex(tmp_path):
    """OOXML writes uppercase hex and brand.json lowercase; the gate must match both."""
    accent = BRAND["colors"]["accent"].lstrip("#").lower()
    deck = _deck(tmp_path / "ok.pptx", theme=f'<a:srgbClr val="{accent}"/>')
    assert off_brand_colors(deck, brand_hexes(BRAND)) == {}


def test_gate_refuses_a_deck_with_nothing_to_check(tmp_path):
    """An empty/renamed-parts deck must not silently pass as 'no offenders'."""
    empty = tmp_path / "empty.pptx"
    with zipfile.ZipFile(empty, "w") as z:
        z.writestr("docProps/app.xml", "<x/>")
    with pytest.raises(BrandCheckError):
        off_brand_colors(empty, brand_hexes(BRAND))


# Finalize, and the gates that look at its result


def _mini_deck(tmp_path: Path, with_media: bool) -> Path:
    """A deck whose layout names an image, which pandoc drops when no slide uses it."""
    deck = tmp_path / "deck.pptx"
    rels = (
        '<Relationships><Relationship Id="rId9" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" '
        'Target="../media/picture.jpg"/></Relationships>'
    )
    with zipfile.ZipFile(deck, "w") as z:
        z.writestr(
            "[Content_Types].xml", '<Types><Default Extension="xml" ContentType="x"/></Types>'
        )
        z.writestr("ppt/slideLayouts/slideLayout1.xml", "<p:sldLayout/>")
        z.writestr("ppt/slideLayouts/_rels/slideLayout1.xml.rels", rels)
        if with_media:
            z.writestr("ppt/media/picture.jpg", b"\xff\xd8jpegbytes")
    return deck


def test_a_deck_without_content_types_declares_nothing(tmp_path: Path):
    deck = tmp_path / "bare.pptx"
    with zipfile.ZipFile(deck, "w") as z:
        z.writestr("ppt/slides/slide1.xml", "<p:sld/>")
    assert undeclared_parts(deck) == {"ppt/slides/slide1.xml"}


def test_verify_brand_flags_dangling_layout_media(tmp_path: Path):
    from md2pdfLib.presentation.pptx.verify_brand import dangling_layout_media

    broken = _mini_deck(tmp_path, with_media=False)
    assert dangling_layout_media(broken) == {
        "ppt/slideLayouts/_rels/slideLayout1.xml.rels": {"picture.jpg"}
    }
    ok_dir = tmp_path / "ok"
    ok_dir.mkdir()
    assert dangling_layout_media(_mini_deck(ok_dir, with_media=True)) == {}


def test_pptx_preset_gets_toc_and_components():
    args = pptx().extra_args
    assert "--toc" in args
    lua = args[args.index("--lua-filter") + 1]
    assert (REPO_ROOT / lua).name == "components.lua" and (REPO_ROOT / lua).is_file()


def test_a_layout_without_its_placeholder_fails_loudly():
    with pytest.raises(ReferenceBuildError, match="Title Slide has no placeholder.*ctrTitle"):
        patch_title_slide_layout('<p:sldLayout><p:cSld name="Title Slide"/></p:sldLayout>')


def test_finalize_unwraps_a14_alternate_content(tmp_path: Path):
    """The --toc slide's a14 Choice has an empty Fallback, blank outside PowerPoint."""
    from md2pdfLib.presentation.pptx.finalize_deck import unwrap_alternate_content

    deck = tmp_path / "deck.pptx"
    slide = (
        "<p:sld><p:cSld><p:spTree>"
        '<mc:AlternateContent xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006">'
        '<mc:Choice Requires="a14"><p:sp><p:txBody><a:p><a:r><a:t>TOC entry</a:t></a:r></a:p>'
        "</p:txBody></p:sp></mc:Choice><mc:Fallback></mc:Fallback></mc:AlternateContent>"
        "</p:spTree></p:cSld></p:sld>"
    )
    with zipfile.ZipFile(deck, "w") as z:
        z.writestr("ppt/slides/slide1.xml", slide)
    assert unwrap_alternate_content(deck) == 1
    with zipfile.ZipFile(deck) as z:
        out = z.read("ppt/slides/slide1.xml").decode()
    assert "AlternateContent" not in out
    assert "TOC entry" in out  # the Choice content survives as plain shapes


def test_finalize_keeps_math_slides_well_formed(tmp_path: Path):
    """The math Choice declares xmlns:a14, which must survive its promotion."""
    import xml.etree.ElementTree as ET

    from md2pdfLib.presentation.pptx.finalize_deck import unwrap_alternate_content

    deck = tmp_path / "deck.pptx"
    slide = (
        '<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"'
        ' xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
        "<p:cSld><p:spTree>"
        '<mc:AlternateContent xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006">'
        '<mc:Choice Requires="a14"'
        ' xmlns:a14="http://schemas.microsoft.com/office/drawing/2010/main">'
        '<a14:m><m:oMath xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math">'
        "<m:r><m:t>x</m:t></m:r></m:oMath></a14:m>"
        "</mc:Choice>"
        "<mc:Fallback><a:r><a:t>x</a:t></a:r></mc:Fallback>"
        "</mc:AlternateContent>"
        "</p:spTree></p:cSld></p:sld>"
    )
    with zipfile.ZipFile(deck, "w") as z:
        z.writestr("ppt/slides/slide1.xml", slide)
    assert unwrap_alternate_content(deck) == 1
    with zipfile.ZipFile(deck) as z:
        out = z.read("ppt/slides/slide1.xml").decode()

    assert "AlternateContent" not in out
    assert "<a14:m>" in out, "the Choice's math content must survive"
    ET.fromstring(out)  # raises ParseError on an unbound prefix


def test_verify_brand_rejects_malformed_xml(tmp_path: Path):
    """Regex checks pass broken markup, so the gate must parse what it approves."""
    from md2pdfLib.presentation.pptx.verify_brand import malformed_parts

    deck = tmp_path / "deck.pptx"
    with zipfile.ZipFile(deck, "w") as z:
        z.writestr("ppt/slides/slide1.xml", "<p:sld xmlns:p='urn:p'><a14:m/></p:sld>")
        z.writestr("ppt/slides/slide2.xml", "<p:sld xmlns:p='urn:p'/>")

    bad = malformed_parts(deck)
    assert set(bad) == {"ppt/slides/slide1.xml"}
    assert "unbound prefix" in bad["ppt/slides/slide1.xml"]


def test_verify_brand_accepts_well_formed_xml(tmp_path: Path):
    from md2pdfLib.presentation.pptx.verify_brand import malformed_parts

    deck = tmp_path / "deck.pptx"
    with zipfile.ZipFile(deck, "w") as z:
        z.writestr("ppt/slides/slide1.xml", "<p:sld xmlns:p='urn:p'/>")
        z.writestr("ppt/media/image1.png", b"\x89PNG not xml")

    assert malformed_parts(deck) == {}


# Shape ids


def test_finalize_renumbers_pandocs_duplicate_shape_ids(tmp_path: Path):
    """Pandoc can give the shape tree and a TextBox one id; PowerPoint silently renumbers it."""
    from md2pdfLib.presentation.pptx.finalize_deck import dedupe_shape_ids

    deck = tmp_path / "deck.pptx"
    slide = (
        "<p:sld><p:cSld><p:spTree>"
        '<p:nvGrpSpPr><p:cNvPr id="1" name=""/></p:nvGrpSpPr>'
        '<p:sp><p:nvSpPr><p:cNvPr id="2" name="Title 1"/></p:nvSpPr></p:sp>'
        '<p:sp><p:nvSpPr><p:cNvPr id="1" name="TextBox 3"/></p:nvSpPr></p:sp>'
        "</p:spTree></p:cSld></p:sld>"
    )
    with zipfile.ZipFile(deck, "w") as z:
        z.writestr("ppt/slides/slide1.xml", slide)

    assert dedupe_shape_ids(deck) == 1
    with zipfile.ZipFile(deck) as z:
        out = z.read("ppt/slides/slide1.xml").decode()
    ids = re.findall(r'<p:cNvPr id="(\d+)" name="([^"]*)"', out)
    assert len(ids) == len(dict(ids)) == 3
    # The first claim keeps the id, as PowerPoint's own renumbering did.
    assert ("1", "") in ids and ("2", "Title 1") in ids
    assert dedupe_shape_ids(deck) == 0, "already unique -- nothing to rewrite"


def test_slides_with_unique_ids_are_left_alone(tmp_path: Path):
    from md2pdfLib.presentation.pptx.finalize_deck import dedupe_shape_ids

    deck = tmp_path / "deck.pptx"
    slide = (
        "<p:sld><p:cSld><p:spTree>"
        '<p:sp><p:nvSpPr><p:cNvPr id="2" name="Title 1"/></p:nvSpPr></p:sp>'
        "</p:spTree></p:cSld></p:sld>"
    )
    with zipfile.ZipFile(deck, "w") as z:
        z.writestr("ppt/slides/slide1.xml", slide)
    assert dedupe_shape_ids(deck) == 0
    with zipfile.ZipFile(deck) as z:
        assert z.read("ppt/slides/slide1.xml").decode() == slide
