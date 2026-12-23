"""Text on slides: measured widths, line breaks, sizes that fit, and links."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from pptx_deck import content, item, listed, part, slide_xml, write_deck

from md2pdfLib.presentation.pptx.content import Item, Run, Spec, parse_spec, plain, recolored
from md2pdfLib.presentation.pptx.drawing import (
    ComponentError,
    circle,
    gradient,
    line,
    positive,
    rounded,
    stroke,
)
from md2pdfLib.presentation.pptx.geometry import EMU_PER_POINT, SLIDE, Box, down, points
from md2pdfLib.presentation.pptx.slides import draw_slides
from md2pdfLib.presentation.pptx.tones import (
    ACCENT,
    DEEP,
    GOLD,
    TONES,
    color_xml,
    fill,
)
from md2pdfLib.presentation.pptx.typeset import (
    Paragraph,
    Style,
    as_runs,
    block,
    body_style,
    fit,
    measure,
    text_at,
    text_height,
    wrap,
)

STYLE = Style(1200, ACCENT)
OFFSET = re.compile(r'<a:off x="(-?\d+)" y="(-?\d+)"/>')


# Widths and lines


def test_widths_are_robotos_own():
    """1000 units to the em: Roboto's digits are 562 wide, in bold 575."""
    em = 12 * EMU_PER_POINT
    assert measure("0", STYLE) == pytest.approx(0.562 * em, rel=0.01)
    assert measure("0", Style(1200, ACCENT, bold=True)) == pytest.approx(0.575 * em, rel=0.01)
    assert measure([Run("a"), Run("b", bold=True)], STYLE) > measure("ab", STYLE)


def test_a_word_wider_than_its_box_never_counts_as_fitting():
    assert wrap("Donaudampfschifffahrt", STYLE, 400000) is None


def test_a_non_breaking_space_keeps_a_number_with_its_unit():
    def lines(text: str) -> int | None:
        found = wrap(text, STYLE, 900000)
        return len(found) if found is not None else None

    assert lines("up to 32 GB") == 1
    assert lines("runs up to 32 GB") == 2
    assert lines("runs\u00a0up\u00a0to\u00a032\u00a0GB") is None


def test_a_hyphen_between_letters_may_end_a_line_but_not_in_a_number():
    wide = measure("general-", STYLE) + 20000
    assert len(wrap("general-purpose", STYLE, wide) or ()) == 2
    assert wrap("2026-12-14-0815", STYLE, measure("2026-12-", STYLE)) is None


def test_fit_takes_the_largest_size_and_refuses_one_below_the_floor():
    fitted = fit("three short words", Style(4000, ACCENT), points(200), smallest=1200)
    assert 1200 < fitted.size < 4000
    assert len(wrap("three short words", fitted, points(200)) or ()) == 1
    with pytest.raises(ComponentError, match="does not fit at 30 pt"):
        fit("three short words", Style(4000, ACCENT), points(100), smallest=3000)


def test_a_block_leaves_out_the_part_that_is_empty():
    tone = TONES["white"]
    assert len(block("Head", "Body", tone)) == 2
    [only] = block("Head", "", tone)
    assert text_height([only], points(200)) == only.style.line


def test_the_first_baseline_is_where_the_caller_wants_it():
    """The box starts one ascent above it, whatever the size and the pitch."""
    for style in (Style(1100, ACCENT), Style(9600, ACCENT, pitch=0.9)):
        found = OFFSET.search(text_at("T", 100, down(0.5), "x", style))
        assert found and int(found.group(2)) == down(0.5) - style.ascent


def test_text_is_aligned_to_the_point_it_is_given():
    wide = measure("word", STYLE)
    lefts = {
        align: int(found.group(1))
        for align in ("l", "ctr", "r")
        if (found := OFFSET.search(text_at("T", 5000000, 100000, "word", STYLE, align=align)))
    }
    assert lefts["l"] == 5000000
    assert lefts["r"] == 5000000 - wide
    assert lefts["ctr"] == pytest.approx(5000000 - wide / 2, abs=1)


def test_bold_and_code_take_the_tones_strong_colours():
    tone = TONES["white"]
    runs = Run("a "), Run("b", bold=True), Run("c", code=True)
    xml = text_at("T", 0, down(0.5), runs, body_style(tone))
    colors = re.findall(r"<a:solidFill>.*?</a:solidFill>", xml)
    assert colors == [fill(tone.body), fill(tone.strong), fill(tone.figure)]


# Links


