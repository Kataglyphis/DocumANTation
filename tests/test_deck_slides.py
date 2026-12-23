"""The template: title, contents, section, content and closing slides, and their tones."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from pptx_deck import (
    Slide,
    boxes,
    content,
    contents,
    contrast,
    item,
    jpeg,
    listed,
    named,
    part,
    section,
    slide_xml,
    source,
    title_slide,
    write_deck,
)

from md2pdfLib.presentation.pptx import registry
from md2pdfLib.presentation.pptx.deck_info import read_metadata, slide_text
from md2pdfLib.presentation.pptx.drawing import ComponentError
from md2pdfLib.presentation.pptx.geometry import FOOT_BASELINE, RIGHT, SLIDE, across, down
from md2pdfLib.presentation.pptx.pptx_common import MD2PDF_ROOT, brand_tokens, undeclared_parts
from md2pdfLib.presentation.pptx.slides import draw_slides
from md2pdfLib.presentation.pptx.title_slide import title_spacing
from md2pdfLib.presentation.pptx.tones import ACCENT, DEEP, NIGHT, TONES, fill
from md2pdfLib.presentation.pptx.typeset import Style, measure


def _drawn(folder: Path, *slides: Slide, yml: str = "") -> Path:
    """A drawn deck whose deck.yml holds *yml* and lies beside a photo."""
    (folder / "deck.yml").write_text(f"title: Deck\n{yml}", encoding="utf-8")
    (folder / "photo.jpg").write_bytes(jpeg(900, 2000))
    deck = write_deck(folder / "deck.pptx", *slides)
    draw_slides(deck, folder / "deck.yml")
    return deck


def _background(xml: str) -> str:
    found = re.search(r"<p:bg><p:bgPr>(.*?)<a:effectLst/>", xml)
    return found.group(1) if found else fill(TONES["white"].background)


# deck.yml


def test_a_decks_own_keys_win_over_the_shared_ones(tmp_path: Path):
    own = tmp_path / "deck.yml"
    own.write_text('title: "A deck: of its own"\ncover: a.jpg\ndate: ""\n', encoding="utf-8")
    shared = read_metadata()
    assert shared["author"] == brand_tokens()["identity"]["name"]
    kept = {key: shared[key] for key in ("author", "subtitle")}
    assert read_metadata(own) == {**kept, "title": "A deck: of its own", "cover": "a.jpg"}


def test_the_shared_deck_has_the_cover_and_the_date_of_the_beamer_slides():
    """The pptx target names no deck.yml, and pandoc drops LaTeX's \\today."""
    shared = read_metadata()
    assert (MD2PDF_ROOT.parent / shared["cover"]).is_file()
    assert re.fullmatch(r"[A-Z][a-z]+ \d{1,2}, \d{4}", shared["date"])


# Title slide


def test_the_title_slide_is_large_type_on_night(tmp_path: Path):
    deck = _drawn(tmp_path, title_slide("AI on RISC-V", "Vision", "Ann Author", "May 2030"))
    xml = slide_xml(deck)
    assert _background(xml) == fill(NIGHT)
    size = re.search(r'type="ctrTitle".*?sz="(\d+)"', xml, re.S)
    assert size and int(size.group(1)) >= 9000
    assert slide_text(named(xml, "Author")) == "Ann Author"
    assert slide_text(named(xml, "Date")) == "May 2030"
    assert boxes(named(xml, "Author"))[0].right < boxes(named(xml, "Date"))[0].x


def test_the_author_leaves_the_subtitle(tmp_path: Path):
    deck = _drawn(tmp_path, title_slide("T", "Vision", "Ann Author"), yml="subtitle: Vision\n")
    texts = re.findall(r"<a:t>([^<]*)</a:t>", slide_xml(deck))
    assert texts == ["T", "Vision", "Ann Author"]


