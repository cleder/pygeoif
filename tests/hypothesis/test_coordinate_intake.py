"""The constructor forms give the same geometries as the coordinates do."""

import array

import pytest
from hypothesis import HealthCheck
from hypothesis import given
from hypothesis import settings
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


# the polygons strategy rejects many of its draws
@settings(
    suppress_health_check=[HealthCheck.filter_too_much, HealthCheck.too_slow],
)
@given(st.lists(polygons(max_points=8, max_interiors=2, has_z=False), max_size=3))
def test_multipolygon_from_polygons(members: list[geometry.Polygon]) -> None:
    expected = geometry.MultiPolygon.from_polygons(*members)

    assert geometry.MultiPolygon(members).wkt == expected.wkt
    assert (
        geometry.MultiPolygon(members, unique=True).wkt
        == geometry.MultiPolygon.from_polygons(*members, unique=True).wkt
    )


@given(line_coords(min_points=3, max_points=8, has_z=False))
def test_points_in_rings_polygons_and_lines(coords: LineType) -> None:
    points = [geometry.Point(*c) for c in coords]

    assert geometry.LinearRing(points).wkt == geometry.LinearRing(coords).wkt
    assert geometry.Polygon(points).wkt == geometry.Polygon(coords).wkt
    assert (
        geometry.MultiLineString([points]).wkt == geometry.MultiLineString([coords]).wkt
    )


@given(line_coords(min_points=3, max_points=8, has_z=False), st.data())
def test_unique_does_not_depend_on_the_form(
    coords: LineType,
    data: st.DataObject,
) -> None:
    forms = st.sampled_from(["tuple", "list", "Point"])
    other: list[PointType | list[float] | geometry.Point] = []
    for c in coords:
        form = data.draw(forms)
        point = geometry.Point(*c)
        other.append({"tuple": c, "list": list(c), "Point": point}[form])

    assert (
        geometry.MultiPoint([*coords, *other], unique=True).wkt
        == geometry.MultiPoint(coords, unique=True).wkt
    )
    assert (
        geometry.MultiLineString([coords, other], unique=True).wkt
        == geometry.MultiLineString([coords]).wkt
    )
    assert (
        geometry.MultiPolygon([(coords,), (other,)], unique=True).wkt
        == geometry.MultiPolygon([(coords,)]).wkt
    )


@given(point_coords())
def test_wrapped_points_and_extra_z_are_rejected(coords: PointType) -> None:
    with pytest.raises(TypeError):
        geometry.LineString([[coords], [coords]])
    with pytest.raises(TypeError):
        geometry.MultiPoint([(coords,)])
    with pytest.raises(TypeError):
        geometry.Point(coords, z=1)


RING_POINTS = st.lists(
    st.tuples(st.integers(-100, 100), st.integers(-100, 100)),
    min_size=3,
    max_size=6,
)


class _ForeignRing:
    def __init__(self, points: list[tuple[int, int]]) -> None:
        self.coords = iter(points)


class _ForeignPolygon:
    geom_type = "Polygon"

    def __init__(
        self,
        shell: list[tuple[int, int]],
        holes: list[list[tuple[int, int]]],
    ) -> None:
        self.exterior = _ForeignRing(shell)
        self.interiors = [_ForeignRing(hole) for hole in holes]


@given(RING_POINTS, st.lists(RING_POINTS, max_size=2))
def test_unique_foreign_polygon_with_iterator_coords(shell, holes) -> None:
    unique = geometry.MultiPolygon([_ForeignPolygon(shell, holes)], unique=True)

    assert unique.wkt == geometry.MultiPolygon([(shell, holes)]).wkt


class _SinglePass:
    """Can be read only once, but is not an Iterator."""

    def __init__(self, points: list[tuple[int, int]]) -> None:
        self._points = iter(points)

    def __iter__(self):  # noqa: ANN204
        return self._points


@given(RING_POINTS, st.lists(RING_POINTS, max_size=2))
def test_unique_foreign_polygon_which_can_be_read_once(shell, holes) -> None:
    polygon = _ForeignPolygon(shell, holes)
    polygon.exterior.coords = _SinglePass(shell)
    for ring, hole in zip(polygon.interiors, holes, strict=True):
        ring.coords = _SinglePass(hole)
    polygon.interiors = iter(polygon.interiors)

    unique = geometry.MultiPolygon([polygon], unique=True)

    assert unique.wkt == geometry.MultiPolygon([(shell, holes)]).wkt


@given(RING_POINTS)
def test_unique_polygon_with_holes_given_as_none(shell) -> None:
    polygons = [(shell, None), (shell, [])]

    unique = geometry.MultiPolygon(polygons, unique=True)

    assert unique.wkt == geometry.MultiPolygon([(shell, None)]).wkt


@given(line_coords(min_points=3, max_points=8, has_z=False))
def test_one_shot_iterators_give_the_same_unique_geometries(coords: LineType) -> None:
    lines = geometry.MultiLineString([iter(coords), iter(coords)], unique=True)
    polygons_from_iterators = geometry.MultiPolygon(
        [(iter(coords), [iter(coords)])],
        unique=True,
    )
    polygons_from_lists = geometry.MultiPolygon([(coords, [coords])], unique=True)

    assert lines.wkt == geometry.MultiLineString([coords], unique=True).wkt
    assert polygons_from_iterators.wkt == polygons_from_lists.wkt


