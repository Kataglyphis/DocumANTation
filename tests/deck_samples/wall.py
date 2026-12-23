"""Two groups of names, one with a light part."""

from pptx_deck import listed

from md2pdfLib.presentation.pptx.content import Item, Run

SAMPLE = listed(
    "wall",
    Item((Run("AI", bold=True), Run(" PyTorch, NumPy"))),
    Item(
        (
            Run("Video", bold=True),
            Run(" FFmpeg, GStreamer "),
            Run("with WebRTC", marks=("light",), span=1),
        )
    ),
)
