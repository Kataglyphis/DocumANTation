"""Large type: hero numbers and sentences, walls of names, corrections and dialogs."""

from __future__ import annotations

import re

import pytest
from deck_samples import SAMPLES
from pptx_deck import BODY, MakeContext, boxes, contrast, item, listed, named, table

from md2pdfLib.presentation.pptx.components import draw
from md2pdfLib.presentation.pptx.content import Bullets, Heading, Item, Prose, Run, Spec, Table
from md2pdfLib.presentation.pptx.drawing import ComponentError
from md2pdfLib.presentation.pptx.geometry import SLIDE, Box, across, down, points
from md2pdfLib.presentation.pptx.hero import CAP_HEIGHT, CAP_MAX, NUMBER_CX
from md2pdfLib.presentation.pptx.tones import ACCENT, TONES
from md2pdfLib.presentation.pptx.typeset import Style, body_style

HALF = BODY._replace(cx=across(0.4))
FACTS = item("One", "fact"), item("Two", "facts"), item("Three", "facts")


def _size(shape: str) -> int:
    return int(re.findall(r'<a:rPr[^>]* sz="(\d+)"', shape)[0])


def _color(shape: str) -> str:
    return re.findall(r"<a:rPr[^>]*><a:solidFill>(.*?)</a:solidFill>", shape)[0]


def _baseline(shape: str, pitch: float) -> int:
    """The first baseline of a text whose lines are *pitch* em apart."""
    return boxes(shape)[0].y + Style(_size(shape), "", pitch=pitch).ascent


def _one(xml: str, name: str) -> Box:
    return boxes(named(xml, name))[0]


# Hero


def hero(*texts: str | tuple[str, str], facts: tuple[Item, ...] = (), **attrs: str) -> Spec:
    """A hero of headings, each alone or with the text under it."""
    blocks: list = []
    for text in texts:
        heading, under = (text, "") if isinstance(text, str) else text
        blocks.append(Heading(1, (Run(heading),)))
        if under:
            blocks.append(Prose((Run(under),)))
    return Spec("hero", attrs=attrs, blocks=(*blocks, *([Bullets(facts)] if facts else [])))


def _numbers(xml: str) -> list[str]:
    return [sp for sp in re.findall(r"<p:sp>.*?</p:sp>", xml, re.S) if 'name="Number"' in sp]


def test_a_unit_is_small_and_stands_on_the_line_of_its_number(context: MakeContext):
    xml = "".join(draw(hero("43\xa0ms"), BODY, context()).shapes)
    number, unit = named(xml, "Number"), named(xml, "Unit")
    assert _size(unit) == pytest.approx(_size(number) / 3, abs=100)
    assert _baseline(unit, 1.2) == pytest.approx(_baseline(number, 1.2), abs=10)
    assert boxes(unit)[0].x > boxes(number)[0].right
    assert ">43<" in number and ">ms<" in unit


def test_a_number_is_no_higher_than_a_third_of_the_slide(context: MakeContext):
    size = _size(named("".join(draw(hero("7"), BODY, context()).shapes), "Number"))
    assert down(0.29) < points(size / 100 * CAP_HEIGHT) <= CAP_MAX
    smaller = named("".join(draw(hero("7", size="66"), BODY, context()).shapes), "Number")
    assert _size(smaller) == 6600


def test_facts_stand_beside_one_number_around_its_middle(context: MakeContext):
    xml = "".join(draw(hero("43\xa0ms", facts=FACTS), BODY, context()).shapes)
    facts = [_one(xml, name) for name in ("One", "Two", "Three")]
    assert facts[0].x == facts[1].x > BODY.x + NUMBER_CX
    assert facts[0].y < facts[1].y < facts[2].y
    group = boxes(next(g for g in re.findall(r"<p:grpSpPr>.*?</p:grpSpPr>", xml)))[0]
    middle = (facts[0].y + facts[2].bottom) / 2
    assert group.y + group.cy / 2 == pytest.approx(middle, abs=down(0.02))


def test_facts_stand_under_a_number_in_a_narrow_place(context: MakeContext):
    xml = "".join(draw(hero(("22\xa0W", "at work"), facts=FACTS[:2]), HALF, context()).shapes)
    text, first, second = (_one(xml, name) for name in ("Text 22\xa0W", "One", "Two"))
    assert text.x == first.x == second.x == HALF.x
    assert text.bottom < first.y < second.y
    assert second.y - first.bottom == pytest.approx(first.y - text.bottom, abs=20)


