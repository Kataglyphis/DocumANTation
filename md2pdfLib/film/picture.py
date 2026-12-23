"""Cut a subject out of a photo and set it on a ground in the brand's colours, by PhotoCraft."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path

from md2pdfLib.film import artcraft
from md2pdfLib.film.artcraft import ArtCraftError, Command
from md2pdfLib.film.plates import Plate, css
from md2pdfLib.presentation.pptx.pictures import pixel_size
from md2pdfLib.presentation.pptx.tones import FOREST, NIGHT

# An edge a little inside the subject, or a rim of the old background stays around it.
EDGE = {
    "radius": 4,
    "smartRadius": True,
    "smooth": 12,
    "feather": 0.8,
    "contrast": 10,
    "shiftEdge": -45,
    "decontaminate": True,
}
_GRADIENT_STEPS = 8
Polygon = Sequence[tuple[float, float]]


@dataclass(frozen=True)
class Backdrop:
    """What stands behind a cut-out: a *ground*, a soft *light* on it, and a *fade* into it."""

    ground: str = NIGHT
    light: str = FOREST
    """The colour in the middle of the light, "" for none."""
    light_at: tuple[float, float] = (0.45, 0.38)
    """The middle of the light, in shares of the picture."""
    light_reach: float = 0.62
    """How far the light reaches, as a share of the picture's width."""
    fade: tuple[float, float] | None = None
    """From where to where the picture runs out into the ground, in shares of its height."""
    turned: bool = False
    """Whether the subject stands upside down; the light and the fade stay."""


def cut_out(
    photo: Path,
    out: Path,
    *,
    remove: Iterable[Polygon] = (),
    add: Iterable[Polygon] = (),
    **edge: object,
) -> Path:
    """Cut the subject of *photo* out to the PNG *out*, with an editable ``.pcraft`` beside it.

    *remove* and *add* are polygons, in pixels, where the program's own choice is wrong. *edge*
    overrides single values of ``EDGE``.
    """
    if not photo.is_file():
        raise ArtCraftError(f"no photo {photo}")
    if unknown := sorted(set(edge) - set(EDGE)):
        raise ArtCraftError(f"the edge has no {unknown[0]}; it has {', '.join(EDGE)}")
    edits = [
        {"tool": "lasso", "mode": mode, "points": [list(point) for point in polygon]}
        for mode, polygons in (("subtract", remove), ("add", add))
        for polygon in polygons
    ]
    refine = EDGE | edge | {"output": "newLayerWithMask", "edits": edits}
    commands = [Command("select.subject"), Command("select.refineEdge", refine)]
    editable = out.with_suffix(".pcraft")
    artcraft.photo(commands, editable, source=photo)
    return artcraft.photo_convert(editable, out)


def _light(backdrop: Backdrop, cx: int, cy: int) -> Command:
    x, y = backdrop.light_at[0] * cx, backdrop.light_at[1] * cy
    steps = [n / _GRADIENT_STEPS for n in range(_GRADIENT_STEPS + 1)]
    shown = [[step, round(100 * (1 - step) ** 1.5)] for step in steps]
    return Command(
        "gradient.fill.create",
        {
            "style": "radial",
            "from": [x, y],
            "to": [x + backdrop.light_reach * cx, y],
            "stops": [[0, css(backdrop.light)], [1, css(backdrop.light)]],
            "transparency": shown,
        },
    )


def _fade(ground: str, fade: tuple[float, float], cy: int) -> Command:
    if not 0 <= fade[0] < fade[1] <= 1:
        raise ArtCraftError(f"the fade {fade} needs two rising shares of the picture's height")
    steps = [n / _GRADIENT_STEPS for n in range(_GRADIENT_STEPS + 1)]
    return Command(
        "gradient.fill.create",
        {
            "style": "linear",
            "from": [0, fade[0] * cy],
            "to": [0, fade[1] * cy],
            "stops": [[0, css(ground)], [1, css(ground)]],
            "transparency": [[step, round(100 * step * step * (3 - 2 * step))] for step in steps],
        },
    )


def set_on(cut: Path, out: Path, backdrop: Backdrop, marks: Iterable[Plate] = ()) -> Path:
    """Set the cut-out PNG *cut* on *backdrop*, *marks* above it, and write *out* as PNG or JPEG.

    A ``.pcraft`` beside *out* keeps the ground, the light, the subject and the marks as layers.
    """
    if not cut.is_file():
        raise ArtCraftError(f"no cut-out {cut}")
    _, cx, cy = pixel_size(cut.read_bytes())
    commands = [_light(backdrop, cx, cy)] if backdrop.light else []
    place = {"path": str(cut.resolve()), "scale": 100, "center": [cx / 2, cy / 2]}
    commands.append(Command("file.placeEmbedded", place | {"smartObject": False}))
    if backdrop.turned:
        # Around the middle of the picture, not of the subject, so that it hangs from the top.
        turn = {"rotate": 180, "reference": [cx / 2, cy / 2]}
        commands.append(Command("edit.transform", turn))
    if backdrop.fade:
        commands.append(_fade(backdrop.ground, backdrop.fade, cy))
    for mark in marks:
        commands += mark.commands()
    editable = out.with_suffix(".pcraft")
    new = {"width": cx, "height": cy, "resolution": 72, "background": css(backdrop.ground)}
    artcraft.photo(commands, editable, new=new)
    return artcraft.photo_convert(editable, out)
