"""Four lanes; their values stand on the blocks and not on the slide."""

from pptx_deck import table

OWN_GROUND = True
SAMPLE = table(
    "lanes",
    ["Setting", "Time"],
    ["Slow cores", "236"],
    ["Fast cores", "101"],
    ["With a plugin", "59"],
    ["With fast memory", "43"],
    title="One block is one picture",
    unit="ms",
    highlight="With fast memory",
    quiet="Slow cores",
)
