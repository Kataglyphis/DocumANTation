"""A number with its unit, the text under it and one fact beside it."""

from pptx_deck import item

from md2pdfLib.presentation.pptx.content import Bullets, Heading, Prose, Run, Spec

SAMPLE = Spec(
    "hero",
    blocks=(
        Heading(1, (Run("43\xa0ms"),)),
        Prose((Run("for one picture"),)),
        Bullets((item("Same accuracy", "on 500 photos"),)),
    ),
)
