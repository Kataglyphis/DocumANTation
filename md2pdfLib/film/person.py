"""Cut a speaker out of a recording whose background is dark or blurred, with less noise.

Needs the extra ``film`` (NumPy and OpenCV), which nothing else in the package does.
"""

from __future__ import annotations

import os
from collections.abc import Iterator, Sequence
from concurrent.futures import ProcessPoolExecutor
from itertools import repeat
from pathlib import Path

from md2pdfLib.film.artcraft import ArtCraftError
from md2pdfLib.film.motion import FPS
from md2pdfLib.film.talk import Talk

try:
    import cv2
    import numpy as np
except ImportError as error:
    raise ArtCraftError(f"the cut-out needs the extra 'film': {error}") from error

# The search for the person runs at this height; more only finds more noise.
SEARCH = 540
# Frames before and after that clean each one.
AROUND = 2
# How different a pixel may be from its neighbour frame before it is no noise, in grey levels.
NOISE = 6.0
# Finer structure than this, in grey levels, is no blurred background.
SHARP = 1.6
# The background never comes through a gap in the person that is narrower than this.
GAP = 7
# How many times more common a colour must be in the person than in the room to be the person's.
COMMON = 4.0
Box = tuple[int, int, int, int]


def _soft(picture: np.ndarray, radius: float) -> np.ndarray:
    return cv2.GaussianBlur(picture, (0, 0), radius)


def _disc(size: int) -> np.ndarray:
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (size, size))


def _largest(mask: np.ndarray) -> np.ndarray:
    """The largest connected part of *mask*."""
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=4)
    if count < 2:
        return mask
    return (labels == 1 + stats[1:, cv2.CC_STAT_AREA].argmax()).astype(np.uint8)


def _structure(picture: np.ndarray, radius: float) -> np.ndarray:
    """How much fine structure lies around each pixel, in grey levels."""
    f = picture.astype(np.float32)
    return np.sqrt(_soft(((_soft(f, 0.8) - _soft(f, 2.5)) ** 2).mean(2), radius))


