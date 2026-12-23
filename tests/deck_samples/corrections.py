"""One struck answer, one that is kept, each with a small part."""

from md2pdfLib.presentation.pptx.content import Item, Run, Spec, Table


def _cell(*runs: Run) -> Item:
    return Item(runs)


def _small(text: str) -> Run:
    return Run(text, marks=("small",), span=2)


SAMPLE = Spec(
    "corrections",
    blocks=(
        Table(
            (_cell(Run("Asked")), _cell(Run("It said")), _cell(Run("Right"))),
            (
                (
                    _cell(Run("Model A", bold=True), Run(" How many visits?")),
                    _cell(Run("9 "), _small("a guess")),
                    _cell(Run("7")),
                ),
                (
                    _cell(Run("How fast?")),
                    _cell(Run("60 TOPS", marks=("kept",), span=1)),
                    _cell(Run("INT4 "), _small("with sparse weights only")),
                ),
            ),
        ),
    ),
)
