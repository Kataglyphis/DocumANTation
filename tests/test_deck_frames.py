"""The detector's frames on a photo: where they stand, and which words they keep off."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from deck_pictures import TEXT, band, mark, one, photo, picture, row, title, write_pictures
from pptx_deck import BODY, MakeContext, boxes, content, draw_deck, slide_xml, source

from md2pdfLib.presentation.pptx.components import draw
from md2pdfLib.presentation.pptx.drawing import ComponentError
from md2pdfLib.presentation.pptx.geometry import Box, across
from md2pdfLib.presentation.pptx.typeset import Paragraph, Style, as_runs, words_on


@pytest.fixture(autouse=True)
def _pictures(tmp_path: Path) -> None:
    write_pictures(tmp_path)


def test_a_frame_stands_on_its_part_of_the_original(context: MakeContext):
    spec = photo(mark("eye", "0.4,0.4,0.2,0.1"), fit="inset", crop="0.2,0.2,0.6,0.5")
    drawn = "".join(draw(spec, BODY, context()).shapes)
    area, frame = picture(drawn), one(drawn, "Frame eye")
    assert area.cx / area.cy == pytest.approx(900 * 0.6 / (2000 * 0.5), rel=0.01)
    middle = (frame.x + frame.cx / 2 - area.x) / area.cx
    assert middle == pytest.approx((0.5 - 0.2) / 0.6, abs=0.01)
    assert (frame.y - area.y) / area.cy == pytest.approx((0.4 - 0.2) / 0.5, abs=0.02)
    assert ">eye<" in drawn


def test_a_bare_frame_is_named_only_in_its_alt_text(context: MakeContext):
    spec = photo(mark("eye", "0.4,0.4,0.2,0.1", "bare"), fit="inset")
    drawn = "".join(draw(spec, BODY, context()).shapes)
    assert 'descr="Frame around eye"' in drawn and ">eye<" not in drawn


@pytest.mark.parametrize("marks", [(), ("bare",)])
def test_a_frame_ends_with_the_picture(marks: tuple[str, ...], context: MakeContext):
    spec = photo(mark("ear", "0,0,0.3,0.1", *marks), fit="inset", crop="0.004,0.004,0.9,0.9")
    drawn = draw(spec, BODY._replace(cx=across(0.4)), context())
    xml = "".join(drawn.shapes)
    area, (_, box, tag) = picture(xml), drawn.frames[0]
    assert (box.x, box.y) == (area.x, area.y)
    assert all(part.x >= area.x and part.y >= area.y for part in boxes(xml))
    assert not tag if marks else tag and tag.y == area.y, "the name stays inside"


# The words of the slide


@pytest.mark.parametrize(
    ("frame", "words"),
    [
        (mark("eye", "0.1,0.38,0.2,0.05", "bare"), "title"),
        # The frame starts under the title; its name stands above the frame.
        (mark("eye", "0.1,0.4165,0.2,0.05"), "title"),
        (mark("paw", "0.05,0.55,0.2,0.05", "bare"), "caption"),
        (mark("paw", "0.05,0.607,0.2,0.012", "bare"), "source line"),
        (mark("paw", "0.88,0.55,0.08,0.07", "bare"), "page number"),
    ],
)
def test_no_frame_and_no_name_runs_through_words(tmp_path: Path, frame, words: str):
    slide = content("The eyes", photo(frame), source("Source: a line of my own"), tone="night")
    with pytest.raises(ComponentError, match=f"the frame '{frame.text}' lies on the {words}; move"):
        draw_deck(tmp_path, slide)


def test_a_frame_may_stand_beside_words(tmp_path: Path):
    slide = content(
        "Eyes", photo(mark("eye", "0.7,0.5,0.2,0.05")), source("Source: a line"), tone="night"
    )
    xml = slide_xml(draw_deck(tmp_path, slide))
    frame = one(xml, "Frame eye")
    assert frame.y > title(xml).bottom and frame.x > one(xml, "Caption").x


def test_a_frame_in_a_row_keeps_off_the_title_too(tmp_path: Path):
    half = photo(mark("eye", "0.1,0.03,0.6,0.05", "bare"), scrim="top", focus="0.5,0")
    slide = content("A title that is as wide as the whole slide", row(TEXT, half), tone="night")
    with pytest.raises(ComponentError, match="lies on the title"):
        draw_deck(tmp_path, slide)


def test_the_words_of_a_box_are_as_wide_as_their_longest_line():
    line = Paragraph(as_runs("two words"), Style(1400, ""))
    room = Box(100, 200, across(0.5), across(0.5))
    words = words_on(room, [line, Paragraph(as_runs("one"), Style(1400, ""))])
    assert (words.x, words.y, words.cy) == (100, 200, 2 * line.style.line)
    assert words.cx == words_on(room, [line]).cx < across(0.1)


# Each other


def _log(folder: Path, capsys: pytest.CaptureFixture[str], *frames) -> str:
    """What the log says about a photo with *frames*, on either side of a text."""
    pair = TEXT, photo(*frames)
    logs = []
    for cells in (pair, pair[::-1]):
        draw_deck(folder, content("The eyes", row(*cells)))
        logs.append(capsys.readouterr().err)
    assert logs[0] == logs[1]
    return logs[0]


def test_the_build_log_names_frames_that_cross(tmp_path: Path, capsys):
    crossing = mark("cat", "0.1,0.3,0.5,0.2"), mark("dog", "0.3,0.42,0.5,0.2")
    log = _log(tmp_path, capsys, *crossing)
    assert "Note: slide 'The eyes': the frames 'cat' and 'dog' cross; keep them apart" in log
    apart = mark("cat", "0.1,0.3,0.5,0.1"), mark("dog", "0.3,0.5,0.5,0.1")
    assert "cross" not in _log(tmp_path, capsys, *apart)
    inside = mark("cat", "0.1,0.3,0.8,0.3"), mark("eye", "0.4,0.42,0.2,0.05")
    assert "cross" not in _log(tmp_path, capsys, *inside), "a part of a part is no crossing"


def test_the_frames_of_nested_photos_reach_the_slide(tmp_path: Path):
    spec = band(photo(mark("eye", "0.4,0.4,0.2,0.1", "bare"), fit="inset"), tone="deep")
    xml = slide_xml(draw_deck(tmp_path, content("T", row(TEXT, spec))))
    assert re.search('descr="Frame around eye"', xml)
