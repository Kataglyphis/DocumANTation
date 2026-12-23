"""A path that splits: one step done, one now, one later."""

from pptx_deck import item, listed

SAMPLE = listed(
    "path",
    item("Build", "text"),
    item("Publish", "text", "key", split="amd64,arm64,riscv64"),
    item("Pull", "text", "open"),
)
