"""Both kinds of cores, the second one waiting, and one unit."""

from pptx_deck import item, listed

SAMPLE = listed(
    "chip",
    item("8 × X100", "Runs everything"),
    item("8 × A100", "Not used yet"),
    item("Memory", "up to 32 GB"),
    waiting="a100",
)
