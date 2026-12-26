"""Test Polygons with Hypothesis."""

import pytest
from hypothesis import HealthCheck
from hypothesis import given
from hypothesis import settings
from hypothesis.strategies import DataObject
from hypothesis.strategies import data
from hypothesis.strategies import integers
from hypothesis.strategies import sampled_from

from pygeoif import geometry
from pygeoif.exceptions import WKTParserError
from pygeoif.factories import force_2d
from pygeoif.factories import from_wkt
from pygeoif.factories import shape
from pygeoif.hypothesis.strategies import epsg4326
from pygeoif.hypothesis.strategies import polygons


def test_max_points_lt_3() -> None:
    with pytest.raises(ValueError, match=r"^max_points must be greater than 3"):
        polygons(max_points=3).example()


@given(polygons(srs=epsg4326))
def test_from_wkt_epsg_4326(poly: geometry.Polygon) -> None:
    assert poly == from_wkt(str(poly))


@settings(suppress_health_check=[HealthCheck.filter_too_much])
@given(polygons())
def test_repr_eval(poly: geometry.Polygon) -> None:
    assert eval(repr(poly), {}, {"Polygon": geometry.Polygon}) == poly


@given(polygons())
def test_shape(poly: geometry.Polygon) -> None:
    assert poly == shape(poly)


@given(polygons())
def test_bounds(poly: geometry.Polygon) -> None:
    assert poly.bounds == force_2d(poly).bounds


@given(polygons())
def test_convex_hull_bounds(poly: geometry.Polygon) -> None:
    """
    Test that the convex hull calculation preserves the original bounds.

    The bounds of the convex hull of a Polygon must be equal to the bounds of
    the Polygon itself.
    """
    assert poly.convex_hull
    assert poly.convex_hull.bounds == poly.bounds
    assert poly.exterior.convex_hull == poly.convex_hull


@given(polygons(min_interiors=1))
def test_interiors(poly: geometry.Polygon) -> None:
    """Test that the strategy generates Polygons with interiors."""
    assert tuple(poly.interiors)


@given(polygons(max_interiors=0))
def test_no_interiors(poly: geometry.Polygon) -> None:
    """Test that the strategy generates Polygons without interiors."""
    assert not tuple(poly.interiors)


@given(polygons(srs=epsg4326))
def test_from_coordinates(polygon: geometry.Polygon) -> None:
    assert geometry.Polygon.from_coordinates(polygon.coords) == polygon


@given(polygons(srs=epsg4326), integers(min_value=3, max_value=6))
def test_from_coordinates_too_many_elements(
    polygon: geometry.Polygon,
    length: int,
) -> None:
    ring = polygon.exterior.coords
    # a valid (shell, holes) prefix, so that dropping the surplus would not raise
    coordinates = (ring, (), *(ring,) * (length - 2))

    with pytest.raises(TypeError):
        geometry.Polygon.from_coordinates(coordinates)  # type: ignore [arg-type]


@given(polygons(srs=epsg4326), data())
def test_from_wkt_stray_plus_sign(poly: geometry.Polygon, choice: DataObject) -> None:
    wkt = poly.wkt
    ends = [i + 1 for i, char in enumerate(wkt) if char.isdigit() or char == ")"]
    position = choice.draw(sampled_from(ends))

    with pytest.raises(WKTParserError):
        from_wkt(f"{wkt[:position]}+{wkt[position:]}")
