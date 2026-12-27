"""The constructor forms give the same geometries as the coordinates do."""

from hypothesis import given
from hypothesis import strategies as st

from pygeoif import geometry
from pygeoif.hypothesis.strategies import line_coords
from pygeoif.hypothesis.strategies import point_coords
from pygeoif.hypothesis.strategies import polygons
from pygeoif.types import LineType
from pygeoif.types import PointType


@given(point_coords())
def test_point_from_one_argument(coords: PointType) -> None:
    point = geometry.Point(*coords)

    assert geometry.Point(coords).wkt == point.wkt
    assert geometry.Point(list(coords)).wkt == point.wkt
    assert geometry.Point(point).wkt == point.wkt


@given(line_coords(min_points=1, max_points=10))
def test_points_as_coordinates(coords: LineType) -> None:
    points = [geometry.Point(*c) for c in coords]

    assert geometry.LineString(points).wkt == geometry.LineString(coords).wkt
    assert geometry.MultiPoint(points).wkt == geometry.MultiPoint(coords).wkt


@given(line_coords(min_points=1, max_points=10), st.data())
def test_tuples_and_lists_are_alike(coords: LineType, data: st.DataObject) -> None:
    mixed = [list(c) if data.draw(st.booleans()) else c for c in coords]
    repeated = [item for c in mixed for item in (c, tuple(c))]

    assert geometry.LineString(repeated).wkt == geometry.LineString(coords).wkt


@given(st.lists(polygons(max_points=8, max_interiors=2, has_z=False), max_size=3))
def test_multipolygon_from_polygons(members: list[geometry.Polygon]) -> None:
    expected = geometry.MultiPolygon.from_polygons(*members)

    assert geometry.MultiPolygon(members).wkt == expected.wkt
    assert (
        geometry.MultiPolygon(members, unique=True).wkt
        == geometry.MultiPolygon.from_polygons(*members, unique=True).wkt
    )
