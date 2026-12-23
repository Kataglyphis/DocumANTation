"""Photos and bands: what they paint, what the title does beside them, and what is refused."""

from __future__ import annotations

import re
import zipfile
from pathlib import Path

import pytest
from deck_pictures import (
    TEXT,
    band,
    mark,
    one,
    photo,
    picture,
    row,
    text_color,
    texts,
    title,
    write_pictures,
)
from pptx_deck import (
    BODY,
    MakeContext,
    boxes,
    content,
    contrast,
    draw_deck,
    item,
    listed,
    named,
    slide_xml,
    source,
    table,
)

from md2pdfLib.presentation.pptx.components import draw
from md2pdfLib.presentation.pptx.content import Image, Run, Spec
from md2pdfLib.presentation.pptx.drawing import ComponentError, Drawn
from md2pdfLib.presentation.pptx.geometry import LEFT, RIGHT, SLIDE, Box, across, down
from md2pdfLib.presentation.pptx.tones import TONES


@pytest.fixture(autouse=True)
def _photo(tmp_path: Path) -> None:
    write_pictures(tmp_path)


# Beside the title


@pytest.mark.parametrize("right", [True, False])
def test_a_high_photo_moves_the_title_and_the_source_line_beside_it(tmp_path: Path, right: bool):
    pair = [TEXT, photo()] if right else [photo(), TEXT]
    name = "The K3 has to find objects in pictures"
    xml = slide_xml(draw_deck(tmp_path, content(name, row(*pair), source("Source: here"))))
    area = picture(xml)
    assert (area.y, area.bottom) == (0, SLIDE.bottom)
    assert (area.right == SLIDE.right) if right else (area.x == 0)
    for text in (title(xml), one(xml, "Source")):
        assert not text.meets(area), "a line runs into the picture"
        assert text.x == LEFT if right else text.right <= RIGHT
    assert one(xml, "A").y >= title(xml).y + down(0.15), "the points start under both lines"
    head = next(sp for sp in texts(xml) if 'type="title"' in sp)
    assert 'sz="3000"' in head, "a second line comes before a smaller size"
    # The source stands on the slide; the page number stands on whatever is at the right.
    assert contrast(text_color(named(xml, "Source")), TONES["white"].background) >= 4.5
    ground = TONES["night" if right else "white"].background
    assert contrast(text_color(texts(xml)[-1]), ground) >= 4.5


@pytest.mark.parametrize("own", [photo(), band(TEXT, tone="deep")])
@pytest.mark.parametrize("left", [True, False])
def test_all_texts_beside_a_ground_have_one_margin(tmp_path: Path, own: Spec, left: bool):
    points = listed("points", item("One", "text"), columns="1")
    pair = (own, points) if left else (points, own)
    slide = content("The K3 has to find objects", row(*pair), source("Source: here"))
    xml = slide_xml(draw_deck(tmp_path, slide))
    lines = title(xml), one(xml, "One"), one(xml, "Source")
    assert len({line.x for line in lines}) == 1
    ground = picture(xml) if own.kind == "photo" else one(xml, "Band deep")
    margin = across(0.035)
    if left:
        assert lines[0].x == pytest.approx(ground.right + margin, abs=2)
    else:
        assert lines[0].x == LEFT and lines[1].right <= ground.x - margin + 2


def test_a_text_beside_a_low_band_starts_as_high_as_the_text_on_it(tmp_path: Path):
    points = listed("points", item("One", "text"), columns="1")
    pair = row(points, band(TEXT, tone="deep"), height="0.4")
    xml = slide_xml(draw_deck(tmp_path, content("T", pair, listed("points", item("Two")))))
    assert one(xml, "One").y == one(xml, "A").y == one(xml, "Band deep").y + down(0.035)
    assert one(xml, "Two").y > one(xml, "Band deep").bottom


def test_a_figure_ends_a_margin_before_a_ground(context: MakeContext):
    pair = row(table("table", ["Board", "ms"], ["A", "1"]), band(TEXT, tone="deep"))
    drawn = draw(pair, BODY, context())
    figure = boxes("".join(drawn.shapes))[0]
    ground = boxes("".join(drawn.behind))[0]
    assert figure.x == BODY.x
    assert figure.right == pytest.approx(ground.x - across(0.035), abs=2)


