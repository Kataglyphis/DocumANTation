"""``::: photo``: a picture used big, with the detector's frame on what matters."""

from __future__ import annotations

import itertools
import sys
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.presentation.pptx.content import (  # noqa: E402
    Bullets,
    Image,
    Item,
    Run,
    Spec,
    plain,
)
from md2pdfLib.presentation.pptx.context import Context  # noqa: E402
from md2pdfLib.presentation.pptx.drawing import (  # noqa: E402
    ComponentError,
    Drawn,
    Framed,
    gradient,
    group,
    rectangle,
)
from md2pdfLib.presentation.pptx.frames import (  # noqa: E402
    detector_frame,
    keep_off,
    tag_box,
)
from md2pdfLib.presentation.pptx.geometry import (  # noqa: E402
    RIGHT,
    SLIDE,
    Box,
    across,
    down,
    points,
)
from md2pdfLib.presentation.pptx.grounds import reach, text_box_on, wishes  # noqa: E402
from md2pdfLib.presentation.pptx.pictures import (  # noqa: E402
    WHOLE,
    Picture,
    Placement,
    Region,
    focus_point,
    region,
)
from md2pdfLib.presentation.pptx.tones import NIGHT, TONES, Tone  # noqa: E402
from md2pdfLib.presentation.pptx.typeset import (  # noqa: E402
    Paragraph,
    Style,
    height_of,
    text_box,
    words_on,
)

SIDES = ("top", "bottom", "left", "right")
CAPTION_SIZE = 1400
CAPTION_GAP = points(7)
# Beside a wide picture the caption has a column of its own, down to the page number.
CAPTION_CX, BESIDE = across(0.16), across(0.025)
# Night over a white picture that gives a white title, and a muted caption, 4.5:1.
SHADE_TITLE, SHADE_CAPTION, SHADE_EDGE = 0.62, 0.73, 0.82
FADE = down(0.16)
SIDE_FADE = 0.45


def _frame(item: Item, placed: Placement) -> Framed:
    """An item of the list as a frame on its ``box=``, refused where it would not be seen."""
    if "box" not in item.attrs:
        raise ComponentError(f"'{item.text}' needs a box=\"x,y,width,height\"")
    part = region(item.attrs["box"])
    if not placed.shows(part):
        shown = ",".join(f"{share:.2f}" for share in placed.window)
        raise ComponentError(
            f"the box of '{item.text}' leaves the visible part of the picture, which is {shown}; "
            "move focus="
        )
    box = placed.to_slide(part).common(placed.box)
    bare = item.mark == "bare"
    return Framed(item.text, box, None if bare else tag_box(box, item.text, bounds=placed.box))


def _frames(spec: Spec, placed: Placement) -> tuple[Framed, ...]:
    """The frame around every part that the list names, no name on another one."""
    items = spec.items("box", ".bare") if spec.all(Bullets) else ()
    frames = tuple(_frame(item, placed) for item in items)
    for one, other in itertools.combinations(frames, 2):
        if one.tag and other.tag and one.tag.meets(other.tag):
            raise ComponentError(f"the names '{one.name}' and '{other.name}' lie on each other")
    return frames


def _frame_xml(frame: Framed, bounds: Box) -> str:
    """The frame as one object that says what it is around."""
    if frame.tag:
        return detector_frame(frame.box, frame.name, bounds=bounds)
    only = [detector_frame(frame.box, bounds=bounds)]
    return group(f"Frame {frame.name}", frame.box, only, alt=f"Frame around {frame.name}")


def _picture(
    placed: Placement, image: Image, frames: Sequence[Framed], context: Context
) -> list[str]:
    """The picture with its frames on it, or the film whose still it is."""
    if film := image.attrs.get("film"):
        if frames:
            raise ComponentError("a film would play under the frames; draw them into the film")
        return [context.film(film, placed, _alt(image))]
    return [placed.xml(_alt(image)), *(_frame_xml(frame, placed.box) for frame in frames)]