def _outside(picture: np.ndarray) -> np.ndarray:
    """What is surely background: smooth or dark, and joined to the upper or side edges."""
    dark = _soft(picture.astype(np.float32).mean(2), 2) < 9
    smooth = ((_structure(picture, 1.5) < SHARP) | dark).astype(np.uint8)
    smooth = cv2.erode(smooth, _disc(GAP))
    _, labels = cv2.connectedComponents(smooth, connectivity=4)
    height = len(labels)
    # The person leaves the frame at the bottom, so nothing there says what is background.
    sides = labels[: height * 3 // 4, [0, -1]]
    touching = np.unique(np.concatenate([labels[0], sides.ravel()]))
    found = np.isin(labels, touching[touching > 0]).astype(np.uint8)
    return cv2.dilate(found, _disc(GAP - 2)) > 0


def _alike(picture: np.ndarray, person: np.ndarray, room: np.ndarray) -> np.ndarray:
    """Where the colour of the *picture* is far more common in the *person* than in the *room*."""
    lab = cv2.cvtColor(_soft(picture, 1.5), cv2.COLOR_BGR2LAB).astype(np.int32)
    # Coarse in brightness, fine in hue: a fold in the cloth keeps its hue.
    color = lab[..., 0] // 32 * 1024 + lab[..., 1] // 8 * 32 + lab[..., 2] // 8
    counts = [np.bincount(color[where], minlength=8192) / where.sum() for where in (person, room)]
    return (counts[0] > COMMON * counts[1] + 1e-4)[color]


def find_person(picture: np.ndarray) -> np.ndarray:
    """1 where the person is in the BGR *picture*, 0 elsewhere."""
    height, width = picture.shape[:2]
    scale = min(1.0, SEARCH / height)
    small = cv2.resize(picture, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    outside = _outside(small)
    hints = np.full(outside.shape, cv2.GC_PR_FGD, np.uint8)
    hints[outside] = cv2.GC_BGD
    deep = cv2.distanceTransform((~outside).astype(np.uint8), cv2.DIST_L2, 5)
    core = _largest((deep > SEARCH / 30).astype(np.uint8)) > 0
    if not core.any() or core.all():
        raise ArtCraftError("no person stands out from the background of this frame")
    hints[core] = cv2.GC_FGD
    # Plain cloth is as smooth as a blurred room, only its colour tells them apart.
    hints[outside & _alike(small, core, outside)] = cv2.GC_PR_FGD
    back, front = np.zeros((1, 65)), np.zeros((1, 65))
    # With hints of its own GrabCut reads no box.
    cv2.grabCut(small, hints, (0, 0, 1, 1), back, front, 3, cv2.GC_INIT_WITH_MASK)
    found = np.isin(hints, (cv2.GC_FGD, cv2.GC_PR_FGD)).astype(np.uint8)
    found = _largest(cv2.morphologyEx(found, cv2.MORPH_OPEN, _disc(5)))
    found = cv2.morphologyEx(found, cv2.MORPH_CLOSE, _disc(7))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(1 - found)
    for hole in range(1, count):
        if stats[hole, cv2.CC_STAT_AREA] < found.size / 1000:
            found[labels == hole] = 1
    return cv2.resize(found, (width, height), interpolation=cv2.INTER_LINEAR)


def _average(picture: np.ndarray, where: np.ndarray, radius: float) -> np.ndarray:
    """The mean colour of the pixels *where* around each pixel."""
    weight = _soft(where, radius)[..., None]
    return _soft(picture * where[..., None], radius) / np.maximum(weight, 1e-3)


def matte(picture: np.ndarray, found: np.ndarray) -> np.ndarray:
    """How much of each pixel is the person, from 0 to 1, by the colours beside the edge."""
    f = picture.astype(np.float32)
    # The person goes on below the frame, so the lower edge of the picture is no edge of theirs.
    below = cv2.copyMakeBorder(found, 0, 32, 0, 0, cv2.BORDER_REPLICATE)
    inside = cv2.erode(below, _disc(13))[:-32].astype(np.float32)
    outside = 1 - cv2.dilate(below, _disc(13))[:-32].astype(np.float32)
    person, room = _average(f, inside, 8), _average(f, outside, 8)
    apart = person - room
    size = (apart**2).sum(2)
    share = np.clip(((f - room) * apart).sum(2) / np.maximum(size, 1), 0, 1)
    # Where both sides look alike, the colour says nothing and the shape decides.
    trust = np.clip((np.sqrt(size) - 30) / 40, 0, 1) * (1 - inside) * (1 - outside)
    edge = _soft(found.astype(np.float32), 1.0)
    return np.clip(share * trust + edge * (1 - trust), 0, 1)


def _spread(picture: np.ndarray, alpha: np.ndarray) -> np.ndarray:
    """*picture* with the person's own colours out to the edge, where the room shines through."""
    inside = cv2.erode((alpha > 0.97).astype(np.uint8), _disc(5)).astype(np.float32)
    keep = np.clip(_soft(inside, 1.5)[..., None] * 1.6 - 0.3, 0, 1)
    return picture * keep + _average(picture, inside, 5) * (1 - keep)


def _cleaned(frames: Sequence[tuple[np.ndarray, np.ndarray]], at: int) -> np.ndarray:
    """Frame *at* with alpha: cleaned with the frames around it, moved to fit."""
    flow = cv2.DISOpticalFlow.create(cv2.DISOPTICAL_FLOW_PRESET_FAST)
    picture, own = frames[at]
    gray = cv2.cvtColor(picture, cv2.COLOR_BGR2GRAY)
    here = picture.astype(np.float32)
    total, weight, alphas = here.copy(), np.ones((*gray.shape, 1), np.float32), [own]
    still = np.zeros((*gray.shape, 2), np.float32)
    rows, columns = np.mgrid[0 : gray.shape[0], 0 : gray.shape[1]].astype(np.float32)
    for other, alpha in (frame for number, frame in enumerate(frames) if number != at):
        moved = flow.calc(gray, cv2.cvtColor(other, cv2.COLOR_BGR2GRAY), still.copy())
        x, y = columns + moved[..., 0], rows + moved[..., 1]
        border = cv2.BORDER_REPLICATE
        there = cv2.remap(other, x, y, cv2.INTER_CUBIC, borderMode=border).astype(np.float32)
        # Where the frames disagree something else moved in, and averaging would leave a ghost.
        alike = np.exp(-((_soft(np.abs(there - here).mean(2), 2) / NOISE) ** 2))[..., None]
        total += there * alike
        weight += alike
        alphas.append(cv2.remap(alpha, x, y, cv2.INTER_LINEAR, borderMode=border))
    alpha = np.median(np.stack(alphas), axis=0) if len(alphas) > 2 else own
    color = _spread(total / weight, alpha)
    return np.dstack([np.clip(color, 0, 255), alpha * 255]).round().astype(np.uint8)


def _read(recording: Path, first: int, last: int, box: Box | None) -> Iterator[np.ndarray]:
    """The frames *first* to *last* of *recording*, cut to *box*."""
    video = cv2.VideoCapture(str(recording))
    try:
        for number in range(last + 1):
            # Jumping to a frame lands beside it in many recordings, so count them.
            if not video.grab():
                raise ArtCraftError(f"{recording.name} is over at frame {number}")
            if number >= first:
                frame = video.retrieve()[1]
                left, top, right, bottom = box or (0, 0, frame.shape[1], frame.shape[0])
                yield frame[top:bottom, left:right]
    finally:
        video.release()


def _part(recording: Path, out: Path, wanted: Sequence[int], count: int, box: Box | None) -> None:
    """Cut the *wanted* neighbouring frames of a recording that has *count* of them."""
    cv2.setNumThreads(1)
    first, last = max(0, wanted[0] - AROUND), min(count - 1, wanted[-1] + AROUND)
    window: dict[int, tuple[np.ndarray, np.ndarray]] = {}
    source = enumerate(_read(recording, first, last, box), first)
    for number in wanted:
        until = min(number + AROUND, last)
        while until not in window:
            at, picture = next(source)
            window[at] = picture, matte(picture, find_person(picture))
        window = {at: frame for at, frame in window.items() if at >= number - AROUND}
        picture = _cleaned(list(window.values()), list(window).index(number))
        file = out / f"{number:04d}.webp"
        if not cv2.imwrite(str(file), picture, [cv2.IMWRITE_WEBP_QUALITY, 95]):
            raise ArtCraftError(f"cannot write {file}")


def _pieces(talk: Talk, jobs: int) -> list[list[int]]:
    """Every frame that the *talk* shows, in rows of neighbours that keep all *jobs* busy."""
    rows: list[list[int]] = []
    shown = range(round(talk.at * FPS), round(talk.end * FPS) + 1)
    frames = sorted({talk.frame(at / FPS) for at in shown})
    # Every row reads a few frames more than it writes, so very short ones cost time again.
    size = min(60, max(8, -(-len(frames) // jobs)))
    for frame in frames:
        if rows and frame == rows[-1][-1] + 1 and len(rows[-1]) < size:
            rows[-1].append(frame)
        else:
            rows.append([frame])
    return rows


def cut_person(
    recording: Path, out: Path, talk: Talk, *, box: Box | None = None, jobs: int | None = None
) -> Path:
    """Write every frame of *recording* that *talk* shows to *out*, as a transparent WebP.

    *box* is the part of the picture to keep, as left, top, right and bottom; the smaller it is,
    the larger the person can stand in the film. *jobs* is the number of processes.
    """
    video = cv2.VideoCapture(str(recording))
    if not video.isOpened():
        raise ArtCraftError(f"cannot read {recording}")
    rate, count = video.get(cv2.CAP_PROP_FPS), int(video.get(cv2.CAP_PROP_FRAME_COUNT))
    video.release()
    if abs(rate - FPS) > 0.01:
        raise ArtCraftError(f"{recording.name} has {rate:g} frames a second, the film has {FPS}")
    if talk.frame(talk.end) >= count:
        raise ArtCraftError(f"{recording.name} is over at frame {count}, before the talk")
    out.mkdir(parents=True, exist_ok=True)
    jobs = jobs or max(1, (os.cpu_count() or 2) // 2)
    parts = _pieces(talk, jobs)
    with ProcessPoolExecutor(jobs) as pool:
        fixed = repeat(count), repeat(box)
        # Reading the results raises what went wrong in a process.
        list(pool.map(_part, repeat(recording), repeat(out), parts, *fixed))
    return out