@pytest.mark.parametrize(
    ("title", "lines", "loose"),
    [
        ("AI on RISC-V", 1, False),
        ("Fast models on small boards", 2, False),
        ("Deploying", 1, True),
        ("Deck components", 2, True),
        ("Fast models on small boards at home", 3, True),
    ],
)
def test_a_title_stands_close_only_when_no_letter_can_touch_the_line_below(
    title: str, lines: int, loose: bool
):
    assert title_spacing(title, lines) == ((1.0, 0.600) if loose else (0.907, 0.630))


COVER = 'cover: photo.jpg\ncover-tag: eye\ncover-box: "0.45,0.2,0.24,0.1"\ncover-focus: "0.5,0.3"\n'


@pytest.mark.parametrize("side", ["left", "right"])
def test_a_cover_fills_the_slide_under_the_title(side: str, tmp_path: Path):
    deck = _drawn(tmp_path, title_slide("AI on RISC-V"), yml=f"{COVER}cover-text: {side}\n")
    xml = slide_xml(deck)
    picture = named(xml, "Picture photo.jpg")
    assert boxes(picture) == [SLIDE]
    assert xml.index(picture) < xml.index('name="Shade"') < xml.index('type="ctrTitle"')
    assert (boxes(xml)[-1].x > SLIDE.cx * 0.4) == (side == "right")
    assert undeclared_parts(deck) == set()


def test_the_frame_stays_on_what_it_marks_when_the_cover_is_cropped(tmp_path: Path):
    deck = _drawn(tmp_path, title_slide("T"), yml=COVER)
    frame = boxes(named(slide_xml(deck), "Frame eye"))[0]
    # The photo is portrait, so it fills the width and x keeps its share.
    assert frame.x == pytest.approx(across(0.45), abs=across(0.004))
    assert frame.right == pytest.approx(across(0.69), abs=across(0.004))
    assert frame.cy > down(0.1), "the crop enlarges the height"


@pytest.mark.parametrize(
    ("yml", "message"),
    [
        ("cover: missing.jpg\n", "no picture missing.jpg"),
        ("cover: photo.jpg\ncover-text: middle\n", "cover-text: middle"),
        ('cover: photo.jpg\ncover-box: "1,2"\n', 'cover-box="1,2" needs 4 shares'),
        ('cover: photo.jpg\ncover-box: "0.1,0.0,0.2,0.05"\n', "the crop cuts cover-box off"),
    ],
)
def test_a_cover_that_cannot_be_drawn_is_refused(yml: str, message: str, tmp_path: Path):
    with pytest.raises(ComponentError, match=re.escape(message)):
        _drawn(tmp_path, title_slide("T"), yml=yml)


# Contents


def test_the_contents_come_from_the_deck_and_link_to_it(tmp_path: Path):
    deck = _drawn(
        tmp_path,
        title_slide("T"),
        contents(("One & only", 3), ("Two", 6)),
        section("One & only"),
        content("a"),
        content("b"),
        section("Two"),
        yml="toc-title: Inhalt\n",
    )
    xml = slide_xml(deck, 2)
    rels = part(deck, "ppt/slides/_rels/slide2.xml.rels")
    assert "Inhalt" in xml and "Table of Contents" not in xml
    assert 'name="2 slides"' in xml, "the frames of the first chapter behind its section slide"
    for number, start in ((1, 3), (2, 6)):
        assert slide_text(named(xml, f"Page {number}")) == str(start)
        target = re.search(r'hlinkClick r:id="(\w+)"', named(xml, f"Chapter {number}"))
        assert target and re.search(f'Id="{target.group(1)}"[^>]*Target="slide{start}.xml"', rels)


def test_contents_with_too_many_chapters_are_refused(tmp_path: Path):
    """The rows would print over each other."""
    names = [f"Part {n}" for n in range(20)]
    slides = (title_slide("T"), contents(*((name, 3 + n) for n, name in enumerate(names))))
    with pytest.raises(ComponentError, match="no room for 20 sections"):
        _drawn(tmp_path, *slides, *map(section, names))


