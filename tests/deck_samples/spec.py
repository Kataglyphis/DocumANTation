"""Two kinds of cores, the second one on its dark band."""

from pptx_deck import table

OWN_GROUND = True
SAMPLE = table(
    "spec",
    ["Cores", "Length", "Made for"],
    ["8 × X100", "256", "General software"],
    ["8 × A100", "1024", "AI models"],
    unit="bit",
    title="One bar is one core",
)
