"""Test MultiPolygons with Hypothesis."""

import pytest
from hypothesis import given
from hypothesis.strategies import DataObject
from hypothesis.strategies import data
from hypothesis.strategies import integers
from hypothesis.strategies import lists
from hypothesis.strategies import sampled_from

from pygeoif import geometry
from pygeoif.exceptions import WKTParserError
from pygeoif.factories import force_2d
from pygeoif.factories import force_3d
from pygeoif.factories import from_wkt
from pygeoif.factories import shape
from pygeoif.hypothesis.strategies import epsg4326
from pygeoif.hypothesis.strategies import multi_polygons

SHELLS = [
    ((0, 0), (0, 1), (1, 1), (0, 0)),
    ((2, 2), (2, 3), (3, 3), (2, 2)),
    ((4, 4), (4, 5), (5, 5), (4, 4)),
]


@given(multi_polygons(srs=epsg4326))
def test_from_wkt_epsg_4326(multi_poly: geometry.MultiPolygon) -> None:
    assert multi_poly == from_wkt(str(multi_poly))


@given(multi_polygons(srs=epsg4326))
def test_repr_eval(multi_poly: geometry.MultiPolygon) -> None:
    assert (
        eval(repr(multi_poly), {}, {"MultiPolygon": geometry.MultiPolygon})
        == multi_poly
    )


@given(multi_polygons(srs=epsg4326))
def test_shape(multi_poly: geometry.MultiPolygon) -> None:
    assert multi_poly == shape(multi_poly)


@given(multi_polygons(srs=epsg4326))
def test_bounds(multi_poly: geometry.MultiPolygon) -> None:
    assert multi_poly.bounds == force_2d(multi_poly).bounds


@given(multi_polygons(srs=epsg4326))
def test_convex_hull(multi_poly: geometry.MultiPolygon) -> None:
    assert multi_poly.convex_hull == force_2d(multi_poly.convex_hull)
    assert multi_poly.convex_hull == force_2d(multi_poly).convex_hull
    assert multi_poly.convex_hull == force_3d(multi_poly).convex_hull


@given(multi_polygons(srs=epsg4326))
def test_convex_hull_bounds(multi_poly: geometry.MultiPolygon) -> None:
    """
    Test that the convex hull calculation preserves the original bounds.

    The bounds of the convex hull of a MultiPolygon must be equal to the bounds of
    the MultiPolygon itself.
    """
    assert multi_poly.convex_hull
    assert multi_poly.convex_hull.bounds == multi_poly.bounds


@given(lists(sampled_from(SHELLS), min_size=1))
def test_unique_property(shells: list[tuple[tuple[int, int], ...]]) -> None:
    polygons = geometry.MultiPolygon([(shell,) for shell in shells], unique=True)

    assert [p.exterior.coords for p in polygons.geoms] == list(dict.fromkeys(shells))


@given(multi_polygons(srs=epsg4326), data())
def test_from_wkt_stray_text(
    multi_poly: geometry.MultiPolygon,
    choice: DataObject,
) -> None:
    wkt = multi_poly.wkt
    ends = [i + 1 for i, char in enumerate(wkt) if char == ")"]
    position = choice.draw(sampled_from(ends))
    stray = choice.draw(sampled_from([" 1", "+1", "-", "(", ")", " Z"]))

    with pytest.raises(WKTParserError):
        from_wkt(f"{wkt[:position]}{stray}{wkt[position:]}")


@given(multi_polygons(srs=epsg4326))
def test_from_wkt_spaced_parentheses(multi_poly: geometry.MultiPolygon) -> None:
    spaced = multi_poly.wkt.replace("(", " ( ").replace(")", " ) ")

    assert from_wkt(spaced) == multi_poly


@given(integers(min_value=2, max_value=5), sampled_from([False, True]))
def test_holes_outside_a_sequence_are_rejected(number, unique) -> None:
    ring = ((0, 0), (1, 0), (1, 1), (0, 0))

    with pytest.raises(TypeError, match=r"\(shell, holes\)"):
        geometry.MultiPolygon([(ring, *[ring] * number)], unique=unique)