# Section slides


@pytest.mark.parametrize("attrs", [{"line": "A sentence."}, {"picture": "photo.jpg"}])
def test_a_number_of_two_digits_stays_off_what_stands_beside_it(
    attrs: dict[str, str], tmp_path: Path
):
    deck = _drawn(tmp_path, *(section(f"Part {n}", **attrs) for n in range(1, 13)))
    for n in (9, 10, 12):
        xml = slide_xml(deck, n)
        shape = named(xml, "Chapter number")
        size = re.search(r'sz="(\d+)"', shape)
        assert size
        style = Style(int(size.group(1)), "", bold=True)
        end = boxes(shape)[0].x + measure(str(n), style)
        beside = named(xml, "Sentence" if "line" in attrs else "Picture photo.jpg")
        assert end < boxes(beside)[0].x


def test_a_section_takes_a_picture_from_the_root_of_the_repository(tmp_path: Path):
    """The beamer slides name theirs so, and both formats read the same Markdown."""
    photo = "md2pdfLib/book/template/latex/logos/Engine_logo.png"
    assert "Picture Engine_logo.png" in slide_xml(_drawn(tmp_path, section("S", picture=photo)))


def test_sections_take_turns_between_two_tones(tmp_path: Path):
    deck = _drawn(tmp_path, *(section(f"Part {n}") for n in range(4)))
    colors = [_background(slide_xml(deck, n)) for n in (1, 2, 3, 4)]
    assert colors == [fill(ACCENT), fill(DEEP)] * 2
    assert [slide_text(named(slide_xml(deck, n), "Chapter number")) for n in (1, 2)] == ["1", "2"]


def test_a_section_has_a_picture_on_its_right_and_text_on_its_left(tmp_path: Path):
    attrs = {"tone": "night", "picture": "photo.jpg", "focus": "0.5,0.3", "line": "One sentence."}
    xml = slide_xml(_drawn(tmp_path, section("A long name of a chapter", **attrs)))
    picture = boxes(named(xml, "Picture photo.jpg"))[0]
    assert (picture.right, picture.cy) == (SLIDE.right, SLIDE.cy)
    texts = [boxes(named(xml, name))[0] for name in ("Placeholder", "Sentence")]
    assert all(box.right <= picture.x for box in texts)
    assert texts[0].y < texts[1].y
    assert _background(xml) == fill(NIGHT)


def test_a_figure_on_a_section_slide_is_drawn_by_the_registry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setitem(registry.SECTION_FIGURES, "stats", "no_such_module:draw_section")
    with pytest.raises(ComponentError, match="figure=stats has no drawing yet"):
        _drawn(tmp_path, section("S", figure="stats"))
    with pytest.raises(ComponentError, match="figure=pie is unknown"):
        _drawn(tmp_path, section("S", figure="pie"))
    with pytest.raises(ComponentError, match="needs tone=deep or tone=night"):
        _drawn(tmp_path, section("S", figure="stats", tone="accent"))


@pytest.mark.parametrize(
    ("attrs", "message"),
    [
        ({"tone": "white"}, "a section slide is accent, deep, night, not white"),
        ({"tone": "pink"}, "tone=pink is unknown"),
        ({"picture": "photo.jpg", "figure": "chip"}, "a picture or a figure, not both"),
        ({"layout": "closing"}, "belongs on a content slide"),
        ({"picture": "photo.jpg", "focus": "left"}, 'focus="left" needs 2 shares'),
        ({"line": "word " * 200}, "does not fit"),
    ],
)
def test_a_section_that_cannot_be_drawn_is_refused(
    attrs: dict[str, str], message: str, tmp_path: Path
):
    with pytest.raises(ComponentError, match=f"slide 'Part': .*{re.escape(message)}"):
        _drawn(tmp_path, section("Part", **attrs))


# Content slides


