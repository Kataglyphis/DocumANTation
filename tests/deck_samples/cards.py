"""Two cards, one on a quiet field."""

from pptx_deck import item, listed

SAMPLE = listed("cards", item("A", "text", "dark"), item("B", "", "accent"))