def test_a_row_at_the_foot_reports_how_far_its_texts_reach(context: MakeContext):
    room = BODY._replace(y=down(0.5), cy=down(0.4))
    foot = context().within(SLIDE._replace(y=room.y, cy=SLIDE.bottom - room.y))
    long = listed("points", *(item(name, "text") for name in ("One", "Two")), columns="1")
    drawn = draw(row(long, band(listed("points", item("A")), tone="deep")), room, foot)
    assert drawn.cy == one("".join(drawn.shapes), "Two").bottom - room.y


def test_a_row_without_a_ground_keeps_its_columns(context: MakeContext):
    pair = [listed("points", item(name, "text"), columns="1") for name in ("One", "Two")]
    xml = "".join(draw(row(*pair), BODY, context()).shapes)
    assert (one(xml, "One").x, one(xml, "One").y) == (BODY.x, BODY.y)


def test_a_long_source_line_beside_a_photo_keeps_the_figures_above_it(tmp_path: Path):
    chart = table("chart", ["Board", "ms"], ["A", "1"], ["B", "2"])
    long = source("Source: a line that is short on a slide, and long beside a picture of any kind")
    xml = slide_xml(draw_deck(tmp_path, content("T", row(chart, photo()), long)))
    frame = re.findall(r"<p:graphicFrame>.*?</p:graphicFrame>", xml, re.S)[0]
    x, y, cx, cy = map(
        int, re.findall(r'<p:xfrm>.*?x="(\d+)" y="(\d+)".*?cx="(\d+)" cy="(\d+)"', frame)[0]
    )
    assert Box(x, y, cx, cy).bottom <= one(xml, "Source").y


def test_a_chart_beside_a_high_photo_is_stored_once(tmp_path: Path):
    chart = table("chart", ["Board", "ms"], ["A", "1"], ["B", "2"])
    deck = draw_deck(tmp_path, content("T", row(chart, photo())))
    assert slide_xml(deck).count("<p:graphicFrame>") == 1
    with zipfile.ZipFile(deck) as archive:
        charts = [name for name in archive.namelist() if name.startswith("ppt/charts/chart")]
    assert len(charts) == 1, "the first of two passes leaves nothing behind"


def test_a_photo_that_ends_above_the_foot_starts_under_the_title(tmp_path: Path):
    slide = content("T", row(TEXT, photo(), height="0.4"), TEXT)
    xml = slide_xml(draw_deck(tmp_path, slide))
    assert picture(xml).y >= title(xml).bottom - down(0.03)
    assert picture(xml).bottom < SLIDE.bottom
    assert title(xml).x == LEFT and "Shade top" not in xml
    assert one(xml, "Caption").bottom <= picture(xml).bottom - down(0.03)


def test_scrim_top_lets_the_title_run_over_a_half(tmp_path: Path):
    name = "A title that is as wide as the whole slide"
    slides = [
        content(name, row(TEXT, photo(**attrs)), tone="night")
        for attrs in ({}, {"scrim": "top,left"})
    ]
    deck = draw_deck(tmp_path, *slides)
    beside, over = slide_xml(deck, 1), slide_xml(deck, 2)
    assert not title(beside).meets(picture(beside)) and "Shade top" not in beside
    assert title(over).meets(picture(over))
    assert one(over, "Shade top").cx == picture(over).cx
    assert one(over, "Blend left").x == pytest.approx(picture(over).x, abs=across(0.002))


def test_two_photos_need_the_shade_for_the_title(tmp_path: Path):
    with pytest.raises(ComponentError, match="nothing is left for the title .* scrim=top"):
        draw_deck(tmp_path, content("T", row(photo(), photo())))
    slide = content("T", row(photo(scrim="top"), photo(scrim="top")), tone="night")
    assert slide_xml(draw_deck(tmp_path, slide)).count("Shade top") == 2


def test_two_bands_tell_the_author_what_a_title_needs(tmp_path: Path):
    pair = row(band(TEXT, tone="deep"), band(TEXT, tone="night"))
    with pytest.raises(ComponentError, match="give the slide tone=night or tone=deep"):
        draw_deck(tmp_path, content("T", pair))
    assert slide_xml(draw_deck(tmp_path, content("T", pair, tone="night")))


def test_the_two_photos_of_a_slide_meet_without_a_seam(tmp_path: Path):
    slide = content("T", row(photo(scrim="top"), photo(scrim="top")), tone="night")
    xml = slide_xml(draw_deck(tmp_path, slide))
    left, right = (boxes(pic)[0] for pic in re.findall(r"<p:pic>.*?</p:pic>", xml, re.S))
    assert left.x == 0 and left.right == right.x and right.right == SLIDE.right


# A picture up to the edges