def _caption_style(tone: Tone) -> Style:
    return Style(CAPTION_SIZE, tone.muted, strong=tone.strong, code=tone.figure)


def _caption(runs: tuple[Run, ...], cx: int, tone: Tone) -> tuple[list[Paragraph], int]:
    """The line of a picture and its height, nothing for a picture without one."""
    if not plain(runs).strip():
        return [], 0
    text = [Paragraph(runs, _caption_style(tone))]
    return text, height_of(text, cx)


def _alt(image: Image) -> str:
    alt = image.attrs.get("alt") or image.alt
    if not alt:
        raise ComponentError(f"{image.path} needs a caption or alt= to say what it shows")
    return alt


# A picture up to the edges


def _shade(area: Box, side: str, stops: Sequence[tuple[float, float]], extent: int) -> str:
    """Night over the picture from one *side* inwards, by (position, alpha) stops."""
    strip = {
        "top": area._replace(cy=extent),
        "bottom": area._replace(y=area.bottom - extent, cy=extent),
    }[side]
    colors = [(at, NIGHT, alpha) for at, alpha in stops]
    return rectangle(f"Shade {side}", strip, gradient(colors, 90))


def _blend(area: Box, side: str, tone: Tone) -> str:
    """The colour of the slide, running out over the picture from its *side*."""
    # A hair more than the picture, or its edge shows as a thin line.
    cx, over = round(area.cx * SIDE_FADE), points(1)
    strip = area._replace(x=area.x - over if side == "left" else area.right - cx, cx=cx + over)
    stops = [(0, 1.0), (0.3, 0.72), (1, 0.0)]
    if side == "right":
        stops = [(1 - at, alpha) for at, alpha in reversed(stops)]
    return rectangle(
        f"Blend {side}", strip, gradient([(at, tone.background, alpha) for at, alpha in stops])
    )


def _sides(spec: Spec, tone: Tone) -> set[str]:
    """The sides that ``scrim=`` names."""
    sides = {side.strip() for side in spec.attrs.get("scrim", "").split(",") if side.strip()}
    if unknown := sides - set(SIDES):
        raise ComponentError(f"scrim={min(unknown)} is unknown; use {', '.join(SIDES)}")
    if sides - {"bottom"} and not tone.dark:
        raise ComponentError("scrim= at the top or a side needs tone=night or tone=deep")
    return sides


def _title_shade(area: Box, top: int) -> str:
    """Night behind a title, running out below the *top* of the content."""
    extent = top + FADE
    stops = [(0, SHADE_EDGE), (top / extent, SHADE_TITLE), (1, 0)]
    return _shade(area, "top", stops, extent)


def _foot_shade(area: Box, top: int) -> str:
    """Night behind the texts from *top* down to the lower edge of the picture."""
    extent = area.bottom - top + FADE
    stops = [(0, 0), (FADE / extent, SHADE_CAPTION), (1, SHADE_EDGE)]
    return _shade(area, "bottom", stops, extent)


def _full(spec: Spec, image: Image, box: Box, context: Context) -> Drawn:
    """The picture over all that the component may paint, cropped around its focus."""
    night, area, sides = TONES["night"], reach(box, context), _sides(spec, context.tone)
    placed = context.picture(image.path).placed(area, focus_point(spec.attrs.get("focus")))
    wish = wishes(area, night, context, titled=area.cx == SLIDE.cx or "top" in sides)
    behind = [placed.xml(_alt(image))]
    if area.y <= 0 and wish.clear is None:
        behind.append(_title_shade(area, box.y))
    room, frames = text_box_on(area, box), _frames(spec, placed)
    text, cy = _caption(image.caption, room.cx, night)
    if cy or area.bottom >= SLIDE.bottom or "bottom" in sides:
        # The page number and a source line stand in the last tenth of the slide.
        foot = area.bottom - down(0.1)
        behind.append(_foot_shade(area, min(room.bottom - cy, foot) if cy else foot))
    # Over the shades, or a dark block ends at the edge of a green slide.
    behind += [_blend(area, side, context.tone) for side in ("left", "right") if side in sides]
    shapes = [_frame_xml(frame, area) for frame in frames]
    if text:
        place = room._replace(y=room.bottom - cy, cy=cy)
        keep_off(frames, "caption", words_on(place, text))
        shapes.append(text_box("Caption", place, text))
    return wish._replace(shapes=shapes, cy=box.cy, behind=tuple(behind), frames=frames)