def test_several_numbers_share_one_size_and_their_facts_stand_below(context: MakeContext):
    spec = hero(("46.8\xa0%", "X100"), ("46.7\xa0%", "A100"), facts=FACTS[:2])
    xml = "".join(draw(spec, BODY, context()).shapes)
    first, second = _numbers(xml)
    assert _size(first) == _size(second)
    assert _one(xml, "Text 46.7\xa0%").x == _one(xml, "Two").x, "a fact stands under its number"
    assert _one(xml, "Unit").right + across(0.04) < boxes(second)[0].x


def test_a_hero_alone_stands_near_the_middle(context: MakeContext):
    alone = draw(hero("43\xa0ms"), BODY, context())
    shared = draw(hero("43\xa0ms"), BODY, context().within(SLIDE._replace(cy=down(0.6))))
    assert boxes(alone.shapes[0])[0].y > boxes(shared.shapes[0])[0].y == BODY.y
    assert alone.cy <= BODY.cy


def test_a_sentence_is_large_and_colours_the_words_that_count(context: MakeContext):
    words = Run("One sentence with "), Run("weight", marks=("accent",), span=1)
    spec = Spec("hero", blocks=(Heading(1, words), Bullets(FACTS)))
    xml = "".join(draw(spec, BODY, context("night")).shapes)
    sentence = named(xml, "Sentence")
    assert _size(sentence) >= 4000 and "Number" not in xml
    colors = re.findall(r"<a:rPr[^>]*><a:solidFill>(.*?)</a:solidFill>", sentence)
    assert len(set(colors)) == 2
    assert _one(xml, "One").y > boxes(sentence)[0].bottom
    assert _one(xml, "One").y == _one(xml, "Three").y


def test_the_title_of_a_hero_says_what_is_counted(context: MakeContext):
    xml = "".join(draw(hero("7", title="Visits"), BODY, context()).shapes)
    assert ">Visits<" in xml
    assert _one(xml, "Number").bottom > BODY.y + down(0.05)


# Wall


def test_all_names_of_a_wall_have_one_size_and_a_row_one_line(context: MakeContext):
    xml = "".join(draw(SAMPLES["wall"], BODY, context()).shapes)
    names = [named(xml, name) for name in ("PyTorch", "NumPy", "FFmpeg", "GStreamer with WebRTC")]
    assert len({_size(name) for name in names}) == 1
    tops = [boxes(name)[0].y for name in names]
    assert tops[0] == tops[1] < tops[2] == tops[3]
    assert boxes(names[0])[0].right < boxes(names[1])[0].x
    assert (names[3].count("<a:r>"), names[3].count('b="1"')) == (2, 1), "one part is light"


def test_a_group_name_of_two_lines_ends_on_the_line_of_its_names(context: MakeContext):
    spec = listed("wall", item("Languages and compilers", "Python, Rust"), item("System", "Ubuntu"))
    xml = "".join(draw(spec, BODY, context()).shapes)
    label, name = named(xml, "Group Languages and compilers"), named(xml, "Python")
    second = _baseline(label, 1.23) + Style(1200, "", pitch=1.23).line
    assert second == pytest.approx(_baseline(name, Style(100, "").pitch), abs=20)


def test_a_full_wall_gets_smaller_and_stays_inside(context: MakeContext):
    rows = [item(str(n), "a name, another name") for n in range(5)]
    drawn = draw(listed("wall", *rows), BODY._replace(cy=down(0.34)), context())
    xml = "".join(drawn.shapes)
    assert drawn.cy <= down(0.34) and _size(named(xml, "another name")) < 4000
    assert max(box.right for box in boxes(xml)) <= BODY.right


# Corrections


def _noted(text: str) -> Item:
    return Item((Run(f"{text} "), Run("a note", marks=("small",), span=1)))


def _rows(*rows: tuple[Item, ...], header: int = 2) -> Spec:
    heads = tuple(Item((Run(f"H{n}"),)) for n in range(header))
    return Spec("corrections", blocks=(Table(heads, rows),))


def test_only_a_wrong_answer_is_struck_out(context: MakeContext):
    xml = "".join(draw(SAMPLES["corrections"], BODY, context("night")).shapes)
    assert xml.count('name="Strike ') == 1
    answer, strike = named(xml, "9"), named(xml, "Strike 9")
    word, line = boxes(answer)[0], boxes(strike)[0]
    assert line.x < word.x and line.right > word.right - points(1)
    assert word.y < line.y < _baseline(answer, 1.2)
    right = boxes(named(xml, "Note 9"))[0]
    assert right.x > line.right, "the small words are not struck"