def _over_white(xml: str, name: str, y: int) -> str:
    """The colour of a white picture at *y* under the shade called *name*."""
    shape = named(xml, name)
    box = boxes(shape)[0]
    stops = re.findall(r'<a:gs pos="(\d+)">.*?(?:<a:alpha val="(\d+)"/>.*?)?</a:gs>', shape)
    points = [(int(at) / 100000, int(alpha or 100000) / 100000) for at, alpha in stops]
    at = (y - box.y) / box.cy
    (start, low), (end, high) = next(
        pair for pair in zip(points, points[1:], strict=False) if pair[0][0] <= at <= pair[1][0]
    )
    alpha = low + (high - low) * (at - start) / (end - start)
    night = TONES["night"].background.lstrip("#")
    mixed = [round(int(night[n : n + 2], 16) * alpha + 255 * (1 - alpha)) for n in (0, 2, 4)]
    return "".join(f"{channel:02X}" for channel in mixed)


@pytest.mark.parametrize("tone", ["white", "night"])
def test_every_text_on_a_white_picture_is_readable(tmp_path: Path, tone: str):
    slide = content("T", photo(), source("Source: here"), tone=tone)
    xml = slide_xml(draw_deck(tmp_path, slide))
    assert picture(xml) == SLIDE
    head = next(sp for sp in texts(xml) if 'type="title"' in sp)
    shaded = [(head, "Shade top")]
    shaded += [(named(xml, name), "Shade bottom") for name in ("Caption", "Source")]
    shaded += [(texts(xml)[-1], "Shade bottom")]
    for shape, shade in shaded:
        color = text_color(shape)
        for y in (boxes(shape)[0].y, boxes(shape)[0].bottom):
            assert contrast(color, _over_white(xml, shade, y)) >= 4.5, (shade, color)


def _behind(context, tone: str = "white", box: Box = BODY, area: Box = SLIDE, **attrs: str) -> str:
    """What a photo without a line paints on *area*."""
    spec = photo(caption="", alt="A photo", **attrs)
    return "".join(draw(spec, box, context(tone).within(area)).behind)


def test_the_page_number_has_its_shade_without_a_line_too(context: MakeContext):
    assert "Shade bottom" in _behind(context)
    low = SLIDE._replace(x=across(0.5), cx=across(0.5), cy=down(0.6))
    room = BODY._replace(x=across(0.52), cx=across(0.42), cy=down(0.4))
    assert "Shade bottom" not in _behind(context, box=room, area=low)
    assert "Shade bottom" in _behind(context, box=room, area=low, scrim="bottom")


def test_the_focus_stays_in_view(context: MakeContext):
    def crop(**attrs: str) -> str:
        shape = "".join(draw(photo(**attrs), BODY, context()).behind)
        return re.findall(r"<a:srcRect[^>]*>", shape)[0]

    assert crop(focus="0.5,0.1") != crop(focus="0.5,0.9")


def test_an_alt_text_replaces_the_line(context: MakeContext):
    behind = "".join(draw(photo(alt="What it shows"), BODY, context()).behind)
    assert 'descr="What it shows (photo.jpg)"' in behind
    drawn = draw(photo(caption="", alt="What it shows"), BODY, context())
    assert "Caption" not in "".join(drawn.shapes)


def test_a_side_scrim_runs_from_the_slide_into_the_picture(context: MakeContext):
    def ends(side: str) -> list[str]:
        behind = "".join(draw(photo(scrim=side), BODY, context("night")).behind)
        return re.findall(r'<a:alpha val="(\d+)"/>', named(behind, f"Blend {side}"))

    assert ends("left")[-1] == "0" and ends("right")[0] == "0"


@pytest.mark.parametrize(("tone", "side"), [("night", "left"), ("deep", "left"), ("deep", "right")])
def test_a_side_scrim_covers_the_edge_and_the_other_shades(
    tone: str, side: str, context: MakeContext
):
    behind = _behind(context, tone, scrim=side)
    blend, area = one(behind, f"Blend {side}"), picture(behind)
    assert behind.index(f"Blend {side}") > behind.index("Shade bottom"), "no dark block is left"
    assert blend.x < area.x if side == "left" else blend.right > area.right
    assert area.cx * 0.4 < blend.cx < area.cx * 0.5
    alphas = [
        int(alpha) for alpha in re.findall(r'<a:alpha val="(\d+)"/>', behind.split("Blend")[1])
    ]
    assert any(50000 < alpha < 90000 for alpha in alphas), "it runs out, and does not break off"


