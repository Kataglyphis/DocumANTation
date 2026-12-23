"""Plain Markdown on a slide: text, pictures, tables and code, without any component."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from pptx_deck import (
    BODY,
    TWO,
    Slide,
    boxes,
    content,
    contrast,
    draw_deck,
    named,
    placeholder,
    slide_xml,
    write_deck,
)

from md2pdfLib.presentation.pptx.drawing import ComponentError
from md2pdfLib.presentation.pptx.geometry import CONTENT_BOTTOM, FOOT_BASELINE, LEFT, RIGHT, Box
from md2pdfLib.presentation.pptx.style_code import CodeStyleError, mono_font, style_code_blocks
from md2pdfLib.presentation.pptx.tones import TONES, fill

LONG_TITLE = "The new plugin makes my detector 2.3 times as fast as the old software on eight cores"
LINE = "a bullet of a usual length for a slide"


def _picture(box: Box, caption: str = "", name: str = "Picture 1") -> str:
    """A picture as pandoc writes it, with the text box that holds its caption."""
    x, y, cx, cy = box
    picture = (
        f'<p:pic><p:nvPicPr><p:cNvPr id="5" name="{name}" descr="A cat"/><p:cNvPicPr/><p:nvPr/>'
        '</p:nvPicPr><p:blipFill><a:blip r:embed="rId7"/></p:blipFill><p:spPr><a:xfrm>'
        f'<a:off x="{x}" y="{y}" /><a:ext cx="{cx}" cy="{cy}" /></a:xfrm></p:spPr></p:pic>'
    )
    under = Box(x, box.bottom, cx, 400000)
    line = placeholder('idx="1"', caption, name="TextBox 3", box=under)
    centred = line.replace("<a:pPr/>", '<a:pPr algn="ctr"/>') if caption else ""
    return picture + centred


def _table(*rows: tuple[str, ...], head: bool = True) -> str:
    def cell(text: str) -> str:
        run = f"<a:p><a:r><a:rPr/><a:t>{text}</a:t></a:r></a:p>"
        return f"<a:tc><a:txBody><a:bodyPr/><a:lstStyle/>{run}</a:txBody></a:tc>"

    body = "".join(f'<a:tr h="1">{"".join(map(cell, row))}</a:tr>' for row in rows)
    return (
        '<p:graphicFrame><p:nvGraphicFramePr><p:cNvPr id="6" name="Table"/><p:cNvGraphicFramePr/>'
        f'<p:nvPr/></p:nvGraphicFramePr><p:xfrm><a:off x="{BODY.x}" y="{BODY.y}"/>'
        f'<a:ext cx="{BODY.cx}" cy="900"/></p:xfrm><a:graphic><a:graphicData uri="t"><a:tbl>'
        f'<a:tblPr firstRow="{int(head)}"/>{body}</a:tbl></a:graphicData></a:graphic>'
        "</p:graphicFrame>"
    )


def _shapes(xml: str) -> list[str]:
    return re.findall(r"<p:sp>.*?</p:sp>", xml, re.S)


def _with(slide: Slide, *shapes: str) -> Slide:
    return slide._replace(body=slide.body + "".join(shapes))


# Text


def test_plain_text_shrinks_until_it_fits_and_then_stops_the_build(tmp_path: Path):
    xml = slide_xml(draw_deck(tmp_path, content("C", lead="\n".join([LINE] * 12))))
    size = re.search(r'idx="1".*?sz="(\d+)"', xml, re.S)
    assert size and 1100 <= int(size.group(1)) < 1800
    with pytest.raises(ComponentError, match="split the slide"):
        draw_deck(tmp_path, content("C", lead="\n".join([LINE] * 40)))


def test_text_starts_under_a_title_of_two_lines(tmp_path: Path):
    deck = draw_deck(tmp_path, content("Short", lead="a"), content(LONG_TITLE, lead="a"))
    tops = []
    for number in (1, 2):
        title, text, _ = boxes(slide_xml(deck, number))
        assert title.y + title.cy // 2 < text.y
        tops.append(text.y)
    assert tops[0] < tops[1]


def test_inline_code_takes_the_theme_font_and_the_tones_colour(tmp_path: Path):
    """The brand's code font is missing on most computers that show a deck."""
    mono = f'<a:rPr><a:latin typeface="{mono_font()}"/></a:rPr>'
    slide = content("T", lead="uv run", tone="night")
    slide = slide._replace(body=slide.body.replace("<a:rPr/><a:t>uv", f"{mono}<a:t>uv"))
    xml = slide_xml(draw_deck(tmp_path, slide))
    assert mono_font() not in xml
    assert re.search(rf'<a:rPr[^>]* b="1"[^>]*>{re.escape(fill(TONES["night"].figure))}', xml)


