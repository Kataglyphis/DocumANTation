"""The template: title, contents, section, content and closing slides, and their tones."""

from __future__ import annotations

import itertools
import re
import zipfile
from pathlib import Path

import pytest
from pptx_deck import (
    TWO,
    Slide,
    boxes,
    content,
    contents,
    contrast,
    draw_deck,
    item,
    listed,
    marker,
    named,
    part,
    placeholder,
    section,
    slide_xml,
    source,
    title_slide,
    write_deck,
)

from md2pdfLib.presentation.pptx import deck_info, registry
from md2pdfLib.presentation.pptx.content import Item, Run
from md2pdfLib.presentation.pptx.deck_info import read_metadata, slide_text
from md2pdfLib.presentation.pptx.drawing import ComponentError
from md2pdfLib.presentation.pptx.geometry import FOOT_BASELINE, RIGHT, SLIDE, across, down, points
from md2pdfLib.presentation.pptx.pptx_common import MD2PDF_ROOT, brand_tokens, undeclared_parts
from md2pdfLib.presentation.pptx.slides import draw_slides
from md2pdfLib.presentation.pptx.style_code import CODE_BOX_NAME
from md2pdfLib.presentation.pptx.title_slide import title_spacing
from md2pdfLib.presentation.pptx.tones import ACCENT, DEEP, NIGHT, TONES, fill
from md2pdfLib.presentation.pptx.typeset import Style, measure


def _run(text: str) -> str:
    return f"<a:r><a:rPr/><a:t>{text}</a:t></a:r>"


def _shapes(xml: str) -> list[str]:
    return re.findall(r"<p:sp>.*?</p:sp>", xml, re.S)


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


@pytest.mark.parametrize(
    ("line", "text"),
    [
        ("date: May 2030  # the talk", "May 2030"),
        ("date: \"C# and 'R'\"  # quoted", "C# and 'R'"),
        ("date: 'it''s #1'", "it's #1"),
        ("date: # nothing yet", None),
        ('date: "\\u00e9t\\u00e9"', "\u00e9t\u00e9"),
        ("date:\n  - Ann\n  - 'Ben'", "Ann, Ben"),
    ],
)
def test_deck_yml_is_read_as_yaml_reads_one_line(line: str, text: str | None, tmp_path: Path):
    own = tmp_path / "deck.yml"
    own.write_text(f"{line}\ncover: a.jpg\n", encoding="utf-8")
    values = read_metadata(own)
    assert values.get("date") == text
    assert values["cover"] == "a.jpg"


# Title slide


def test_the_title_slide_is_large_type_on_night(tmp_path: Path):
    deck = draw_deck(tmp_path, title_slide("AI on RISC-V", "Vision", "Ann Author", date="May 2030"))
    xml = slide_xml(deck)
    assert _background(xml) == fill(NIGHT)
    size = re.search(r'type="ctrTitle".*?sz="(\d+)"', xml, re.S)
    assert size and int(size.group(1)) >= 9000
    assert slide_text(named(xml, "Author")) == "Ann Author"
    assert slide_text(named(xml, "Date")) == "May 2030"
    assert boxes(named(xml, "Author"))[0].right < boxes(named(xml, "Date"))[0].x


def test_the_author_leaves_the_subtitle(tmp_path: Path):
    deck = draw_deck(tmp_path, title_slide("T", "Vision", "Ann Author"), yml="subtitle: Vision\n")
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


@pytest.mark.parametrize(("title", "baseline"), [("Decision", 0.630), ("Deploying", 0.600)])
def test_a_title_with_a_descender_stands_higher(title: str, baseline: float, tmp_path: Path):
    """Its letters would touch the subtitle."""
    shape = _shapes(slide_xml(draw_deck(tmp_path, title_slide(title))))[0]
    size = re.search(r'sz="(\d+)"', shape)
    assert size
    pitch, _ = title_spacing(title, 1)
    style = Style(int(size.group(1)), "", bold=True, pitch=pitch)
    assert boxes(shape)[0].y + style.ascent == pytest.approx(down(baseline), abs=2)


