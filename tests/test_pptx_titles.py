"""Tests for slide titles: the size follows the text, and nothing runs into the content."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from pptx_deck import boxes, content, placeholder, slide_xml, write_deck

from md2pdfLib.presentation.pptx.drawing import ComponentError
from md2pdfLib.presentation.pptx.fit_titles import (
    NO_TITLE_TOP,
    content_top,
    fit_title,
    title_box,
    title_size,
    title_style,
)
from md2pdfLib.presentation.pptx.geometry import WIDTH, down
from md2pdfLib.presentation.pptx.slides import draw_slides
from md2pdfLib.presentation.pptx.typeset import measure

SHORT = "The chip"
USUAL = "My board comes close to the official numbers"
WIDE = "The new plugin makes my detector 2.3 times as fast"
LONG = "The new plugin makes my detector 2.3 times as fast as the old software on eight cores"


def _title(text: str) -> str:
    return placeholder('type="title"', text, name="Title 1")


@pytest.mark.parametrize(("text", "size"), [(SHORT, 3600), (USUAL, 3000), (WIDE, 2600)])
def test_a_title_is_as_large_as_its_length_allows(text: str, size: int):
    setting = title_size(text)
    assert (setting.size, setting.lines) == (size, 1)
    assert measure(text, title_style(size)) <= WIDTH


def test_a_long_title_takes_two_lines_before_it_gets_tiny():
    setting = title_size(LONG)
    assert setting.lines == 2 and setting.size >= 2200


def test_a_title_of_three_lines_stops_the_build():
    with pytest.raises(ComponentError, match="more than two lines"):
        title_size(LONG * 3)


@pytest.mark.parametrize("text", [SHORT, USUAL, LONG])
def test_the_content_starts_under_the_title(text: str):
    setting = title_size(text)
    last = down(setting.baseline) + (setting.lines - 1) * title_style(setting.size).line
    assert last < content_top(_title(text))
    assert title_box(setting).y > 0


def test_a_slide_without_a_title_gives_its_room_to_the_content():
    assert content_top(None) == content_top(_title("")) == down(NO_TITLE_TOP)
    assert fit_title("<p:sld/>", None) == "<p:sld/>"


def test_the_size_and_the_text_reach_the_slide(tmp_path: Path):
    deck = write_deck(tmp_path / "deck.pptx", content(LONG), content(SHORT))
    draw_slides(deck)
    for number, text in ((1, LONG), (2, SHORT)):
        title = re.search(
            r"<p:sp>(?:(?!</p:sp>).)*type=\"title\".*?</p:sp>", slide_xml(deck, number)
        )
        assert title and text in title.group(0)
        assert f'sz="{title_size(text).size}"' in title.group(0)
        assert boxes(title.group(0)) == [title_box(title_size(text))]