def test_the_answers_of_a_row_stand_on_one_line(context: MakeContext):
    xml = "".join(draw(SAMPLES["corrections"], BODY, context()).shapes)
    said, right = (_baseline(named(xml, name), 1.2) for name in ("9", "7"))
    note = _baseline(named(xml, "Note 9"), body_style(TONES["white"]).pitch)
    assert said == pytest.approx(right, abs=20)
    assert note == pytest.approx(said, abs=20)
    under = boxes(named(xml, "Note INT4"))[0]
    assert under.y > _baseline(named(xml, "INT4"), 1.2), "a longer note takes its own line"


def test_a_question_is_optional(context: MakeContext):
    spec = table("corrections", ["They say", "Right"], ["2.5 GHz", "2.2 GHz"], ["Yes.", "No."])
    xml = "".join(draw(spec, BODY, context()).shapes)
    assert "Question" not in xml and ">They say<" in xml
    assert _one(xml, "Yes.").x == BODY.x
    pitch = _one(xml, "Yes.").y - _one(xml, "2.5 GHz").y
    assert _one(xml, "No.").y - _one(xml, "2.2 GHz").y == pitch > down(0.08)


def _pitches(xml: str, *names: str) -> list[int]:
    lines = [_baseline(named(xml, name), 1.2) for name in names]
    return [below - above for above, below in zip(lines, lines[1:], strict=False)]


def test_rows_of_corrections_are_equally_high_where_there_is_room(context: MakeContext):
    note = Item((Run("four "), Run("with a long note under it " * 2, marks=("small",), span=1)))
    plain = [(item(text), item(f"not {text}")) for text in ("one", "two")]
    spec = _rows(plain[0], (item("zero"), note), *plain[1:])
    pitches = _pitches("".join(draw(spec, BODY, context()).shapes), "one", "zero", "two")
    assert max(pitches) - min(pitches) <= 20
    low = draw(spec, BODY._replace(cy=down(0.44)), context())
    assert low.cy <= down(0.44)
    pitches = _pitches("".join(low.shapes), "one", "zero", "two")
    assert pitches[1] > pitches[0], "without room only the long row is high"


def test_long_answers_shrink_and_stay_inside(context: MakeContext):
    rows = [["an answer of many words", "right"]] * 4
    xml = "".join(draw(table("corrections", ["A", "B"], *rows), BODY, context()).shapes)
    assert 2000 <= _size(named(xml, "an answer of many words")) < _size(named(xml, "right"))
    assert max(box.bottom for box in boxes(xml)) <= BODY.bottom


# Dialog


def test_the_question_stands_right_and_the_answer_left(context: MakeContext):
    xml = "".join(draw(SAMPLES["dialog"], BODY, context()).shapes)
    names = re.findall(r'name="(Bubble [^"]*)"', xml)
    question, answer = (boxes(named(xml, name))[0] for name in names)
    assert question.right == BODY.right and question.x > BODY.x
    assert answer.x == BODY.x and answer.right < BODY.right
    tool = boxes(named(xml, "Tool day_summary looks into the log"))[0]
    assert question.bottom < tool.y and tool.bottom < answer.y
    text = named(xml, "Question How many visits were there?")
    assert ACCENT.lstrip("#") in named(xml, names[0]) or "accent" in named(xml, names[0])
    assert boxes(text)[0].x > question.x and boxes(text)[0].right < question.right


@pytest.mark.parametrize("tone", TONES)
def test_every_text_of_a_dialog_is_readable(tone: str, context: MakeContext):
    xml = "".join(draw(SAMPLES["dialog"], BODY, context(tone)).shapes)
    own = TONES[tone]
    grounds = {
        "Question How many visits were there?": own.mark if tone == "accent" else ACCENT,
        "Tool day_summary looks into the log": own.background,
        "Answer There were 7 visits.": own.panel,
    }
    for name, ground in grounds.items():
        bubble = re.findall(
            rf'name="Bubble {re.escape(name)}".*?(<a:solidFill>.*?</a:solidFill>)', xml
        )
        assert not bubble or contrast(bubble[0], own.background) > 1.05, "the bubble is seen"
        for color in re.findall(r"<a:rPr[^>]*><a:solidFill>(.*?)</a:solidFill>", named(xml, name)):
            assert contrast(color, ground) >= 4.5, name