# The whole picture


def _shown(spec: Spec, picture: Picture) -> tuple[Picture, Region]:
    """The part of the picture that ``crop=`` names, and a picture of that shape to place it."""
    crop = spec.attrs.get("crop", "none")
    window = WHOLE if crop == "none" else region(crop, "crop")
    cx, cy = round(picture.cx * window[2]), round(picture.cy * window[3])
    if not cx or not cy:
        raise ComponentError(f'crop="{crop}" leaves nothing of the picture')
    return replace(picture, cx=cx, cy=cy), window


def _wide(spec: Spec, image: Image, box: Box, context: Context) -> Drawn:
    """The whole picture under the title, as large as it can be, its line beside it."""
    if not context.full:
        raise ComponentError("fit=wide needs the slide for itself; use fit=inset")
    picture, window = _shown(spec, context.picture(image.path))
    captioned = bool(plain(image.caption).strip())
    right = RIGHT - CAPTION_CX - BESIDE if captioned else SLIDE.right
    room = Box(0, box.y, right, SLIDE.bottom - box.y)
    fitted = picture.fitted(room)
    area = fitted._replace(x=0, y=SLIDE.bottom - fitted.cy)
    placed = Placement(picture, area, window)
    frames = _frames(spec, placed)
    shapes = _picture(placed, image, frames, context)
    x = area.right + BESIDE
    text, cy = _caption(image.caption, RIGHT - x, context.tone)
    if text:
        shapes.append(text_box("Caption", Box(x, box.bottom - cy, RIGHT - x, cy), text))
    clear = Box(x, area.y, max(0, RIGHT - x), area.cy)
    return Drawn(shapes, box.cy, clear=clear, frames=frames)


def _inset(spec: Spec, image: Image, box: Box, context: Context) -> Drawn:
    """The whole picture inside the text's margins, its line under it."""
    picture, window = _shown(spec, context.picture(image.path))
    text, cy = _caption(image.caption, box.cx, context.tone)
    below = cy + CAPTION_GAP if cy else 0
    if below >= box.cy:
        raise ComponentError("the caption leaves no room for the picture")
    area = picture.fitted(box._replace(cy=box.cy - below))._replace(x=box.x, y=box.y)
    placed = Placement(picture, area, window)
    frames = _frames(spec, placed)
    shapes = _picture(placed, image, frames, context)
    if text:
        place = Box(box.x, area.bottom + CAPTION_GAP, box.cx, cy)
        shapes.append(text_box("Caption", place, text))
    return Drawn(shapes, area.cy + below, frames=frames)


# How a picture fills its room, and the attributes that each way reads. The first is the default.
FITS = {
    "full": (_full, ("focus", "scrim")),
    "wide": (_wide, ("crop",)),
    "inset": (_inset, ("crop",)),
}


def draw(spec: Spec, box: Box, context: Context) -> Drawn:
    """The one picture, by its ``fit=``."""
    spec.holds(Image, Bullets)
    images = spec.all(Image)
    if len(images) != 1:
        raise ComponentError("holds one picture; put two photos in a ::: row")
    images[0].takes("alt", "film")
    Item(images[0].caption).check()
    fit, known = FITS[spec.choice("fit", FITS)]
    if "film" in images[0].attrs and fit is _full:
        raise ComponentError("a film shows all of its picture; use fit=wide or fit=inset")
    spec.takes("fit", *known)
    return fit(spec, images[0], box, context)
