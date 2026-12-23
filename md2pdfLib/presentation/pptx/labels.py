"""Places for the words beside the points of a figure: near their point, off everything else."""

from __future__ import annotations

import itertools
import math
import sys
from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import NamedTuple

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.geometry import Box, points  # noqa: E402

# From a point to its words, and from there to what belongs to another item.
GAP, APART = points(7), points(8)
# From words to other points and to lines.
CLEAR = points(3)
# How far words stand off when only a line can tie them to their point, near ones first.
FAR = points(20), points(38), points(60)
FAR_COST = 6
# Words that stand nearer to another item's point are read as that one's.
WRONG_POINT = 4
# So that a crowded figure ends in an error and not in a long search.
MAX_STEPS = 20_000


class Words(NamedTuple):
    """The words of one point: their size, and what they stand beside."""

    mark: Box
    cx: int
    cy: int
    first: int
    """The height of their first line."""
    item: str
    weight: float = 1
    """How much a good place matters against the words of other points."""


class Place(NamedTuple):
    """Where words could stand, and how far that is from the best place."""

    box: Box
    align: str
    cost: float
    leader: tuple[tuple[int, int], tuple[int, int]] | None = None
    """Both ends of a line to the point, when the words stand too far off to go without."""

    def boxes(self) -> list[Box]:
        """What the words and their leader cover."""
        return [self.box, *(along(*self.leader) if self.leader else [])]


def along(start: tuple[int, int], end: tuple[int, int], size: int = points(4)) -> list[Box]:
    """Small boxes on the line between two points, close enough that no word slips through."""
    count = max(1, math.ceil(math.dist(start, end) / size))
    half = size // 2
    return [
        Box(
            start[0] + (end[0] - start[0]) * n // count - half,
            start[1] + (end[1] - start[1]) * n // count - half,
            size,
            size,
        )
        for n in range(count + 1)
    ]


def distance(one: Box, other: Box) -> float:
    """The free room between two boxes, 0 when they meet."""
    return math.hypot(
        max(0, one.x - other.right, other.x - one.right),
        max(0, one.y - other.bottom, other.y - one.bottom),
    )


