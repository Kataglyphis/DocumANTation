"""The vector lengths: true bars that can be seen, their names, and what is refused."""

from __future__ import annotations

import re
from dataclasses import replace

import pytest
from deck_samples import SAMPLES
from pptx_deck import BODY, MakeContext, boxes, contrast, named, table
from pptx_shapes import box_of, everything, figures, shapes, text_colors

from md2pdfLib.presentation.pptx.components import draw
from md2pdfLib.presentation.pptx.content import Item, Run, Spec, Table
from md2pdfLib.presentation.pptx.drawing import ComponentError
from md2pdfLib.presentation.pptx.geometry import SLIDE, Box, points
from md2pdfLib.presentation.pptx.tones import ACCENT, NIGHT, TONES, fill

TWO = ["Cores", "Length"]
ROWS = ["8 × X100", "256"], ["8 × A100", "1024"]


def _drawn(spec: Spec, context: MakeContext, box: Box = BODY, tone: str = "white") -> str:
    return everything(draw(spec, box, context(tone)))


@pytest.mark.parametrize(
    ("spec", "message"),
    [
        (table("spec", ["A"], ["8 × X"], ["8 × A"]), "columns cores, length"),
        (table("spec", ["A", "B"], ["8 × X", "256"]), "compares 2 or 3 kinds of cores, not 1"),
        (table("spec", ["A", "B"], ["X", "256"], ["8 × A", "1"]), "'X' must start with its number"),
        (table("spec", ["A", "B"], ["8 × X", "long"], ["8 × A", "1"]), "length=long"),
        (table("spec", ["A", "B"], ["17 × X", "2"], ["8 × A", "1"]), "16 cores of a kind at most"),
        (
            table("spec", ["A", "B", "C"], ["8 × X", "2", "word " * 90], ["8 × A", "1", ""]),
            "no room for its rows",
        ),
        (table("spec", TWO, *ROWS, unit="bit in " * 8), "leaves no room for the bars"),
        (table("spec", TWO, *ROWS, unit="bit in " * 90), "leaves no room for the bars"),
        (table("spec", TWO, ["8 × X", "1"], ["8 × A", "4096"]), "lengths too far apart"),
        (table("spec", ["A" * 50, "B"], *ROWS), "the column name 'AAA"),
        (table("spec", ["A", "B" * 80], *ROWS), "the column name 'BBB"),
    ],
)
def test_vectors_that_would_look_broken_are_refused(spec: Spec, message: str, context: MakeContext):
    with pytest.raises(ComponentError, match=rf"^::: spec: .*{re.escape(message)}"):
        draw(spec, BODY, context())


@pytest.mark.parametrize("unit", ["", "bit", "bit per vector", "bits in a register"])
@pytest.mark.parametrize("share", [1, 0.6, 0.45])
def test_every_bar_can_be_seen_or_the_build_stops(unit: str, share: float, context: MakeContext):
    box = BODY._replace(cx=round(share * BODY.cx))
    spec = table("spec", TWO, *ROWS, unit=unit)
    try:
        xml = _drawn(spec, context, box)
    except ComponentError as error:
        assert "leaves no room for the bars" in str(error) and share < 1
        return
    short, long = box_of(xml, "Bars 8 × X100"), box_of(xml, "Bars 8 × A100")
    assert short.x > box_of(xml, "8 × X100").right and long.cx > 0.2 * box.cx
    assert short.cx > points(12)
    assert box_of(xml, "Length 8 × A100").right <= box.right + 1000


def test_vectors_are_true_to_scale_with_one_bar_for_each_core(context: MakeContext):
    rows = ["8 × X100", "256"], ["4 × A100", "1,024"]
    xml = _drawn(table("spec", TWO, *rows, unit="bit"), context)
    short, long = named(xml, "Bars 8 × X100"), named(xml, "Bars 4 × A100")
    assert (figures(short), figures(long)) == (8, 4)
    assert boxes(long)[0].cx == pytest.approx(4 * boxes(short)[0].cx, rel=0.001)
    assert boxes(long)[0].x == boxes(short)[0].x
    assert "8 × X100: 256 bit; 4 × A100: 1,024 bit" in xml
    assert _said(xml, "Length 4 × A100") == "1,024 bit"
    assert box_of(xml, "Length 4 × A100").right <= BODY.right + 1000


def _said(xml: str, name: str) -> str:
    return "".join(re.findall(r"<a:t>([^<]*)", named(xml, name)))