@given(line_coords(min_points=3, max_points=8, has_z=False))
def test_iterators_reusing_one_list_give_the_same_unique_lines(
    coords: LineType,
) -> None:
    def reused():  # noqa: ANN202
        point = [0.0, 0.0]
        for x, y in coords:
            point[0], point[1] = x, y
            yield point

    lines = geometry.MultiLineString([reused()], unique=True)

    assert lines.wkt == geometry.MultiLineString([coords], unique=True).wkt


@given(line_coords(min_points=3, max_points=8, has_z=False))
def test_unique_lines_of_unhashable_points(coords: LineType) -> None:
    line = [array.array("d", point) for point in coords]

    lines = geometry.MultiLineString([line, line], unique=True)

    assert lines.wkt == geometry.MultiLineString([line]).wkt


@given(line_coords(min_points=3, max_points=8, has_z=False))
def test_unique_copies_points_from_a_reused_array(coords: LineType) -> None:
    def reused():  # noqa: ANN202
        point = array.array("d", [0.0, 0.0])
        for x, y in coords:
            point[0], point[1] = x, y
            yield point

    multipoint = geometry.MultiPoint(reused(), unique=True)
    lines = geometry.MultiLineString([reused()], unique=True)
    plain = [array.array("d", c) for c in coords]

    assert multipoint.wkt == geometry.MultiPoint(plain, unique=True).wkt
    assert lines.wkt == geometry.MultiLineString([plain], unique=True).wkt


# few distinct values, so that repeated and empty points are drawn often
ROUGH_POINTS = st.tuples(
    st.sampled_from([0, 1, float("nan")]),
    st.sampled_from([0, 1]),
)
ROUGH_LINES = st.lists(ROUGH_POINTS, max_size=4)
ROUGH_POLYGONS = st.tuples(ROUGH_LINES, st.lists(ROUGH_LINES, max_size=2))


def _without_repeats(values: list) -> list:
    return [value for i, value in enumerate(values) if value not in values[:i]]


@given(st.lists(ROUGH_POINTS, max_size=6))
def test_unique_points_compare_the_built_points(points) -> None:
    built = [p.coords for p in map(geometry.Point, points)]

    unique = geometry.MultiPoint(points, unique=True)

    expected = [c for c in _without_repeats(built) if c]
    assert len(unique.geoms) == len(expected)
    assert [p.coords for p in unique.geoms] == expected


@given(st.lists(ROUGH_POINTS, max_size=6))
def test_empty_points_are_not_members(points) -> None:
    built = [p.coords for p in map(geometry.Point, points) if not p.is_empty]

    multi = geometry.MultiPoint(points)

    assert len(multi.geoms) == len(built)
    assert [p.coords for p in multi.geoms] == built


@given(st.lists(ROUGH_LINES, max_size=5))
def test_unique_lines_compare_the_built_lines(lines) -> None:
    built = [line.coords for line in map(geometry.LineString, lines)]

    unique = geometry.MultiLineString(lines, unique=True)

    expected = [c for c in _without_repeats(built) if c]
    assert len(unique.geoms) == len(expected)
    assert [line.coords for line in unique.geoms] == expected


@given(st.lists(ROUGH_LINES, max_size=5))
def test_empty_lines_are_not_members(lines) -> None:
    built = [line.coords for line in map(geometry.LineString, lines) if line]

    multi = geometry.MultiLineString(lines)

    assert len(multi.geoms) == len(built)
    assert [line.coords for line in multi.geoms] == built


@given(st.lists(ROUGH_POLYGONS, max_size=5))
def test_unique_polygons_compare_the_built_polygons(polygons) -> None:
    built = [
        () if p.is_empty else p.__geo_interface__["coordinates"]
        for p in (geometry.Polygon(*rings) for rings in polygons)
    ]

    unique = geometry.MultiPolygon(polygons, unique=True)

    expected = [c for c in _without_repeats(built) if c]
    assert len(unique.geoms) == len(expected)
    assert [p.__geo_interface__["coordinates"] for p in unique.geoms] == expected


@given(st.lists(ROUGH_POLYGONS, max_size=5))
def test_empty_polygons_are_not_members(polygons) -> None:
    built = [
        p.__geo_interface__["coordinates"]
        for p in (geometry.Polygon(*rings) for rings in polygons)
        if p
    ]

    multi = geometry.MultiPolygon(polygons)

    assert len(multi.geoms) == len(built)
    assert [p.__geo_interface__["coordinates"] for p in multi.geoms] == built


@given(line_coords(min_points=3, max_points=8, has_z=False))
def test_points_are_copied_without_unique(coords: LineType) -> None:
    def reused():  # noqa: ANN202
        point = array.array("d", [0.0, 0.0])
        for x, y in coords:
            point[0], point[1] = x, y
            yield point

    one_shot = [iter(point) for point in coords]

    assert geometry.LineString(reused()).wkt == geometry.LineString(coords).wkt
    assert geometry.LineString(one_shot).wkt == geometry.LineString(coords).wkt


@given(line_coords(min_points=2, max_points=8, has_z=False), st.data())
def test_unique_lines_ignore_consecutive_repeated_points(
    coords: LineType,
    data: st.DataObject,
) -> None:
    repeated = [
        point
        for point in coords
        for _ in range(data.draw(st.integers(min_value=1, max_value=3)))
    ]

    assert (
        geometry.MultiLineString([coords, repeated], unique=True).wkt
        == geometry.MultiLineString([coords]).wkt
    )
    assert (
        geometry.MultiLineString([repeated, coords], unique=True).wkt
        == geometry.MultiLineString([coords]).wkt
    )
