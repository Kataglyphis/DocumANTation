"""SVG path data becomes freeform geometry, and broken data is refused."""

from __future__ import annotations

from xml.etree import ElementTree

import pytest

from md2pdfLib.presentation.pptx.drawing import Box, ComponentError
from md2pdfLib.presentation.pptx.paths import Segment, freeform, geometry, parse_path, polyline

A = 'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"'


def test_relative_and_short_commands_become_absolute():
    assert parse_path("m1 1 2 0v3h-2z") == [
        Segment("M", ((1, 1),)),
        Segment("L", ((3, 1),)),
        Segment("L", ((3, 4),)),
        Segment("L", ((1, 4),)),
        Segment("Z"),
    ]


def test_a_quarter_arc_is_one_curve_that_ends_where_it_should():
    _, curve = parse_path("M1 0A1 1 0 0 1 0 1")
    (x1, y1), (x2, y2), end = curve.points
    assert (x1, y1, x2, y2) == pytest.approx((1, 0.5523, 0.5523, 1), abs=1e-3)
    assert end == pytest.approx((0, 1))


@pytest.mark.parametrize(("sweep", "side"), [(1, -5), (0, 5)])
def test_an_arc_bends_to_the_side_its_sweep_names(sweep: int, side: int):
    _, first, _ = parse_path(f"M0 0A5 5 0 0 {sweep} 10 0")
    assert first.points[-1] == pytest.approx((5, side))


def test_a_full_circle_from_two_arcs_uses_four_curves():
    kinds = [s.kind for s in parse_path("M0 5A5 5 0 1 1 10 5A5 5 0 1 1 0 5Z")]
    assert kinds == ["M", "C", "C", "C", "C", "Z"]


def test_smooth_curves_mirror_the_last_handle():
    _, _, smooth = parse_path("M0 0C0 1 1 2 2 2S4 3 4 4")
    assert smooth.points[0] == (3, 2)


@pytest.mark.parametrize("data", ["", "L1 1", "M1", "M1 1 X", "M1 1L2", "1 2"])
def test_broken_path_data_is_refused(data: str):
    with pytest.raises(ComponentError):
        parse_path(data)


def test_the_geometry_is_well_formed_and_an_open_line_takes_no_fill():
    root = ElementTree.fromstring(
        geometry(polyline([(0, 0), (2, 1)]), 2, 1, filled=False).replace(
            "<a:custGeom>", f"<a:custGeom {A}>"
        )
    )
    path = root.find(".//{*}path")
    assert path is not None and path.get("fill") == "none" and path.get("w") == "2000"


def test_a_freeform_keeps_its_box():
    assert '<a:off x="1" y="2"/><a:ext cx="3" cy="4"/>' in freeform(
        "X", Box(1, 2, 3, 4), "M0 0L1 1Z", (1, 1), ""
    )
