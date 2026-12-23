"""Two items with a path, one of them to the key point, and a goal corner."""

from pptx_deck import table

from md2pdfLib.presentation.pptx.content import Item, Run, Spec, Table

_PLAIN = table(
    "scatter",
    ["Model", "State", "Seconds", "Right", "Note"],
    ["Large", "slow cores", "44", "20", "25 W"],
    ["", "fast cores", "33", "22", ""],
    ["", "fast memory", "23", "23", ""],
    ["Small", "slow cores", "16", "17", ""],
    ["", "fast cores", "11", "16", ""],
)
_TABLE = _PLAIN.table()
_ROWS = [list(row) for row in _TABLE.rows]
_ROWS[2][1] = Item((Run("fast memory", marks=("key",), span=1),))
SAMPLE = Spec(
    "scatter",
    attrs={"unit": "s", "ymin": "10", "ymax": "26", "goal": "Fast and right", "corner": "top-left"},
    blocks=(Table(_TABLE.header, tuple(map(tuple, _ROWS))),),
)
