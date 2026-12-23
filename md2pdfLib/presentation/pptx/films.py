"""Put a film on a slide, exactly over the still picture that shows before it plays."""

from __future__ import annotations

import hashlib
import re
import sys
from collections.abc import Mapping
from pathlib import Path
from urllib.parse import unquote
from xml.sax.saxutils import quoteattr

# Import as a package module even when run by path; see fit_titles.py.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from md2pdfLib.film.mp4 import read_film  # noqa: E402
from md2pdfLib.pandoc_builder import BuildError  # noqa: E402
from md2pdfLib.presentation.pptx.drawing import ComponentError  # noqa: E402
from md2pdfLib.presentation.pptx.geometry import SLIDE  # noqa: E402
from md2pdfLib.presentation.pptx.package import declare_default, relate  # noqa: E402
from md2pdfLib.presentation.pptx.pictures import WHOLE, Placement, embed  # noqa: E402
from md2pdfLib.presentation.pptx.pptx_common import RECT_GEOMETRY, DeckParts  # noqa: E402

# The timing names a film by its id, so it is one that dedupe_shape_ids() never has to change.
FILM_ID = 20000
_MEDIA = "http://schemas.microsoft.com/office/2007/relationships/media"
_P14 = "http://schemas.microsoft.com/office/powerpoint/2010/main"
# How far the shapes of a film and its still may differ before the picture jumps.
SHAPE_SLACK = 0.01
VOLUME = 80000
_FILM_RE = re.compile(rf"""(<p:cNvPr id=")({FILM_ID})(" name=["'](Film|Opening) )""")
_LENGTH_RE = re.compile(r"<!--Film (\d+)-->")
_END_RE = re.compile(r"(?:<p:extLst>(?:(?!</p:extLst>).)*</p:extLst>\s*)?</p:sld>\s*$", re.S)
_AT_ONCE = '<p:stCondLst><p:cond delay="0"/></p:stCondLst>'


def film_shape(
    parts: DeckParts,
    slide: str,
    folder: Path,
    source: str,
    still: Placement,
    alt: str,
    *,
    kind: str = "Film",
) -> str:
    """The film *source* from the deck's *folder* on the place of *still*, stored once."""
    path = folder / unquote(source)
    if not path.is_file():
        raise ComponentError(f"no film {source} in the deck's directory")
    if path.suffix.lower() != ".mp4":
        raise ComponentError(f"{source} is no .mp4, the kind that every PowerPoint plays")
    if still.window != WHOLE:
        raise ComponentError("a film shows all of its picture; leave out crop=")
    try:
        cx, cy, seconds = read_film(path)
    except BuildError as exc:
        raise ComponentError(str(exc)) from exc
    if abs(cx / cy * still.box.cy / still.box.cx - 1) > SHAPE_SLACK:
        raise ComponentError(
            f"{source} is {cx} by {cy}, another shape than its still {still.picture.name}"
        )
    data = path.read_bytes()
    part = f"ppt/media/brand-film-{hashlib.sha256(data).hexdigest()[:8]}.mp4"
    parts.added[part] = data
    declare_default(parts, "mp4", "video/mp4")
    target = f"../media/{part.rsplit('/', 1)[-1]}"
    link, media = relate(parts, slide, "video", target), relate(parts, slide, _MEDIA, target)
    x, y, wide, high = still.box
    # with_timing() numbers the films of a slide on from here.
    return (
        f'<p:pic><p:nvPicPr><p:cNvPr id="{FILM_ID}" name={quoteattr(f"{kind} {path.name}")} '
        f'descr={quoteattr(alt)}><a:hlinkClick r:id="" action="ppaction://media"/></p:cNvPr>'
        '<p:cNvPicPr><a:picLocks noChangeAspect="1"/></p:cNvPicPr>'
        f'<p:nvPr><a:videoFile r:link="{link}"/><p:extLst>'
        '<p:ext uri="{DAA4B4D4-6D71-4841-9C94-3DE7FCFB9230}">'
        f'<p14:media xmlns:p14="{_P14}" r:embed="{media}"/></p:ext></p:extLst></p:nvPr>'
        f'</p:nvPicPr><p:blipFill><a:blip r:embed="{still.picture.rel_id}"/>'
        "<a:stretch><a:fillRect/></a:stretch></p:blipFill>"
        f'<p:spPr><a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{wide}" cy="{high}"/></a:xfrm>'
        f"{RECT_GEOMETRY}</p:spPr></p:pic><!--Film {round(seconds * 1000)}-->"
    )