def test_a_link_in_any_component_reaches_the_slide(tmp_path: Path):
    url = 'https://example.org/?a=1&b="2"'
    linked = Item((*item("Head").runs, Run(" see "), Run("this", link=url)))
    deck = write_deck(tmp_path / "d.pptx", content("T", listed("points", linked, linked)))
    draw_slides(deck)
    xml, rels = slide_xml(deck), part(deck, "ppt/slides/_rels/slide1.xml.rels")
    ids = set(re.findall(r'hlinkClick r:id="(\w+)"', xml))
    assert len(ids) == 1, "one relationship for one address"
    assert re.search(rf'Id="{ids.pop()}"[^>]*Target=.*example\.org/\?a=1&amp;b=', rels)
    assert "link:" not in xml


# What components.lua hands over


def test_the_head_is_the_opening_bold_or_the_opening_span():
    bold = Item((Run("He", bold=True), Run("ad", bold=True, code=True), Run(" body.")))
    span = Item((Run("At ", span=1, marks=("key",)), Run("6", span=1, marks=("key",)), Run(" x")))
    assert [(plain(i.head), plain(i.body)) for i in (bold, span)] == [
        ("Head", "body."),
        ("At 6", "x"),
    ]
    assert span.marks == ("key",) and bold.marks == ()
    assert plain(Item((Run("only text"),)).head) == ""


def test_marks_colour_the_runs_that_carry_them():
    runs = recolored([Run("a", marks=("now",)), Run("b")], {"now": GOLD})
    assert [run.color for run in runs] == [GOLD, ""]


def test_a_spec_keeps_the_order_of_its_blocks():
    text = {"type": "text", "runs": [{"text": "Hello"}]}
    image = {"type": "image", "path": "a.png", "alt": "A", "attrs": {"crop": "none"}}
    spec = parse_spec({"kind": "photo", "content": [text, image, text]})
    assert [type(b).__name__ for b in spec.blocks] == ["Prose", "Image", "Prose"]
    assert plain(spec.runs()) == "Hello Hello"
    with pytest.raises(ComponentError, match="holds only a picture, not text"):
        spec.holds(type(spec.blocks[1]))


def test_an_attribute_outside_its_choices_is_refused():
    spec = Spec("photo", attrs={"crop": "round", "width": "2"})
    spec.takes("crop")
    assert Spec("photo").choice("crop", ["fill", "none"]) == "fill"
    with pytest.raises(ComponentError, match="crop=round is unknown; use one of fill, none"):
        spec.choice("crop", ["fill", "none"])


@pytest.mark.parametrize("raw", ["zero", "0", "-1"])
def test_an_attribute_no_layout_can_use_is_named(raw: str):
    with pytest.raises(ComponentError, match=f"columns={raw}"):
        positive({"columns": raw}, "columns")


# Colours and shapes


def test_a_brand_colour_is_a_theme_slot_where_one_holds_it():
    assert color_xml(ACCENT) == '<a:schemeClr val="accent1"/>'
    assert color_xml(DEEP) == '<a:schemeClr val="accent3"/>'
    assert color_xml(GOLD) == f'<a:srgbClr val="{GOLD}"/>'
    assert '<a:alpha val="50000"/>' in fill(ACCENT, 0.5)


def test_a_gradient_and_a_line_keep_what_they_are_given():
    fade = gradient([(0, DEEP, 1), (1, DEEP, 0)], 90)
    assert 'ang="5400000"' in fade and 'pos="100000"' in fade and 'alpha val="0"' in fade
    dotted = stroke(DEEP, 2.7, dash="sysDot", cap="rnd")
    assert 'w="34290" cap="rnd"' in dotted and '<a:prstDash val="sysDot"/>' in dotted


def test_shapes_stand_where_they_should():
    assert '<a:off x="50" y="150"/>' in circle("C", 100, 200, 100)
    upwards = line("L", (100, 200), (300, 50), stroke(DEEP, 1))
    assert 'flipV="1"' in upwards and "flipH" not in upwards
    assert '<a:off x="100" y="50"/><a:ext cx="200" cy="150"/>' in upwards
    corners = {
        re.findall(r"val (\d+)", rounded("R", Box(0, 0, 1000000, cy), 50000))[0]
        for cy in (200000, 400000)
    }
    assert corners == {"25000", "12500"}, "one radius whatever the height"


def test_shares_of_a_box_and_its_columns():
    assert SLIDE.share(0.5, 0, 0.5, 1).right == SLIDE.right
    first, second = Box(0, 0, 1000, 10).columns([1, 3], 200)
    assert (first.cx, second.x, second.cx) == (200, 400, 600)
    paragraph = Paragraph(as_runs("one two"), STYLE)
    assert text_height([paragraph, paragraph._replace(before=500)], points(300)) == (
        2 * STYLE.line + 500
    )