def test_the_names_of_the_columns_are_on_the_slide(context: MakeContext):
    xml = _drawn(SAMPLES["spec"], context)
    over, bars = box_of(xml, "Label Vector length"), box_of(xml, "Bars 8 × X100")
    assert abs(over.x - bars.x) < 2 and over.bottom < bars.y
    assert box_of(xml, "Label One bar is one core").bottom < box_of(xml, "8 × X100").y
    assert _said(xml, "8 × X100") == "8 × X100Made for: General software"
    assert "Vector length of the kinds of cores: 8 × X100: 256 bit, Made for: General" in xml
    assert all(int(size) >= 1400 for size in re.findall(r'sz="(\d+)"', xml))


def test_a_column_without_a_name_takes_no_room(context: MakeContext):
    bare = table("spec", ["", "", ""], ["8 × X100", "256", "General"], ["8 × A100", "1024", ""])
    xml = _drawn(bare, context)
    assert not shapes(xml, "Label") and _said(xml, "8 × X100") == "8 × X100General"
    header = Item((Run("Cores"),)), *bare.table().header[1:]
    under = _drawn(replace(bare, blocks=(bare.table()._replace(header=header),)), context)
    down = box_of(under, "Bars 8 × X100").y - box_of(xml, "Bars 8 × X100").y
    assert down == pytest.approx(box_of(under, "8 × X100").y - box_of(xml, "8 × X100").y, abs=2)
    assert down > points(15)
    half = _drawn(table("spec", ["", "Length"], *ROWS), context)
    assert len(shapes(half, "Label")) == 1


def test_many_bars_can_still_be_counted(context: MakeContext):
    many = table("spec", TWO, ["16 × X100", "256"], ["8 × A100", "1024"])
    with pytest.raises(ComponentError, match="no room for its rows"):
        draw(many, BODY._replace(cy=points(130)), context())


@pytest.mark.parametrize(
    ("lengths", "green"),
    [((1024, 256, 512), [0]), ((256, 1024, 512), [1]), ((1024, 256, 1024), [0, 2])],
)
def test_every_kind_with_the_longest_vectors_is_green(
    lengths: tuple[int, ...], green: list[int], context: MakeContext
):
    rows = [[f"8 × K{n}", str(length)] for n, length in enumerate(lengths)]
    drawn = draw(table("spec", TWO, *rows), BODY, context())
    xml = everything(drawn)
    found = [n for n in range(3) if fill(ACCENT) in named(xml, f"Bars 8 × K{n}")]
    assert found == green and len(drawn.behind) == len(green)


@pytest.mark.parametrize("tone", TONES)
def test_the_longest_vectors_are_green_on_the_dark(tone: str, context: MakeContext):
    drawn = draw(SAMPLES["spec"], BODY, context(tone))
    dark = TONES[tone].dark
    band = "".join(drawn.behind)
    assert bool(band) is not dark
    if band:
        assert (boxes(band)[0].x, boxes(band)[0].cx) == (0, SLIDE.cx) and fill(NIGHT) in band
    assert fill(ACCENT) in named(everything(drawn), "Bars 8 × A100")
    grounds = {"X100": TONES[tone].background, "A100": TONES[tone].background if dark else NIGHT}
    for kind, ground in grounds.items():
        for name in (f"8 × {kind}", f"Length 8 × {kind}"):
            for color in text_colors(named(everything(drawn), name)):
                assert contrast(color, ground) >= 4.5


def test_links_and_struck_words_stay(context: MakeContext):
    link, struck = Item((Run("8 × X", link="https://x"),)), Item((Run("256", strike=True),))
    rows = (link, struck), (Item((Run("8 × A"),)), Item((Run("1024"),)))
    header = Item((Run("Cores"),)), Item((Run("Length", link="https://y"),))
    xml = _drawn(Spec("spec", attrs={"unit": "bit"}, blocks=(Table(header, rows),)), context)
    assert "link:https://x" in named(xml, "8 × X") and "link:https://y" in xml
    assert "sngStrike" in named(xml, "Length 8 × X")


def test_beside_a_title_the_figure_starts_on_the_neighbours_height(context: MakeContext):
    spec = table("spec", TWO, *ROWS)
    alone, beside = (
        everything(draw(spec, BODY, context().headed(room))) for room in (0, points(30))
    )
    assert box_of(beside, "Label Cores").y - box_of(alone, "Label Cores").y == points(30)
