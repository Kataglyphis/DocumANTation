"""A lead with two points."""

from pptx_deck import item, listed

SAMPLE = listed("points", item("Lead", "text", "lead"), item("A", "text"), item("B"))