def opening_film(parts: DeckParts, slide: str, folder: Path, meta: Mapping[str, str]) -> list[str]:
    """The film of ``opening:`` over the whole title slide, nothing without one."""
    given = [key for key in ("opening", "opening-still", "opening-alt") if key in meta]
    if not given:
        return []
    if len(given) < 3:
        raise ComponentError(
            "a film on the title slide needs opening:, opening-still: and opening-alt:"
        )
    still = embed(parts, slide, folder, meta["opening-still"]).placed(SLIDE)
    if abs(still.window[2] - 1) > SHAPE_SLACK or abs(still.window[3] - 1) > SHAPE_SLACK:
        raise ComponentError(f"{meta['opening-still']} has not the shape of the slide")
    whole = Placement(still.picture, SLIDE, WHOLE)
    alt = meta["opening-alt"]
    return [film_shape(parts, slide, folder, meta["opening"], whole, alt, kind="Opening")]


def _target(shape: int) -> str:
    return f'<p:tgtEl><p:spTgt spid="{shape}"/></p:tgtEl>'


def _media(shape: int, node: int) -> str:
    """What makes the film play when somebody clicks it."""
    return (
        f'<p:video><p:cMediaNode vol="{VOLUME}"><p:cTn id="{node}" fill="hold" display="0">'
        '<p:stCondLst><p:cond delay="indefinite"/></p:stCondLst></p:cTn>'
        f"{_target(shape)}</p:cMediaNode></p:video>"
    )


def _by_itself(shape: int, length: int) -> str:
    """The main sequence that plays the film as soon as the slide shows; its nodes are 2 to 6."""
    play = (
        '<p:cmd type="call" cmd="playFrom(0.0)"><p:cBhvr>'
        f'<p:cTn id="6" dur="{length}" fill="hold"/>{_target(shape)}</p:cBhvr></p:cmd>'
    )
    effect = (
        '<p:par><p:cTn id="5" presetID="1" presetClass="mediacall" presetSubtype="0" fill="hold" '
        f'nodeType="afterEffect">{_AT_ONCE}<p:childTnLst>{play}</p:childTnLst></p:cTn></p:par>'
    )
    group = (
        f'<p:par><p:cTn id="4" fill="hold">{_AT_ONCE}<p:childTnLst>{effect}</p:childTnLst>'
        "</p:cTn></p:par>"
    )
    # The second condition starts the step with the slide, where a click would start it otherwise.
    start = (
        '<p:stCondLst><p:cond delay="indefinite"/><p:cond evt="onBegin" delay="0">'
        '<p:tn val="2"/></p:cond></p:stCondLst>'
    )
    ends = "".join(
        f'<p:{name}CondLst><p:cond evt="{event}" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond>'
        f"</p:{name}CondLst>"
        for name, event in (("prev", "onPrev"), ("next", "onNext"))
    )
    return (
        '<p:seq concurrent="1" nextAc="seek"><p:cTn id="2" dur="indefinite" nodeType="mainSeq">'
        f'<p:childTnLst><p:par><p:cTn id="3" fill="hold">{start}<p:childTnLst>{group}'
        f"</p:childTnLst></p:cTn></p:par></p:childTnLst></p:cTn>{ends}</p:seq>"
    )


def with_timing(xml: str) -> str:
    """The slide *xml* with the timing its films need, unchanged without a film."""
    films = [found.group(4) for found in _FILM_RE.finditer(xml)]
    if not films:
        return xml
    lengths = [int(length) for length in _LENGTH_RE.findall(xml)]
    numbers = iter(range(FILM_ID, FILM_ID + len(films)))
    xml = _FILM_RE.sub(lambda m: f"{m.group(1)}{next(numbers)}{m.group(3)}", xml)
    nodes = [
        _by_itself(FILM_ID + number, lengths[number])
        for number, kind in enumerate(films)
        if kind == "Opening"
    ]
    nodes += [_media(FILM_ID + number, 7 + number) for number in range(len(films))]
    timing = (
        '<p:timing><p:tnLst><p:par><p:cTn id="1" dur="indefinite" restart="never" '
        f'nodeType="tmRoot"><p:childTnLst>{"".join(nodes)}</p:childTnLst></p:cTn></p:par>'
        "</p:tnLst></p:timing>"
    )
    xml = _LENGTH_RE.sub("", xml)
    end = _END_RE.search(xml)
    if end is None or "<p:timing" in xml:
        raise ComponentError("the slide has no place for the timing of its film")
    return xml[: end.start()] + timing + xml[end.start() :]
