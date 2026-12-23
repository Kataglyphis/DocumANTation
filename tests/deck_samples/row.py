"""A chart beside its points."""

from pptx_deck import item, listed

from deck_samples import chart
from md2pdfLib.presentation.pptx.content import Spec

SAMPLE = Spec("row", blocks=(chart.SAMPLE, listed("points", item("A", "text"))))