# Pictures


def test_a_picture_and_its_line_stand_at_the_left_edge(tmp_path: Path):
    slide = _with(content("T"), _picture(Box(2000000, 1500000, 3000000, 2000000), "Two cats"))
    xml = slide_xml(draw_deck(tmp_path, slide))
    picture, caption = boxes(named(xml, "Picture 1"))[0], boxes(named(xml, "TextBox 3"))[0]
    assert picture.x == caption.x == LEFT
    assert picture.cx / picture.cy == pytest.approx(1.5, abs=0.001)
    assert picture.bottom < caption.y and caption.bottom <= CONTENT_BOTTOM
    assert 'descr="A cat"' in xml
    text = named(xml, "TextBox 3")
    assert fill(TONES["white"].muted) in text and 'algn="ctr"' not in text


def test_two_pictures_side_by_side_are_equally_high(tmp_path: Path):
    left, right = BODY.columns([1, 1], 228600)
    slide = _with(
        content("T")._replace(layout=TWO),
        _picture(left._replace(cy=left.cx // 2), "First"),
        _picture(right._replace(cx=left.cx // 2), "Second", name="Picture 2"),
    )
    xml = slide_xml(draw_deck(tmp_path, slide))
    first, second = (boxes(named(xml, f"Picture {n}"))[0] for n in (1, 2))
    assert (first.y, first.cy) == (second.y, second.cy)
    assert first.x == LEFT and first.right < second.x and second.right <= RIGHT + 1
    captions = [boxes(sp)[0] for sp in _shapes(xml) if "TextBox" in sp]
    assert [box.x for box in captions] == [first.x, second.x]
    assert captions[0].y == captions[1].y


def test_text_after_a_picture_never_lies_on_it(tmp_path: Path):
    slide = _with(content("T"), _picture(BODY, "Cats"), placeholder('idx="1"', "A line of text"))
    xml = slide_xml(draw_deck(tmp_path, slide))
    picture, caption = boxes(named(xml, "Picture 1"))[0], boxes(named(xml, "TextBox 3"))[0]
    text = boxes(next(sp for sp in _shapes(xml) if "A line of text" in sp))[0]
    assert picture.bottom < caption.y < caption.bottom < text.y
    assert text.bottom <= FOOT_BASELINE


# Tables


@pytest.mark.parametrize("tone", TONES)
def test_a_plain_table_looks_like_the_component(tone: str, tmp_path: Path):
    rows = _table(("Name", "Value"), ("A", "1"), ("B", "2"))
    xml = slide_xml(draw_deck(tmp_path, _with(content("T", tone=tone), rows)))
    frame = xml[xml.index("<p:graphicFrame>") : xml.index("</p:graphicFrame>")]
    line = fill(TONES[tone].line)
    edges = [frame.count(f"<a:{side} w=") for side in ("lnT", "lnB")]
    assert edges == [4, 4] and line in frame
    for color in re.findall(r"<a:rPr[^>]*>(<a:solidFill>.*?</a:solidFill>)", frame):
        assert contrast(color, TONES[tone].background) >= 4.5


def test_a_table_without_a_head_has_no_quiet_first_row(tmp_path: Path):
    slide = _with(content("T"), _table(("A", "1"), ("B", "2"), head=False))
    xml = slide_xml(draw_deck(tmp_path, slide))
    cell = xml[xml.index("<a:tc>") : xml.index("</a:tc>")]
    assert 'b="1"' in cell and fill(TONES["white"].strong) in cell
    assert '<a:tblPr firstRow="0"/>' in xml


# Code


def _code(lines: int) -> str:
    run = f'<a:r><a:rPr><a:latin typeface="{mono_font()}"/></a:rPr><a:t>x = 1</a:t></a:r>'
    return placeholder('idx="1"', "x").replace(
        "<a:r><a:rPr/><a:t>x</a:t></a:r>", "<a:br/>".join([run] * lines)
    )


def test_code_that_does_not_fit_stops_the_build(tmp_path: Path):
    deck = write_deck(tmp_path / "c.pptx", _with(content("Short"), _code(4)))
    assert style_code_blocks(deck) == 1
    deck = write_deck(tmp_path / "c.pptx", _with(content("Long"), _code(60)))
    with pytest.raises(CodeStyleError, match="slide 'Long': 60 lines of code do not fit at 8 pt"):
        style_code_blocks(deck)


def test_code_starts_under_a_title_of_two_lines(tmp_path: Path):
    tops = []
    for title in ("Short", LONG_TITLE):
        deck = write_deck(tmp_path / "c.pptx", _with(content(title), _code(4)))
        style_code_blocks(deck)
        tops.append(boxes(slide_xml(deck))[-1].y)
    assert tops[0] < tops[1]
