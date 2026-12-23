"""Two steps, the second one the step that matters."""

from pptx_deck import item, listed

SAMPLE = listed("flow", item("A", "text"), item("B", "", "accent"))
