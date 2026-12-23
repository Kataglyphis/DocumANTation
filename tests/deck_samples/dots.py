"""Rows of counted dots, one of them highlighted."""

from pptx_deck import table

SAMPLE = table(
    "dots",
    ["Model", "Right", "All", "Share"],
    ["Large", "22", "26", "85 %"],
    ["Small", "16", "26", "62 %"],
    title="Questions",
    highlight="Large",
)