def test_a_deck_without_a_deck_yml_has_todays_date(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Pandoc drops LaTeX's \\today, so the title slide it writes has no date."""
    shared = tmp_path / "metadata.yml"
    shared.write_text("title: T\ndate: \\today\n", encoding="utf-8")
    monkeypatch.setattr(deck_info, "PRESENTATION_METADATA", shared)
    path = write_deck(tmp_path / "shared.pptx", title_slide("T", "S", "Ann"))
    draw_slides(path)
    today = slide_text(named(slide_xml(path), "Date"))
    assert re.fullmatch(r"[A-Z][a-z]+ \d{1,2}, \d{4}", today)


def test_several_authors_share_one_line_and_the_subtitle_keeps_its_words(tmp_path: Path):
    slide = title_slide("Line one", "Vision", "Ann", "Ben", date="May")
    broken = slide.body.replace("Line one</a:t></a:r>", "Line</a:t></a:r><a:br/>" + _run("two"))
    broken = broken.replace(_run("Vision"), _run("A ") + '<a:r><a:rPr b="1"/><a:t>bold</a:t></a:r>')
    xml = slide_xml(draw_deck(tmp_path, slide._replace(body=broken), yml="subtitle: x\n"))
    assert slide_text(named(xml, "Author")) == "Ann, Ben"
    assert slide_text(_shapes(xml)[0]) == "Line\ntwo"
    assert re.search(r'b="1"[^>]*>(?:(?!</a:r>).)*<a:t>bold</a:t>', xml), "bold stays bold"


@pytest.mark.parametrize(
    ("slide", "message"),
    [
        (title_slide("Extraordinarilylongunbreakablewords " * 9), "title does not fit at 40 pt"),
        (title_slide("T", "word " * 60, "Ann"), "does not fit at 14 pt"),
        (title_slide("T", "S", "Ann " * 40, date="May 2030"), "shorten author: or date:"),
    ],
)
def test_a_title_slide_that_cannot_be_read_is_refused(slide: Slide, message: str, tmp_path: Path):
    with pytest.raises(ComponentError, match=re.escape(message)):
        draw_deck(tmp_path, slide, yml="subtitle: x\n")


COVER = """\
cover: photo.jpg
cover-tag: eye
cover-box: "0.45,0.4,0.24,0.1"
cover-focus: "0.5,0.45"
"""


def test_a_cover_stands_beside_text_on_its_left(tmp_path: Path):
    xml = slide_xml(draw_deck(tmp_path, title_slide("AI"), yml=COVER))
    picture = named(xml, "Picture photo.jpg")
    [box] = boxes(picture)
    assert box.x == across(0.294) and box.right == pytest.approx(SLIDE.right, abs=2)
    assert (box.y, box.bottom) == (0, SLIDE.bottom)
    assert xml.index(picture) < xml.index('name="Shade"') < xml.index('type="ctrTitle"')
    assert 'name="Shade below"' in xml


def test_a_cover_fills_the_slide_behind_text_on_its_right(tmp_path: Path):
    yml = COVER.replace('"0.45,', '"0.05,') + "cover-text: right\n"
    deck = draw_deck(tmp_path, title_slide("AI on RISC-V"), yml=yml)
    xml = slide_xml(deck)
    assert boxes(named(xml, "Picture photo.jpg")) == [SLIDE]
    title = next(sp for sp in _shapes(xml) if "ctrTitle" in sp)
    assert boxes(title)[0].x > across(0.4)
    assert undeclared_parts(deck) == set()


def test_the_frame_stays_on_what_it_marks_when_the_cover_is_cropped(tmp_path: Path):
    xml = slide_xml(draw_deck(tmp_path, title_slide("T"), yml=COVER))
    frame, picture = (boxes(named(xml, name))[0] for name in ("Frame eye", "Picture photo.jpg"))
    # The photo is portrait, so it fills the width of its area and x keeps its share.
    assert frame.x == pytest.approx(picture.x + 0.45 * picture.cx, abs=across(0.004))
    assert frame.cx == pytest.approx(0.24 * picture.cx, abs=across(0.004))
    assert frame.cy > down(0.1), "the crop enlarges the height"


@pytest.mark.parametrize(
    ("yml", "message"),
    [
        ("cover: missing.jpg\n", "no picture missing.jpg"),
        ("cover: photo.jpg\ncover-text: middle\n", "cover-text: middle"),
        ('cover: photo.jpg\ncover-box: "1,2"\n', 'cover-box="1,2" needs 4 shares'),
        ('cover: photo.jpg\ncover-box: "0.1,0.0,0.2,0.05"\n', "leaves the visible part"),
        ('cover: photo.jpg\ncover-box: "0.4,0.9,0.2,0.05"\n', "leaves the visible part"),
        (COVER.replace('"0.45,0.4,0.24', '"0.02,0.4,0.9'), "runs through the title"),
        ("cover-focus: '0.5,0.5'\n", "cover-focus: describes the cover, and cover: is missing"),
        ("cover: photo.jpg\ncover-tag: eye\n", "cover-tag: names the frame, and cover-box:"),
        ('cover-tag: "a \\x"\n', "deck.yml: cannot read"),
    ],
)
def test_a_cover_that_cannot_be_drawn_is_refused(yml: str, message: str, tmp_path: Path):
    with pytest.raises(ComponentError, match=re.escape(message)):
        draw_deck(tmp_path, title_slide("A long title"), yml=yml)


# Contents


def _chapters(*names: str, slides: int = 2) -> list[Slide]:
    """A title, the contents and chapters of *slides* slides each."""
    starts = [(name, 3 + n * slides) for n, name in enumerate(names)]
    out = [title_slide("T"), contents(*starts)]
    for name in names:
        out += [section(name), *(content(f"{name} {n}") for n in range(1, slides))]
    return out


def test_the_contents_come_from_the_deck_and_link_to_it(tmp_path: Path):
    slides = [
        title_slide("T"),
        contents(("One & only", 3), ("Two", 6)),
        section("One & only"),
        content("a"),
        content("b"),
        section("Two"),
    ]
    deck = draw_deck(tmp_path, *slides, yml="toc-title: Inhalt\n")
    xml = slide_xml(deck, 2)
    rels = part(deck, "ppt/slides/_rels/slide2.xml.rels")
    assert "Inhalt" in xml and "Table of Contents" not in xml
    theme = MD2PDF_ROOT / "presentation" / "latex" / "beamerthemebrand.sty"
    for words in (xml, theme.read_text("utf-8")):
        assert "One block is one slide" in words, "PowerPoint and Beamer say the same"
    assert 'name="2 slides"' in xml, "the frames of the first chapter behind its section slide"
    for number, start in ((1, 3), (2, 6)):
        assert slide_text(named(xml, f"Page {number}")) == str(start)
        target = re.search(r'hlinkClick r:id="(\w+)"', named(xml, f"Chapter {number}"))
        assert target and re.search(f'Id="{target.group(1)}"[^>]*Target="slide{start}.xml"', rels)


def test_only_a_link_to_every_chapter_in_turn_makes_the_contents(tmp_path: Path):
    """A slide of the author's own that links to one chapter keeps its text."""
    slides = _chapters("One", "Two")
    slides[1] = contents(("One", 3))
    xml = slide_xml(draw_deck(tmp_path, *slides), 2)
    assert "Table of Contents" in xml and "One block is one slide" not in xml
    slides[1] = contents(("Two", 5), ("One", 3))
    assert "One block is one slide" not in slide_xml(draw_deck(tmp_path, *slides), 2)


def test_a_contents_slide_without_a_chapter_leaves_the_deck(tmp_path: Path):
    slides = title_slide("T"), contents(), content("Only", lead="a")
    deck = draw_deck(tmp_path, *slides)
    with zipfile.ZipFile(deck) as z:
        names = z.namelist()
    assert "ppt/slides/slide2.xml" not in names
    assert "ppt/slides/_rels/slide2.xml.rels" not in names
    for name in ("[Content_Types].xml", "ppt/_rels/presentation.xml.rels"):
        assert "slides/slide2.xml" not in part(deck, name)
    assert re.findall(r'r:id="(\w+)"', part(deck, "ppt/presentation.xml")) == ["rId1", "rId3"]
    assert "Only" in slide_xml(deck, 3)


@pytest.mark.parametrize(
    "own",
    [content("Questions?"), Slide("Title and Content", placeholder('idx="1"', "Questions?"))],
    ids=["nothing but a title", "no title"],
)
def test_an_authors_slide_stays_in_a_deck_without_chapters(own: Slide, tmp_path: Path):
    deck = draw_deck(tmp_path, title_slide("T"), own, content("Only", lead="a"))
    assert "Questions?" in slide_xml(deck, 2)


def test_the_rows_of_a_long_contents_slide_do_not_touch(tmp_path: Path):
    """The docs name 17 as the most chapters a deck can have."""
    xml = slide_xml(draw_deck(tmp_path, *_chapters(*(f"Part {n}" for n in range(17)))), 2)
    rows = [boxes(named(xml, f"Chapter {number}"))[0] for number in range(1, 18)]
    size = re.search(r'sz="(\d+)"', named(xml, "Chapter 1"))
    assert size and int(size.group(1)) >= 1400
    letters = points(int(size.group(1)) / 100)
    assert all(b.y - a.y > letters for a, b in itertools.pairwise(rows))
    assert rows[-1].bottom <= SLIDE.bottom


def test_equal_chapters_get_equal_frames_that_end_before_the_page_number(tmp_path: Path):
    xml = slide_xml(draw_deck(tmp_path, *_chapters("One", "Two", slides=17)), 2)
    frames = [boxes(box)[0] for box in _shapes(xml) if "16 slides" in box]
    assert len(frames) == 2 and frames[0].cx == frames[1].cx
    assert frames[0].right <= boxes(named(xml, "Page 1"))[0].x


@pytest.mark.parametrize(
    ("names", "yml", "message"),
    [
        ([f"Part {n}" for n in range(18)], "", "no room for 18 sections; join some of them"),
        (["One", "A name that goes on and on " * 3], "", "is too long for the contents slide"),
        (["One"], f"toc-title: {'Contents ' * 9}\n", "does not fit at 22 pt"),
    ],
)
def test_a_contents_slide_that_would_overlap_is_refused(
    names: list[str], yml: str, message: str, tmp_path: Path
):
    with pytest.raises(ComponentError, match=re.escape(message)):
        draw_deck(tmp_path, *_chapters(*names, slides=1), yml=yml)


# Section slides


def test_a_section_takes_a_picture_from_the_root_of_the_repository(tmp_path: Path):
    """The beamer slides name theirs so, and both formats read the same Markdown."""
    photo = "md2pdfLib/book/template/latex/logos/Engine_logo.png"
    assert "Picture Engine_logo.png" in slide_xml(draw_deck(tmp_path, section("S", picture=photo)))


def test_sections_take_turns_between_two_tones(tmp_path: Path):
    deck = draw_deck(tmp_path, *(section(f"Part {n}") for n in range(4)))
    colors = [_background(slide_xml(deck, n)) for n in (1, 2, 3, 4)]
    assert colors == [fill(ACCENT), fill(DEEP)] * 2
    assert [slide_text(named(slide_xml(deck, n), "Chapter number")) for n in (1, 2)] == ["1", "2"]


@pytest.mark.parametrize(
    ("attrs", "neighbour"),
    [
        ({"line": "One sentence."}, "Sentence"),
        ({"picture": "photo.jpg"}, "Picture photo.jpg"),
    ],
)
def test_a_number_of_more_digits_stays_off_the_sentence_and_the_picture(
    attrs: dict[str, str], neighbour: str, tmp_path: Path
):
    deck = draw_deck(tmp_path, *(section(f"Part {n}", **attrs) for n in range(1, 101)))
    for number in (9, 10, 12, 100):
        xml = slide_xml(deck, number)
        shape, beside = named(xml, "Chapter number"), boxes(named(xml, neighbour))[0]
        size = re.search(r'sz="(\d+)"', shape)
        assert size
        [digits] = boxes(shape)
        end = digits.x + measure(str(number), Style(int(size.group(1)), "", bold=True))
        assert max(end, digits.right) <= beside.x


def test_a_long_section_title_makes_the_number_smaller(tmp_path: Path):
    long = "A chapter name of three lines at the largest size"
    beside = {"picture": "photo.jpg", "line": "One sentence."}
    deck = draw_deck(tmp_path, section("Short", **beside), section(long, **beside))
    numbers = [named(slide_xml(deck, n), "Chapter number") for n in (1, 2)]
    sizes = [int(found.group(1)) for n in numbers if (found := re.search(r'sz="(\d+)"', n))]
    assert sizes[0] == 29000 > sizes[1]
    title = boxes(next(sp for sp in _shapes(slide_xml(deck, 2)) if 'type="title"' in sp))[0]
    assert boxes(numbers[1])[0].bottom < title.bottom


def test_a_section_has_a_picture_on_its_right_and_text_on_its_left(tmp_path: Path):
    attrs = {"tone": "night", "picture": "photo.jpg", "focus": "0.5,0.3", "line": "One sentence."}
    xml = slide_xml(draw_deck(tmp_path, section("A long name of a chapter", **attrs)))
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
        draw_deck(tmp_path, section("S", figure="stats"))
    with pytest.raises(ComponentError, match="figure=pie is unknown"):
        draw_deck(tmp_path, section("S", figure="pie"))
    with pytest.raises(ComponentError, match="needs tone=deep or tone=night"):
        draw_deck(tmp_path, section("S", figure="stats", tone="accent"))


@pytest.mark.parametrize(
    ("attrs", "message"),
    [
        ({"tone": "white"}, "a section slide is accent, deep, night, not white"),
        ({"tone": "pink"}, "tone=pink is unknown"),
        ({"picture": "photo.jpg", "figure": "chip"}, "a picture or a figure, not both"),
        ({"layout": "closing"}, "belongs on a content slide"),
        ({"picture": "photo.jpg", "focus": "left"}, 'focus="left" needs 2 shares'),
        ({"line": "word " * 200}, "does not fit"),
        ({"focus": "0.5,0.5"}, "focus= describes a picture, and picture= is missing"),
        ({"alt": "A cat"}, "alt= describes a picture, and picture= is missing"),
    ],
)
def test_a_section_that_cannot_be_drawn_is_refused(
    attrs: dict[str, str], message: str, tmp_path: Path
):
    with pytest.raises(ComponentError, match=f"slide 'Part': .*{re.escape(message)}"):
        draw_deck(tmp_path, section("Part", **attrs))


@pytest.mark.parametrize("attrs", [{}, {"picture": "photo.jpg"}])
def test_a_section_title_that_needs_too_many_lines_is_refused(
    attrs: dict[str, str], tmp_path: Path
):
    with pytest.raises(ComponentError, match="the title does not fit at 30 pt; shorten it"):
        draw_deck(tmp_path, section("A name that is far too long " * 5, **attrs))


# Content slides


@pytest.mark.parametrize("tone", TONES)
def test_a_content_slide_takes_its_tone(tone: str, tmp_path: Path):
    slide = content("Title", listed("points", item("A", "text")), source("Source: x"), tone=tone)
    xml = slide_xml(draw_deck(tmp_path, slide))
    background = TONES[tone].background
    assert _background(xml) == fill(background)
    assert ("overrideClrMapping" in xml) == (tone in ("deep", "night", "accent"))
    assert "Brand Slide " not in xml.replace("Brand Slide Number", ""), "the marker is gone"
    for name in ("Source", "Brand Slide Number"):
        assert contrast(named(xml, name), background) >= 4.5


def test_the_foot_line_has_the_source_left_and_the_page_right(tmp_path: Path):
    xml = slide_xml(draw_deck(tmp_path, content("Title", source("Source: x"))))
    foot, page = (boxes(named(xml, name))[0] for name in ("Source", "Brand Slide Number"))
    assert page.right == RIGHT
    assert foot.right <= page.x
    assert all(box.y < FOOT_BASELINE < box.bottom <= SLIDE.bottom for box in (foot, page))
    # A field, not a placeholder, which viewers hide without header and footer settings.
    assert 'type="slidenum"' in named(xml, "Brand Slide Number")


def test_a_link_without_a_colour_is_readable_on_every_tone(tmp_path: Path):
    """The slide's colour map decides which theme slot such a link takes."""
    for tone, slot in {"night": "accent1", "deep": "accent1", "accent": "accent3"}.items():
        xml = slide_xml(draw_deck(tmp_path, content("T", lead="a", tone=tone)))
        assert f'hlink="{slot}"' in xml
        assert contrast(f'<a:schemeClr val="{slot}"', TONES[tone].background) >= 4.5


def test_a_background_picture_of_pandocs_stays_unless_the_slide_names_a_tone(tmp_path: Path):
    picture = "<p:bg><p:bgPr><a:blipFill/><a:effectLst/></p:bgPr></p:bg>"

    def drawn(**attrs: str) -> str:
        slide = write_deck(tmp_path / "x.pptx", content("T", lead="a", **attrs))
        with zipfile.ZipFile(slide) as z:
            parts = {name: z.read(name) for name in z.namelist()}
        name = "ppt/slides/slide1.xml"
        parts[name] = parts[name].replace(b"<p:cSld>", b"<p:cSld>" + picture.encode())
        with zipfile.ZipFile(slide, "w") as z:
            for each, data in parts.items():
                z.writestr(each, data)
        draw_slides(slide)
        return slide_xml(slide)

    assert picture in drawn()
    assert picture in drawn(layout="closing"), "its text still turns white"
    assert 'bg1="dk1"' in drawn(layout="closing")
    assert picture not in drawn(tone="deep") and drawn(tone="deep").count("<p:bg>") == 1


def test_a_link_to_a_heading_jumps_to_its_slide(tmp_path: Path):
    linked = Item((Run("See "), Run("the end", link="#the-end")))
    slides = content("One", listed("points", linked)), content("The end", lead="a", id="the-end")
    deck = draw_deck(tmp_path, *slides)
    found = re.search(r'r:id="(\w+)" action="ppaction://hlinksldjump"', slide_xml(deck))
    assert found
    relation = re.search(
        rf'Id="{found.group(1)}"[^>]*>', part(deck, "ppt/slides/_rels/slide1.xml.rels")
    )
    assert relation and 'Target="slide2.xml"' in relation.group(0)
    assert "External" not in relation.group(0)
    with pytest.raises(ComponentError, match="no slide has the heading that the link #the-end"):
        draw_deck(tmp_path, slides[0])


def _figure(tag: str) -> str:
    return f'<p:{tag}><a:off x="548640" y="1028700"/><a:ext cx="900" cy="900"/></p:{tag}>'


@pytest.mark.parametrize("own", [_figure("pic"), _figure("graphicFrame"), CODE_BOX_NAME])
def test_a_component_never_covers_what_pandoc_placed(own: str, tmp_path: Path):
    slide = content("T", listed("points", item("A")))
    if own == CODE_BOX_NAME:
        own = placeholder("", "x = 1", name=f"{own} 9001").replace("<p:ph />", "")
    with pytest.raises(ComponentError, match="cannot stand beside a component"):
        draw_deck(tmp_path, slide._replace(body=slide.body + own))


def test_a_component_in_pandocs_columns_is_refused(tmp_path: Path):
    slide = content("T", listed("points", item("A")))._replace(layout=TWO)
    with pytest.raises(ComponentError, match="cannot stand in columns; use ::: row"):
        draw_deck(tmp_path, slide)


@pytest.mark.parametrize("slide", [title_slide("T"), section("S")])
def test_a_component_where_no_code_draws_one_stops_the_build(slide: Slide, tmp_path: Path):
    marked = slide._replace(body=slide.body + marker(listed("points", item("A"))))
    with pytest.raises(ComponentError, match="a component has no place on this kind of slide"):
        draw_deck(tmp_path, marked)


def test_text_must_stand_before_the_components(tmp_path: Path):
    slide = content("T", listed("points", item("A")), lead="before")
    twice = slide._replace(body=slide.body + placeholder('idx="1"', "after"))
    with pytest.raises(ComponentError, match="text must stand before the components"):
        draw_deck(tmp_path, twice)
    with pytest.raises(ComponentError, match="a slide has one ::: source"):
        draw_deck(tmp_path, content("T", source("a"), source("b")))


def test_only_content_slides_have_a_page_number(tmp_path: Path):
    deck = draw_deck(tmp_path, title_slide("T"), contents(("S", 3)), section("S"), content("C"))
    numbered = ["Brand Slide Number" in slide_xml(deck, n) for n in (1, 2, 3, 4)]
    assert numbered == [False, False, False, True]


# The closing slide


def test_the_closing_slide_sets_its_list_in_two_columns(tmp_path: Path):
    links = "\n".join(f"Link {n}" for n in range(9))
    slide = content("Sources", lead=links, layout="closing")
    xml = slide_xml(draw_deck(tmp_path, slide, yml="date: May 2030\n"))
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
        (content("C", listed("points", item("A")), lead="a", layout="closing"), "not ::: points"),
        (content("C", lead="a line\n" * 60, layout="closing"), "do not fit in two columns"),
    ],
)
def test_a_layout_that_cannot_be_drawn_is_refused(slide: Slide, message: str, tmp_path: Path):
    with pytest.raises(ComponentError, match=re.escape(message)):
        draw_deck(tmp_path, slide)


def test_a_closing_slide_keeps_its_source_line(tmp_path: Path):
    slide = content("Sources", source("Source: x"), lead="a\nb", layout="closing")
    xml = slide_xml(draw_deck(tmp_path, slide))
    assert slide_text(named(xml, "Source")) == "Source: x"


def test_a_deck_of_every_kind_of_slide_is_complete(tmp_path: Path):
    link = item("A", "see")
    deck = draw_deck(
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