@pytest.mark.parametrize("tone", TONES)
def test_a_content_slide_takes_its_tone(tone: str, tmp_path: Path):
    slide = content("Title", listed("points", item("A", "text")), source("Source: x"), tone=tone)
    xml = slide_xml(_drawn(tmp_path, slide))
    background = TONES[tone].background
    assert _background(xml) == fill(background)
    assert ("overrideClrMapping" in xml) == TONES[tone].dark
    assert "Brand Slide " not in xml.replace("Brand Slide Number", ""), "the marker is gone"
    for name in ("Source", "Brand Slide Number"):
        assert contrast(named(xml, name), background) >= 4.5


def test_the_foot_line_has_the_source_left_and_the_page_right(tmp_path: Path):
    xml = slide_xml(_drawn(tmp_path, content("Title", source("Source: x"))))
    foot, page = (boxes(named(xml, name))[0] for name in ("Source", "Brand Slide Number"))
    assert page.right == RIGHT
    assert foot.right <= page.x
    assert all(box.y < FOOT_BASELINE < box.bottom <= SLIDE.bottom for box in (foot, page))
    # A field, not a placeholder, which viewers hide without header and footer settings.
    assert 'type="slidenum"' in named(xml, "Brand Slide Number")


def test_only_content_slides_have_a_page_number(tmp_path: Path):
    deck = _drawn(tmp_path, title_slide("T"), contents(("S", 3)), section("S"), content("C"))
    numbered = ["Brand Slide Number" in slide_xml(deck, n) for n in (1, 2, 3, 4)]
    assert numbered == [False, False, False, True]


def test_plain_text_shrinks_until_it_fits_and_then_stops_the_build(tmp_path: Path):
    line = "a bullet of a usual length for a slide"
    xml = slide_xml(_drawn(tmp_path, content("C", lead="\n".join([line] * 12))))
    size = re.search(r'idx="1".*?sz="(\d+)"', xml, re.S)
    assert size and 1100 <= int(size.group(1)) < 1800
    with pytest.raises(ComponentError, match="split the slide"):
        _drawn(tmp_path, content("C", lead="\n".join([line] * 40)))


# The closing slide


def test_the_closing_slide_sets_its_list_in_two_columns(tmp_path: Path):
    links = "\n".join(f"Link {n}" for n in range(9))
    slide = content("Sources", lead=links, layout="closing")
    xml = slide_xml(_drawn(tmp_path, slide, yml="date: May 2030\n"))
    assert _background(xml) == fill(NIGHT), "night is the default of a closing slide"
    _, left, right, author, *_ = boxes(xml)
    assert left.right < right.x and left.y == right.y
    assert max(left.bottom, right.bottom) < author.y
    assert slide_text(named(xml, "Date")) == "May 2030"
    assert xml.count('<p:ph idx="1"/>') == 1
    assert [f"Link {n}" in xml for n in range(9)] == [True] * 9


@pytest.mark.parametrize(
    ("slide", "message"),
    [
        (content("C", lead="a", layout="closing", tone="white"), "needs tone=night or tone=deep"),
        (content("C", layout="closing"), "takes a slide with one list"),
        (content("C", lead="a", layout="open"), "layout=open is unknown"),
        (content("C", lead="a", picture="photo.jpg"), "picture= belongs on a section"),
    ],
)
def test_a_layout_that_cannot_be_drawn_is_refused(slide: Slide, message: str, tmp_path: Path):
    with pytest.raises(ComponentError, match=re.escape(message)):
        _drawn(tmp_path, slide)


def test_a_deck_of_every_kind_of_slide_is_complete(tmp_path: Path):
    link = item("A", "see")
    deck = _drawn(
        tmp_path,
        title_slide("T", "Sub", "Ann"),
        contents(("S", 3)),
        section("S", picture="photo.jpg"),
        content("C", listed("points", link)),
        content("Sources", lead="a\nb", layout="closing"),
        yml=COVER,
    )
    assert undeclared_parts(deck) == set()
    for number in range(1, 6):
        slide_xml(deck, number)
