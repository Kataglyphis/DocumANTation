"""A film in a deck: on the place of its still, or by itself over the title slide."""

from __future__ import annotations

import re
import zipfile
from pathlib import Path

import pytest
from deck_pictures import mark, one, photo, write_pictures
from film_fakes import mp4
from pptx_deck import boxes, content, draw_deck, item, listed, named, png, slide_xml, title_slide

from md2pdfLib.presentation.pptx.content import Image, Run, Spec
from md2pdfLib.presentation.pptx.drawing import ComponentError
from md2pdfLib.presentation.pptx.films import FILM_ID
from md2pdfLib.presentation.pptx.finalize_deck import dedupe_shape_ids
from md2pdfLib.presentation.pptx.geometry import SLIDE
from md2pdfLib.presentation.pptx.pptx_common import undeclared_parts

OPENING = 'opening: film.mp4\nopening-still: still.png\nopening-alt: "A toy"\n'


@pytest.fixture(autouse=True)
def _files(tmp_path: Path) -> None:
    write_pictures(tmp_path)
    (tmp_path / "film.mp4").write_bytes(mp4())


def _film(*frames: object, film: str = "film.mp4", still: str = "still.png", **attrs: str) -> Spec:
    image = Image(still, "A toy", caption=(Run("A line"),), attrs={"film": film})
    spec = photo(*frames, path=still, **({"fit": "wide"} | attrs))  # type: ignore[arg-type]
    return Spec("photo", attrs=spec.attrs, blocks=(image, *spec.blocks[1:]))


@pytest.mark.parametrize("fit", ["wide", "inset"])
def test_a_film_stands_exactly_where_its_still_would(tmp_path: Path, fit: str):
    still = photo(path="still.png", alt="A toy", fit=fit)
    expected = one(slide_xml(draw_deck(tmp_path, content("T", still))), "Picture still.png")
    xml = slide_xml(draw_deck(tmp_path, content("T", _film(fit=fit))))
    assert boxes(named(xml, "Film film.mp4"))[0] == expected
    assert "Picture still.png" not in xml and 'descr="A toy"' in xml


def test_the_film_and_its_still_are_in_the_deck(tmp_path: Path):
    deck = draw_deck(tmp_path, content("T", _film()))
    with zipfile.ZipFile(deck) as z:
        films = [name for name in z.namelist() if name.endswith(".mp4")]
        rels = z.read("ppt/slides/_rels/slide1.xml.rels").decode()
        assert len(films) == 1 and z.read(films[0]) == mp4()
    assert not undeclared_parts(deck)
    ids = dict(re.findall(r'Id="(\w+)" Type="[^"]*/(video|media|image)"', rels))
    shape = named(slide_xml(deck), "Film film.mp4")
    for name, kind in (("r:link", "video"), ("p14:media.*? r:embed", "media")):
        found = re.search(rf'{name}="(\w+)"', shape)
        assert found and ids[found.group(1)] == kind


def test_the_timing_names_the_film_and_ends_the_slide(tmp_path: Path):
    deck = draw_deck(tmp_path, content("T", _film(fit="inset"), tone="night"))
    dedupe_shape_ids(deck)
    xml = slide_xml(deck)
    assert re.findall(r'spid="(\d+)"', xml) == [str(FILM_ID)]
    assert f'id="{FILM_ID}" name="Film film.mp4"' in xml
    assert xml.index("</p:clrMapOvr>") < xml.index("<p:timing>")
    assert xml.endswith("</p:timing></p:sld>") and "playFrom" not in xml and "<!--Film" not in xml


def test_two_films_on_a_slide_have_ids_of_their_own(tmp_path: Path):
    pair = Spec("row", blocks=(_film(fit="inset"), _film(fit="inset")))
    xml = slide_xml(draw_deck(tmp_path, content("T", pair)))
    assert re.findall(r'spid="(\d+)"', xml) == [str(FILM_ID), str(FILM_ID + 1)]
    nodes = re.findall(r'<p:cTn id="(\d+)"', xml)
    assert len(nodes) == len(set(nodes))


def test_a_slide_without_a_film_has_no_timing(tmp_path: Path):
    slide = content("T", listed("points", item("Film night", "text")))
    assert "<p:timing" not in slide_xml(draw_deck(tmp_path, slide))


def test_the_opening_covers_the_title_slide_and_plays_by_itself(tmp_path: Path):
    xml = slide_xml(draw_deck(tmp_path, title_slide("Deck", "Below"), yml=OPENING))
    assert boxes(named(xml, "Opening film.mp4"))[0] == SLIDE
    assert xml.rindex("<p:pic>") > xml.rindex("</p:sp>"), "it lies above everything else"
    assert 'cmd="playFrom(0.0)"' in xml and 'dur="12000"' in xml
    nodes = re.findall(r'<p:cTn id="(\d+)"', xml)
    assert len(nodes) == len(set(nodes))


@pytest.mark.parametrize(
    ("spec", "message"),
    [
        (_film(film="none.mp4"), "slide 'T': .*no film none.mp4"),
        (_film(film="photo.jpg"), "is no .mp4"),
        (_film(film="broken.mp4"), "no MP4 film"),
        (_film(film="square.mp4"), "another shape than its still"),
        (_film(fit="full"), "fit=wide or fit=inset"),
        (_film(crop="0,0,0.5,0.5"), "leave out crop="),
        (_film(mark("eye", "0.1,0.1,0.2,0.2")), "under the frames"),
    ],
)
def test_a_film_that_would_look_wrong_is_refused(tmp_path: Path, spec: Spec, message: str):
    (tmp_path / "broken.mp4").write_bytes(b"text")
    (tmp_path / "square.mp4").write_bytes(mp4(1000, 1000))
    with pytest.raises(ComponentError, match=message):
        draw_deck(tmp_path, content("T", spec))


@pytest.mark.parametrize(
    ("yml", "message"),
    [
        ("opening: film.mp4\n", "opening-still: and opening-alt:"),
        ('opening-alt: "A toy"\n', "needs opening:"),
        (OPENING.replace("film.mp4", "none.mp4"), "no film none.mp4"),
        (OPENING.replace("still.png", "photo.jpg"), "not the shape of the slide"),
    ],
)
def test_an_opening_that_is_not_complete_is_refused(tmp_path: Path, yml: str, message: str):
    (tmp_path / "small.png").write_bytes(png(10, 10))
    with pytest.raises(ComponentError, match=message):
        draw_deck(tmp_path, title_slide("Deck"), yml=yml)