@pytest.mark.parametrize("side", ["left", "right"])
def test_the_line_of_a_blended_photo_is_readable(side: str, context: MakeContext):
    drawn = draw(photo(scrim=side), BODY, context("deep"))
    color = text_color(named("".join(drawn.shapes), "Caption"))
    for ground in ("deep", "night"):
        assert contrast(color, TONES[ground].background) >= 4.5


def _marked(text: str, *marks: str) -> Run:
    return Run(text, marks=marks, span=1)


# The whole picture


def test_a_wide_photo_keeps_the_shape_of_a_film(tmp_path: Path):
    spec = photo(path="still.png", caption="Real time, no cuts", fit="wide")
    xml = slide_xml(
        draw_deck(tmp_path, content("The film", spec, source("Own film"), tone="night"))
    )
    area = picture(xml)
    assert area.cx / area.cy == pytest.approx(16 / 9, abs=0.001)
    assert (area.x, area.bottom) == (0, SLIDE.bottom)
    crop = re.findall(r"<a:srcRect([^>]*)/>", xml)[0]
    assert set(re.findall(r'"(\d+)"', crop)) <= {"0"}, "nothing of the film is cut off"
    assert area.cx > across(0.75) and area.y >= title(xml).bottom - down(0.03)
    caption = one(xml, "Caption")
    assert caption.x > area.right and caption.right <= RIGHT
    assert title(xml).x == LEFT
    assert one(xml, "Source").x == caption.x, "the source keeps off the picture"


def test_a_low_wide_photo_leaves_its_line_a_column(tmp_path: Path):
    spec = photo(path="still.png", fit="wide", crop="0,0,1,0.5")
    xml = slide_xml(draw_deck(tmp_path, content("The film", spec)))
    assert one(xml, "Caption").x > picture(xml).right
    assert picture(xml).bottom == SLIDE.bottom


def test_a_source_line_beside_a_wide_photo_has_three_lines(tmp_path: Path):
    film = photo(path="still.png", fit="wide")
    three = source("Source: my own K3 board, December 2026")
    xml = slide_xml(draw_deck(tmp_path, content("The film", film, three)))
    assert named(xml, "Source").count("<a:br") + named(xml, "Source").count("<a:p>") >= 1
    assert one(xml, "Caption").bottom < one(xml, "Source").y
    long = source("Source: a line that is far too long for the narrow room beside a film")
    message = "more than 3 lines in the room that a photo or a band leaves for it; shorten it"
    with pytest.raises(ComponentError, match=message):
        draw_deck(tmp_path, content("The film", film, long))


def test_a_wide_photo_without_a_line_takes_the_width(tmp_path: Path):
    spec = photo(path="still.png", caption="", alt="A film", fit="wide", crop="0,0,1,0.5")
    xml = slide_xml(draw_deck(tmp_path, content("The film", spec)))
    assert picture(xml).cx == SLIDE.cx


def test_an_inset_photo_stands_whole_over_its_line(context: MakeContext):
    drawn = draw(photo(path="still.png", fit="inset"), BODY, context())
    xml = "".join(drawn.shapes)
    area, caption = picture(xml), one(xml, "Caption")
    assert (area.x, area.y) == (BODY.x, BODY.y)
    assert area.cx / area.cy == pytest.approx(16 / 9, abs=0.001)
    assert area.bottom < caption.y and caption.bottom <= BODY.bottom
    assert drawn.cy == caption.bottom - BODY.y


# Bands


def test_a_band_carries_the_foot_of_the_slide(tmp_path: Path):
    slide = content("T", TEXT, band(TEXT, tone="deep"), source("Source: here"))
    xml = slide_xml(draw_deck(tmp_path, slide))
    ground = one(xml, "Band deep")
    assert (ground.x, ground.cx, ground.bottom) == (0, SLIDE.cx, SLIDE.bottom)
    assert ground.y > title(xml).bottom
    number = texts(xml)[-1]
    for shape in (named(xml, "Source"), number):
        color = text_color(shape)
        assert contrast(color, TONES["deep"].background) >= 4.5


@pytest.mark.parametrize("own", ["accent", "soft", "deep", "night", "white"])
@pytest.mark.parametrize("tone", TONES)
def test_every_text_of_a_band_is_readable(own: str, tone: str, context: MakeContext):
    drawn = draw(band(TEXT, tone=own), BODY, context(tone))
    colors = re.findall(r"<a:rPr[^>]*><a:solidFill>(.*?)</a:solidFill>", "".join(drawn.shapes))
    assert colors and all(contrast(c, TONES[own].background) >= 4.5 for c in colors)
    assert bool(drawn.behind) == (own != tone), "a band on its own colour paints nothing"


