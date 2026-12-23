"""A picture with a frame on what matters; its shades are its own ground."""

from pptx_deck import item

from md2pdfLib.presentation.pptx.content import Bullets, Image, Run, Spec

OWN_GROUND = True
SAMPLE = Spec(
    "photo",
    blocks=(
        Image("photo.jpg", "A tall picture", caption=(Run("A tall picture"),)),
        Bullets((item("Eye", "", box="0.4,0.4,0.2,0.1"),)),
    ),
)
