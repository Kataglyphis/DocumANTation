"""Pictures in a deck: stored once, no larger than needed, cropped around what matters."""

from __future__ import annotations

import re
import shutil
import sys
import zipfile
from collections.abc import Iterator
from pathlib import Path

import pytest
from pptx_deck import boxes, content, jpeg, named, png, write_deck

from md2pdfLib.presentation.pptx.drawing import ComponentError
from md2pdfLib.presentation.pptx.frames import LINE_WIDTH, detector_frame, tag_box
from md2pdfLib.presentation.pptx.geometry import SLIDE, Box, points
from md2pdfLib.presentation.pptx.pictures import (
    MAX_SIDE,
    Picture,
    embed,
    focus_point,
    pixel_size,
    region,
)
from md2pdfLib.presentation.pptx.pptx_common import DeckParts
from md2pdfLib.presentation.pptx.tones import ACCENT, INK, fill

SLIDE_1, SLIDE_2 = "ppt/slides/slide1.xml", "ppt/slides/slide2.xml"
PHOTO = Path(__file__).resolve().parents[1] / "data/presentation/images/title-background.jpg"


@pytest.fixture
def parts(tmp_path: Path) -> Iterator[DeckParts]:
    deck = write_deck(tmp_path / "d.pptx", content("One"), content("Two"))
    with zipfile.ZipFile(deck) as archive:
        yield DeckParts(archive)


def test_a_picture_used_twice_is_stored_once(tmp_path: Path, parts: DeckParts):
    (tmp_path / "a shot.png").write_bytes(png(4000, 100))
    first = embed(parts, SLIDE_1, tmp_path, "a%20shot.png")
    assert embed(parts, SLIDE_1, tmp_path, "a shot.png") == first
    embed(parts, SLIDE_2, tmp_path, "a shot.png")
    media = [name for name in parts.added if name.startswith("ppt/media/")]
    assert len(media) == 1
    assert parts.added[media[0]] == png(4000, 100), "a screenshot stays as it is"
    assert parts.read("[Content_Types].xml").count('Extension="png"') == 1
    assert parts.read("ppt/slides/_rels/slide1.xml.rels").count("/media/") == 1


def test_pictures_of_one_name_do_not_overwrite_each_other(tmp_path: Path, parts: DeckParts):
    for folder, size in (("a", 10), ("b", 20)):
        (tmp_path / folder).mkdir()
        (tmp_path / folder / "x.png").write_bytes(png(size, size))
    pictures = [embed(parts, SLIDE_1, tmp_path, f"{folder}/x.png") for folder in "ab"]
    assert [picture.cx for picture in pictures] == [10, 20]
    assert pictures[0].rel_id != pictures[1].rel_id


@pytest.mark.skipif(
    shutil.which("magick") is None and (sys.platform == "win32" or not shutil.which("convert")),
    reason="needs ImageMagick (the image has it)",
)
def test_a_photo_is_embedded_no_larger_than_a_slide_needs(tmp_path: Path, parts: DeckParts):
    assert max(pixel_size(PHOTO.read_bytes())[1:]) > MAX_SIDE
    shutil.copy(PHOTO, tmp_path / "photo.jpg")
    picture = embed(parts, SLIDE_1, tmp_path, "photo.jpg")
    assert max(picture.cx, picture.cy) == MAX_SIDE


def test_the_size_comes_from_the_files_own_head():
    assert pixel_size(png(30, 20)) == ("png", 30, 20)
    assert pixel_size(jpeg(40, 50)) == ("jpg", 40, 50)


def test_a_missing_or_foreign_file_is_named(tmp_path: Path, parts: DeckParts):
    (tmp_path / "x.gif").write_bytes(b"GIF89a")
    with pytest.raises(ComponentError, match="no picture y.png"):
        embed(parts, SLIDE_1, tmp_path, "y.png")
    with pytest.raises(ComponentError, match="a PNG or a JPEG"):
        embed(parts, SLIDE_1, tmp_path, "x.gif")


# Crop


WIDE = Picture("wide.png", "rId9", 2000, 1000)
SQUARE = Box(0, 0, 1000, 1000)


def test_a_crop_centres_on_the_focus_as_far_as_the_picture_reaches():
    assert WIDE.placed(SQUARE).window == (0.25, 0, 0.5, 1)
    assert WIDE.placed(SQUARE, (0.6, 0.5)).window == pytest.approx((0.35, 0, 0.5, 1))
    assert WIDE.placed(SQUARE, (0.9, 0.5)).window == (0.5, 0, 0.5, 1)
    assert WIDE.fitted(SQUARE) == Box(0, 250, 1000, 500), "the whole picture, not cropped"


def test_a_region_of_the_picture_is_found_on_the_slide():
    placed = WIDE.placed(SQUARE)
    assert placed.to_slide((0.25, 0, 0.25, 0.5)) == Box(0, 0, 500, 500)
    assert placed.shows((0.3, 0.1, 0.2, 0.2))
    assert not placed.shows((0.1, 0.1, 0.2, 0.2))


def test_a_picture_keeps_its_file_name_and_its_crop():
    xml = WIDE.placed(SQUARE).xml('A "wide" view')
    assert 'title="wide.png"' in xml and "(wide.png)" in xml
    assert re.search(r'<a:srcRect l="25000" r="25000"/>', xml)
    assert "<a:srcRect/>" in WIDE.placed(Box(0, 0, 2000, 1000)).xml()


@pytest.mark.parametrize("text", ["0.5", "0.5,2", "a,b", "0.1,0.2,0.3"])
def test_a_focus_outside_the_picture_is_refused(text: str):
    with pytest.raises(ComponentError, match="needs 2 shares"):
        focus_point(text)
    assert focus_point(None) == (0.5, 0.5)
    assert region("0,0.1,0.2,0.3") == (0, 0.1, 0.2, 0.3)


# The detector's frame


def test_the_outer_edge_of_the_line_is_the_frame():
    frame = Box(1000000, 1000000, 2000000, 1000000)
    xml = detector_frame(frame, "cat 91%")
    half = points(LINE_WIDTH / 2)
    line = boxes(named(xml, "Frame cat 91%"))[-1]
    assert line == frame.inset(half)
    assert fill(ACCENT) in named(xml, "Tag cat 91%") and fill(INK) in named(xml, "Name cat 91%")


def test_a_tag_goes_inside_a_frame_at_the_slides_edge():
    top = Box(0, 0, 2000000, 1000000)
    assert tag_box(top, "cat").y == 0
    right = Box(SLIDE.right - 200000, 1000000, 200000, 500000)
    assert tag_box(right, "a long name").right == SLIDE.right
