"""One series with a highlighted row."""

from pptx_deck import table

SAMPLE = table("chart", ["Board", "Time"], ["A", "120"], ["B", "75.5"], unit="ms", highlight="B")
