"""Points on the accent colour, whatever tone the slide has."""

from pptx_deck import item, listed

from md2pdfLib.presentation.pptx.content import Spec

OWN_GROUND = True
SAMPLE = Spec("band", blocks=(listed("points", item("A", "text"), item("B", "text")),))
