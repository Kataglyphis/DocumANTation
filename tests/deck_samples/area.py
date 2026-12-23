"""A model of 800 fields, the memory that is one of them, and two points.

Its amount in gold is so large that 3:1 is enough, which its own test checks.
"""

from pptx_deck import item, listed

from md2pdfLib.presentation.pptx.content import Bullets, Spec

OWN_GROUND = True
SAMPLE = Spec(
    "area",
    attrs={"ratio": "800"},
    blocks=(
        Bullets((item("2.4 GB", "my model"), item("3 MB", "fast memory", "key"))),
        listed("points", item("Close", "at hand"), item("Small", "one piece at a time")),
    ),
)
