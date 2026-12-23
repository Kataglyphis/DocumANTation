"""Two cards in their slots, one above its slot, and a text on the base."""

from dataclasses import replace

from pptx_deck import item, listed

from md2pdfLib.presentation.pptx.content import Item, Run

OWN_GROUND = True
_CARDS = listed(
    "plugs",
    Item((Run("Nvidia"),)),
    Item((Run("AMD"),)),
    Item((Run("SpacemiT K3", marks=("next",), attrs={"cores": "8"}, span=1),)),
    base="ONNX Runtime",
    label="These are loaded",
)
SAMPLE = replace(_CARDS, blocks=(*_CARDS.blocks, listed("points", item("Open", "MIT licence"))))
