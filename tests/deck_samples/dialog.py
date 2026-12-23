"""A question, the tool line and the answer; the bubbles are their own ground."""

from pptx_deck import listed

from md2pdfLib.presentation.pptx.content import Item, Run

OWN_GROUND = True
SAMPLE = listed(
    "dialog",
    Item((Run("How many visits were there?", marks=("me",), span=1),)),
    Item(
        (
            Run("day_summary", code=True, marks=("tool",), span=1),
            Run(" looks into the log", marks=("tool",), span=1),
        )
    ),
    Item((Run("There were "), Run("7 visits", bold=True), Run("."))),
)