def test_a_bubble_is_as_wide_as_its_words(context: MakeContext):
    xml = "".join(draw(listed("dialog", item("Is it done?"), item("Yes.")), BODY, context()).shapes)
    assert _one(xml, "Bubble Answer Yes.").cx < _one(xml, "Bubble Answer Is it done?").cx
    assert _one(xml, "Bubble Answer Yes.").cx < across(0.15)


def test_a_long_chat_shrinks_to_fourteen_points(context: MakeContext):
    turns = [Item((Run("many words in one turn " * 4),))] * 4
    drawn = draw(listed("dialog", *turns), BODY._replace(cy=down(0.62)), context())
    xml = "".join(drawn.shapes)
    assert 1400 <= int(re.findall(r'sz="(\d+)"', xml)[0]) < 2000
    assert drawn.cy <= down(0.62)
    assert max(box.right for box in boxes(xml)) <= BODY.right


# What is refused


@pytest.mark.parametrize(
    ("spec", "message"),
    [
        (listed("hero", item("A")), "holds 1 to 3 headings"),
        (hero("1", "2", "3", "4"), "holds 1 to 3 headings (# 43), not 4"),
        (Spec("hero", blocks=(Prose((Run("x"),)), Heading(1, (Run("4"),)))), "under a heading"),
        (Spec("hero", blocks=(*hero(("4", "x")).blocks, Prose((Run("y"),)))), "one is enough"),
        (hero("4", facts=tuple(item(str(n)) for n in range(5))), "at most 4 facts, not 5"),
        (hero("4", facts=(item("A", "", "dark"),)), "does not know .dark"),
        (hero("4", "two words"), "a sentence stands alone"),
        (hero(("two words", "text")), "a sentence takes facts in a list"),
        (hero("many words " * 40), "does not fit at 28 pt"),
        (hero("many words " * 16), "does not fit at 28 pt"),
        (hero("4" * 60), "does not fit at 40 pt"),
        (hero(("4", "w" * 200)), "is too wide"),
        (hero("4", facts=(item("A", "word " * 400),)), "does not fit"),
        (hero("4", size="big"), "size=big is no number"),
        (listed("wall", item("A", "b")), "holds 2 to 5 groups, not 1"),
        (listed("wall", *(item(str(n), "b") for n in range(6))), "holds 2 to 5 groups, not 6"),
        (listed("wall", Item((Run("a, b"),)), item("A", "b")), "is not a bold group"),
        (listed("wall", item("A"), item("B", "b")), "'A' is not a bold group"),
        (
            listed("wall", item("A", "name, " * 60), item("B", "b")),
            "split the row 'A' or give the wall more height",
        ),
        (listed("wall", item("many words " * 9, "b"), item("B", "b")), "more than two short"),
        (table("corrections", ["A"], ["b"]), "has the columns"),
        (table("corrections", ["A", "B"], *[["b", "c"]] * 5), "holds 1 to 4 rows, not 5"),
        (table("corrections", ["A", "B"], ["b", ""]), "needs an answer under 'B'"),
        (_rows((item("a", "", "gone"), item("b"))), "does not know .gone"),
        (_rows((Item((Run("a "), Run("b", marks=("tiny",), span=1))), item("b"))), "know .tiny"),
        (
            _rows(*[(Item((Run("word " * 60),)), item("a"), item("b"))] * 4, header=3),
            "4 rows do not fit",
        ),
        (_rows((item("a"), item("b", "", "kept"))), "does not know .kept"),
        (_rows((item("a", "", "kept"), item("b"), item("c")), header=3), "does not know .kept"),
        (_rows((_noted("a"), item("b"), item("c")), header=3), "does not know .small"),
        (
            Spec("corrections", blocks=(Table((_noted("A"), item("B")), ((item("a"),) * 2,)),)),
            "does not know .small",
        ),
        (_rows((item("w" * 200), item("a"), item("b")), header=3), "is too wide"),
        (listed("dialog", item("A")), "holds 2 to 6 turns, not 1"),
        (listed("dialog", item("A", "", "you"), item("B")), "does not know .you"),
        (listed("dialog", item("A", "word " * 400), item("B")), "does not fit at 14 pt"),
        (listed("dialog", item("w" * 200), item("B")), "does not fit at 14 pt"),
    ],
)
def test_what_would_look_broken_is_refused(spec: Spec, message: str, context: MakeContext):
    with pytest.raises(ComponentError, match=re.escape(message)):
        draw(spec, BODY, context())