def test_bands_side_by_side_keep_their_texts_level_and_off_the_edge(tmp_path: Path):
    pair = row(band(TEXT, tone="white"), band(TEXT, tone="deep"), height="0.4")
    xml = slide_xml(draw_deck(tmp_path, content("T", pair, TEXT)))
    ground = one(xml, "Band deep")
    first, second, below = (boxes(sp)[0] for sp in texts(xml) if 'name="A"' in sp)
    assert first.y == second.y == ground.y + down(0.035)
    assert second.x == ground.x + across(0.035)
    assert below.y >= ground.bottom, "the next component starts below the band"


def test_a_band_over_others_is_as_high_as_its_room(tmp_path: Path):
    ground = band(listed("points", item("One")), tone="deep", height="0.4")
    xml = slide_xml(draw_deck(tmp_path, content("T", ground, TEXT)))
    assert one(xml, "Band deep").cy >= down(0.4)
    assert one(xml, "A").y >= one(xml, "Band deep").bottom


def test_a_band_at_the_foot_leaves_what_it_does_not_need(context: MakeContext):
    assert draw(band(TEXT), BODY, context()).cy < down(0.5) < BODY.cy


def test_a_band_as_high_as_the_slide_moves_the_title(tmp_path: Path):
    pair = row(TEXT, band(TEXT, tone="night"))
    xml = slide_xml(draw_deck(tmp_path, content("The two halves of a chip", pair)))
    ground = one(xml, "Band night")
    assert (ground.y, ground.bottom) == (0, SLIDE.bottom)
    assert not title(xml).meets(ground)


# What is refused


@pytest.mark.parametrize(
    ("spec", "message"),
    [
        (Spec("photo", blocks=(*photo().blocks, *photo().blocks)), "holds one picture"),
        (photo(caption=""), "photo.jpg needs a caption or alt="),
        (photo(scrim="middle"), "scrim=middle is unknown; use top, bottom, left, right"),
        (photo(scrim="left"), "needs tone=night or tone=deep"),
        (photo(fit="tall"), "fit=tall"),
        (photo(fit="inset", focus="0.5,0.5"), "does not know focus"),
        (photo(crop="0,0,1,1"), "does not know crop"),
        (photo(fit="wide"), "fit=wide needs the slide for itself; use fit=inset"),
        (photo(fit="inset", crop="0,0,1,0.0001"), "leaves nothing of the picture"),
        (photo(fit="inset", caption="word " * 900), "leaves no room for the picture"),
        (photo(caption="w" * 200), "is too wide for its column"),
        (
            Spec("photo", blocks=(Image("photo.jpg", "x", caption=(_marked("x", "loud"),)),)),
            "does not know .loud",
        ),
        (photo(item("eye")), "'eye' needs a box="),
        (photo(mark("eye", "0.4,0.0,0.2,0.1")), "'eye' leaves the visible part"),
        (
            photo(mark("eye", "0.4,0.5,0.2,0.1"), mark("ear", "0.41,0.5,0.2,0.1")),
            "the names 'eye' and 'ear' lie on each other",
        ),
        (band(tone="deep"), "holds at least one component"),
        (band(TEXT, tone="red"), "tone=red"),
        (listed("band", item("A")), "not a list"),
    ],
)
def test_what_would_look_broken_is_refused(spec: Spec, message: str, context: MakeContext):
    half = context().within(SLIDE._replace(x=across(0.5), cx=across(0.5)))
    box = BODY._replace(x=across(0.5175), cx=RIGHT - across(0.5175))
    with pytest.raises(ComponentError, match=re.escape(message)):
        draw(spec, box, half)


# What the slide does for them


def test_boxes_share_what_both_cover():
    left, low = Box(0, 0, 100, 100), Box(60, 50, 100, 100)
    assert left.common(low) == Box(60, 50, 40, 50)
    assert left.common(Box(300, 300, 5, 5))[2:] == (0, 0)


def test_two_neighbours_leave_the_part_that_neither_covers():
    left, right = Drawn([], 0, clear=Box(100, 0, 900, 50)), Drawn([], 0, clear=Box(0, 0, 600, 50))
    assert Drawn([], 0).around([left, right]).clear == Box(100, 0, 500, 50)
    assert Drawn([], 0).around([left, Drawn([], 0)]).clear == left.clear