def _near(words: Words, area: Box) -> Iterator[Place]:
    """The places right beside the point; the sides are easier to read than over and under it."""
    mark, cx, cy = words.mark, words.cx, words.cy
    middle_x, middle_y = mark.x + mark.cx // 2, mark.y + mark.cy // 2
    left, right = mark.x - GAP - cx, mark.right + GAP
    over, under = mark.y - GAP - cy, mark.bottom + GAP
    # Level with the point stands the middle of all lines, or the first one, or the last one.
    levels = (cy // 2, 0), (words.first // 2, 0.2), (cy - words.first // 2, 0.6)
    for up, cost in levels:
        yield Place(Box(left, middle_y - up, cx, cy), "r", cost)
        yield Place(Box(right, middle_y - up, cx, cy), "l", cost + 0.3)
    for x, cost in (
        (middle_x - cx // 2, 1),
        (mark.x, 1.2),
        (mark.right - cx, 1.4),
        (middle_x - cx // 4, 1.6),
        (middle_x - cx * 3 // 4, 1.6),
    ):
        # Words over a point near the edge move inwards.
        inside = max(area.x, min(x, area.right - cx))
        yield Place(Box(inside, over, cx, cy), "l", cost)
        yield Place(Box(inside, under, cx, cy), "l", cost)
    for y in (over, under):
        yield Place(Box(left, y, cx, cy), "r", 3)
        yield Place(Box(right, y, cx, cy), "l", 3)


def _far(words: Words) -> Iterator[Place]:
    """Places farther off, in eight directions, each with a line to the point."""
    mark, cx, cy = words.mark, words.cx, words.cy
    x, y = mark.x + mark.cx // 2, mark.y + mark.cy // 2
    for off, (right, down) in itertools.product(FAR, itertools.product((-1, 0, 1), repeat=2)):
        if not right and not down:
            continue
        # On a diagonal both sides share the distance.
        by = round(off / math.hypot(right, down)) + mark.cx // 2
        box = Box(
            x + (by if right > 0 else -by - cx if right else -cx // 2),
            y + (by if down > 0 else -by - cy if down else -cy // 2),
            cx,
            cy,
        )
        end = min(max(x, box.x), box.right), min(max(y, box.y), box.bottom)
        share = (mark.cx / 2 + points(2)) / math.dist((x, y), end)
        start = round(x + (end[0] - x) * share), round(y + (end[1] - y) * share)
        cost = FAR_COST + FAR.index(off) * 2 + abs(right * down)
        yield Place(box, "r" if right < 0 else "l", cost, (start, end))


def _free(
    words: Words, every: Sequence[Words], area: Box, taken: Sequence[Box], *, far: bool
) -> list[Place]:
    """The places where *words* cover nothing, the best first."""
    others = [other for other in every if other is not words]
    marks = [words.mark, *(other.mark for other in others)]
    out = []
    for place in (*_near(words, area), *(_far(words) if far else ())):
        box, clear = place.box, place.box.inset(-CLEAR)
        inside = (
            area.x <= box.x
            and box.right <= area.right
            and area.y <= box.y
            and box.bottom <= area.bottom
        )
        if not inside or any(clear.meets(each) for each in (*marks, *taken)):
            continue
        # The first box of a leader touches its own point.
        line = place.boxes()[2:]
        if any(part.meets(each) for part in line for each in (*marks[1:], *taken)):
            continue
        own = distance(box, words.mark)
        strange = (distance(box, other.mark) for other in others if other.item != words.item)
        wrong = 0 if place.leader or min(strange, default=math.inf) > own else WRONG_POINT
        out.append(place._replace(cost=(place.cost + wrong) * words.weight))
    return sorted(out, key=lambda place: place.cost)


def _apart(one: Place, other: Place, room: int) -> bool:
    """Whether two places can both be used, their words at least *room* from each other."""
    if one.box.inset(-room).meets(other.box):
        return False
    return not any(
        part.meets(place.box)
        for line, place in ((one, other), (other, one))
        for part in line.boxes()[1:]
    )


def _best(costs: Sequence[Sequence[float]], fits: dict[tuple[int, int, int], int]) -> list[int]:
    """The number of a place for each of the words with the lowest sum of costs, [] without one.

    *fits* holds for a place of some words, as bits, which places of other words it leaves free.
    """
    best: list[int] = []
    limit, steps = math.inf, 0

    def lowest(label: int, free: int) -> float:
        return costs[label][(free & -free).bit_length() - 1]

    def search(chosen: dict[int, int], free: dict[int, int], spent: float) -> None:
        nonlocal best, limit, steps
        steps += 1
        if not free:
            best, limit = [chosen[label] for label in range(len(costs))], spent
            return
        # The words with the fewest places left decide most.
        label = min(free, key=lambda each: free[each].bit_count())
        for number, cost in enumerate(costs[label]):
            if not free[label] >> number & 1:
                continue
            rest = {
                other: bits & fits[label, number, other]
                for other, bits in free.items()
                if other != label
            }
            if steps >= MAX_STEPS or not all(rest.values()):
                continue
            least = spent + cost + sum(lowest(*each) for each in rest.items())
            if least < limit:
                search({**chosen, label: number}, rest, spent + cost)

    search({}, {label: (1 << len(each)) - 1 for label, each in enumerate(costs)}, 0)
    return best


def find_places(
    every: Sequence[Words], area: Box, taken: Sequence[Box], *, far: bool
) -> list[Place] | None:
    """A place inside *area* for all words, off all points and *taken*, None without one.

    With *far*, words may also stand off their point, with a leader to it.
    """
    options = [_free(words, every, area, taken, far=far) for words in every]
    if not all(options):
        return None
    fits = {
        (one, number, other): sum(
            1 << at
            for at, theirs in enumerate(options[other])
            if _apart(place, theirs, APART if every[one].item != every[other].item else CLEAR)
        )
        for one, other in itertools.permutations(range(len(every)), 2)
        for number, place in enumerate(options[one])
    }
    found = _best([[place.cost for place in each] for each in options], fits)
    return [each[number] for each, number in zip(options, found, strict=True)] if found else None
