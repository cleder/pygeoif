"""
What the constructors, shape() and from_wkt() accept and raise.

Some of this is accidental, the tests record it so that it does not change unnoticed.
"""

import array
import math
import typing
from functools import partial
from typing import NamedTuple

import pytest

from pygeoif import factories
from pygeoif import geometry
from pygeoif import types
from pygeoif.exceptions import DimensionError
from pygeoif.exceptions import WKTParserError

NAN = float("nan")
RING = [(0, 0), (1, 0), (1, 1)]


@pytest.mark.parametrize(
    ("build", "expected"),
    [
        (lambda: geometry.Point(1, 2), "POINT (1 2)"),
        (lambda: geometry.Point(1, 2, 3), "POINT Z (1 2 3)"),
        (lambda: geometry.Point(1.0, 2), "POINT (1.0 2)"),
        (lambda: geometry.Point(1, None), "POINT EMPTY"),
        (lambda: geometry.Point(NAN, NAN), "POINT EMPTY"),
        (lambda: geometry.LineString([]), "LINESTRING EMPTY"),
        (lambda: geometry.LineString([(1, 2)]), "LINESTRING (1 2)"),
        (lambda: geometry.LineString([[1, 2], [3, 4]]), "LINESTRING (1 2, 3 4)"),
        (lambda: geometry.LineString(iter([(1, 2), (3, 4)])), "LINESTRING (1 2, 3 4)"),
        (lambda: geometry.LineString([(1, 2), (1, 2)]), "LINESTRING (1 2)"),
        (lambda: geometry.LineString([(NAN, NAN), (1, 2)]), "LINESTRING (1 2)"),
        (lambda: geometry.LinearRing(RING), "LINEARRING (0 0, 1 0, 1 1, 0 0)"),
        (lambda: geometry.Polygon(RING), "POLYGON ((0 0, 1 0, 1 1, 0 0))"),
        (lambda: geometry.Polygon([]), "POLYGON EMPTY"),
        (lambda: geometry.MultiPoint([(1, 2), [1, 2]]), "MULTIPOINT ((1 2), (1 2))"),
        (
            lambda: geometry.MultiPoint([(1, 2), [1, 2]], unique=True),
            "MULTIPOINT ((1 2))",
        ),
        (
            lambda: geometry.MultiLineString([RING, RING], unique=True),
            "MULTILINESTRING ((0 0, 1 0, 1 1))",
        ),
        (
            lambda: geometry.MultiPolygon([(RING,), (RING, [])]),
            "MULTIPOLYGON (((0 0, 1 0, 1 1, 0 0)),((0 0, 1 0, 1 1, 0 0)))",
        ),
        (
            lambda: factories.shape({"type": "Point", "coordinates": [1, 2]}),
            "POINT (1 2)",
        ),
        (
            lambda: factories.shape({"type": "Polygon", "coordinates": []}),
            "POLYGON EMPTY",
        ),
    ],
)
def test_accepted(build, expected) -> None:
    assert build().wkt == expected


@pytest.mark.parametrize(
    ("build", "error"),
    [
        (lambda: geometry.Point(), TypeError),  # type: ignore[call-overload]  # noqa: PLW0108
        (lambda: geometry.Point(1), TypeError),
        (lambda: geometry.Point(1, 2, 3, 4), TypeError),  # type: ignore[call-arg]
        (lambda: geometry.Point("1", "2").wkt, TypeError),
        (lambda: geometry.LineString([1, 2]), TypeError),
        (lambda: geometry.LineString(None), TypeError),
        (lambda: geometry.LineString([(1,)]), TypeError),
        (lambda: geometry.LineString([(1, 2, 3, 4)]), TypeError),
        (lambda: geometry.LineString([(1, 2), (1, 2, 3)]), DimensionError),
        (lambda: geometry.Polygon(None), TypeError),
        (lambda: geometry.MultiPoint([(1,)]), TypeError),
        (lambda: geometry.MultiPoint([1]), TypeError),
        (lambda: geometry.MultiPolygon([()]), IndexError),
        (lambda: geometry.MultiPolygon([(RING, [], "ignored")]), TypeError),
        (lambda: geometry.MultiPolygon([(RING, RING, RING)]), TypeError),
        (lambda: geometry.MultiPolygon([(RING, RING, RING)], unique=True), TypeError),
        (lambda: factories.shape({}), TypeError),
        (lambda: factories.shape({"type": "Point"}), KeyError),
        (lambda: factories.shape({"type": "Point", "coordinates": []}), TypeError),
        (
            lambda: factories.shape({"type": "MultiPolygon", "coordinates": [[]]}),
            IndexError,
        ),
        (
            lambda: factories.shape({"type": "Tin", "coordinates": []}),
            NotImplementedError,
        ),
        (lambda: factories.from_wkt("POINT (1)"), WKTParserError),
        (lambda: factories.from_wkt("POINT (a b)"), WKTParserError),
    ],
)
def test_rejected(build, error) -> None:
    with pytest.raises(error):
        build()


@pytest.mark.parametrize(
    ("number", "expected"),
    [("1", 1), ("1.0", 1), ("1.5", 1.5), ("1e3", 1000)],
)
def test_wkt_numbers(number, expected) -> None:
    point = factories.from_wkt(f"POINT ({number} 0)")

    assert point.x == expected
    assert type(point.x) is type(expected)
    assert not math.isnan(point.x)


def test_line_deduplicates_tuples_and_lists_alike() -> None:
    line = geometry.LineString([(1, 2), [1, 2], (3, 4)])

    assert line.wkt == "LINESTRING (1 2, 3 4)"


@pytest.mark.parametrize(
    ("build", "expected"),
    [
        (
            lambda: geometry.MultiLineString(
                [[[0, 0], [1, 1]], [(0, 0), (1, 1)]],
                unique=True,
            ),
            "MULTILINESTRING ((0 0, 1 1))",
        ),
    ],
)
def test_unique_compares_tuples_and_lists_alike(build, expected) -> None:
    assert build().wkt == expected


@pytest.mark.parametrize(
    ("build", "expected"),
    [
        (lambda: geometry.Point((1, 2)), "POINT (1 2)"),
        (lambda: geometry.Point([1, 2, 3]), "POINT Z (1 2 3)"),
        (lambda: geometry.Point(geometry.Point(1, 2)), "POINT (1 2)"),
    ],
)
def test_point_from_one_argument(build, expected) -> None:
    assert build().wkt == expected


@pytest.mark.parametrize(
    "build",
    [
        lambda: geometry.Point((1,)),
        lambda: geometry.Point((1, 2, 3, 4)),
        lambda: geometry.Point("12"),
        lambda: geometry.Point((1, 2), 3),
        lambda: geometry.Point((1, 2), z=3),
        lambda: factories.shape({"type": "Point", "coordinates": [[1, 2]]}),
    ],
)
def test_point_from_one_argument_rejected(build) -> None:
    with pytest.raises(TypeError):
        build().wkt  # noqa: B018


P, Q, R = geometry.Point(0, 0), geometry.Point(1, 0), geometry.Point(1, 1)


@pytest.mark.parametrize(
    ("build", "expected"),
    [
        (lambda: geometry.LineString([P, Q]), "LINESTRING (0 0, 1 0)"),
        (lambda: geometry.LineString([P, (0, 0), Q]), "LINESTRING (0 0, 1 0)"),
        (lambda: geometry.LinearRing([P, Q, R]), "LINEARRING (0 0, 1 0, 1 1, 0 0)"),
        (lambda: geometry.Polygon([P, Q, R]), "POLYGON ((0 0, 1 0, 1 1, 0 0))"),
        (lambda: geometry.MultiLineString([[P, Q]]), "MULTILINESTRING ((0 0, 1 0))"),
        (lambda: geometry.MultiPoint([P, Q]), "MULTIPOINT ((0 0), (1 0))"),
        (
            lambda: geometry.MultiPoint([P, (0, 0)], unique=True),
            "MULTIPOINT ((0 0))",
        ),
    ],
)
def test_points_as_coordinates(build, expected) -> None:
    assert build().wkt == expected


def test_empty_point_is_left_out_of_a_line() -> None:
    line = geometry.LineString([geometry.Point(NAN, NAN), P])

    assert line.wkt == "LINESTRING (0 0)"


SHELL = geometry.Polygon(RING)
HOLED = geometry.Polygon(
    [(0, 0), (9, 0), (9, 9)],
    [[(2, 1), (3, 1), (3, 2)]],
)


@pytest.mark.parametrize(
    ("build", "expected"),
    [
        (
            lambda: geometry.MultiPolygon([SHELL, HOLED]),
            (
                "MULTIPOLYGON (((0 0, 1 0, 1 1, 0 0)),"
                "((0 0, 9 0, 9 9, 0 0),(2 1, 3 1, 3 2, 2 1)))"
            ),
        ),
        (
            lambda: geometry.MultiPolygon([SHELL, ([*RING, RING[0]],)], unique=True),
            "MULTIPOLYGON (((0 0, 1 0, 1 1, 0 0)))",
        ),
        (lambda: geometry.MultiPolygon([geometry.Polygon([])]), "MULTIPOLYGON EMPTY"),
    ],
)
def test_multipolygon_from_polygons(build, expected) -> None:
    assert build().wkt == expected


@pytest.mark.parametrize(
    "coordinates",
    [lambda: iter((1, 2)), lambda: map(int, "12"), lambda: (c for c in (1, 2))],
)
def test_point_coordinates_from_an_iterator(coordinates) -> None:
    point = factories.shape({"type": "Point", "coordinates": coordinates()})

    assert point.wkt == "POINT (1 2)"
    assert geometry.MultiPoint([coordinates()]).wkt == "MULTIPOINT ((1 2))"


@pytest.mark.parametrize(
    "build",
    [
        lambda: geometry.LineString([[(1, 2)], [(3, 4)]]),
        lambda: geometry.LineString([[(1, 2)], (3, 4)]),
        lambda: geometry.Polygon([[(0, 0)], [(1, 0)], [(1, 1)]]),
        lambda: geometry.MultiPoint([((1, 2),)]),
        lambda: geometry.MultiLineString([[[(1, 2)], [(3, 4)]]]),
        lambda: geometry.Point.from_coordinates([[(1, 2)]]),
        lambda: factories.shape({"type": "MultiPoint", "coordinates": [[(1, 2)]]}),
        lambda: geometry.Point(((1, 2), (3, 4))),
        lambda: geometry.Point(("1", "2")),
        lambda: geometry.Point((1, None)),
    ],
)
def test_wrapped_or_invalid_values_are_rejected(build) -> None:
    with pytest.raises(TypeError):
        build()


def test_unique_polygons_from_points() -> None:
    polygons = geometry.MultiPolygon([([P, Q, R],), (RING,)], unique=True)

    assert polygons.wkt == "MULTIPOLYGON (((0 0, 1 0, 1 1, 0 0)))"


def test_unique_polygon_from_an_iterator_of_numbers_is_rejected() -> None:
    with pytest.raises(TypeError):
        geometry.MultiPolygon([[iter((1, 2))]], unique=True)


class EmptyForeignPoint:
    """An empty point of another library, which has no values to read."""

    geom_type = "Point"
    is_empty = True


def test_empty_point_of_another_library_is_empty() -> None:
    empty = EmptyForeignPoint()

    assert geometry.Point(empty).is_empty
    assert geometry.LineString([(1, 2), empty, (3, 4)]).wkt == "LINESTRING (1 2, 3 4)"
    assert geometry.MultiPoint([empty, (1, 2)]).wkt == "MULTIPOINT ((1 2))"


@pytest.mark.parametrize(
    "name",
    ["PointInputType", "LineInputType", "PolygonInputType"],
)
def test_input_types_resolve_in_annotations_of_callers(name) -> None:
    def function(value) -> None:
        """Take a value of an input type."""

    function.__annotations__["value"] = getattr(types, name)

    assert "value" in typing.get_type_hints(function)


@pytest.mark.parametrize(
    "polygons",
    [
        [geometry.Polygon(RING), (RING,)],
        [(RING,), geometry.Polygon(RING)],
        [(RING,), ([*RING, RING[0]],)],
        [(RING,), (RING, [])],
    ],
)
def test_unique_polygons_with_the_same_rings(polygons) -> None:
    unique = geometry.MultiPolygon(polygons, unique=True)

    assert unique.wkt == "MULTIPOLYGON (((0 0, 1 0, 1 1, 0 0)))"


@pytest.mark.parametrize(
    ("coordinates", "expected"),
    [
        ([geometry.Point(math.nan, math.nan), (1, 2, 3)], "LINESTRING Z (1 2 3)"),
        ([(0, 0), geometry.Point(math.nan, math.nan), (0, 0)], "LINESTRING (0 0)"),
    ],
)
def test_empty_points_do_not_count_in_a_line(coordinates, expected) -> None:
    assert geometry.LineString(coordinates).wkt == expected


class CustomPoint(geometry.Point):
    """A subclass of Point."""


class CustomPolygon(geometry.Polygon):
    """A subclass of Polygon."""


def test_subclasses_are_accepted_like_their_base_classes() -> None:
    points = [CustomPoint(*c) for c in RING]

    assert geometry.Point(CustomPoint(1, 2)).wkt == "POINT (1 2)"
    assert geometry.LineString(points).wkt == "LINESTRING (0 0, 1 0, 1 1)"
    assert geometry.MultiPoint(points, unique=True).wkt == (
        "MULTIPOINT ((0 0), (1 0), (1 1))"
    )
    assert geometry.MultiPolygon([CustomPolygon(RING)]).wkt == (
        "MULTIPOLYGON (((0 0, 1 0, 1 1, 0 0)))"
    )


def test_a_named_tuple_called_point_is_still_a_tuple() -> None:

    class Point(NamedTuple):
        x: float
        y: float

    assert geometry.LineString([Point(1, 2), Point(3, 4)]).wkt == (
        "LINESTRING (1 2, 3 4)"
    )


@pytest.mark.parametrize("coordinates", [[], [(1, 2), (3, 4)]])
def test_other_geometry_is_not_accepted_as_a_point(coordinates) -> None:
    """
    A geometry that is not a Point is rejected where a point is expected.

    In particular an empty LineString must not silently become an empty Point.
    """
    line = geometry.LineString(coordinates)

    with pytest.raises(TypeError):
        geometry.Point(line)


@pytest.mark.parametrize("value", [{1, 2}, {1: 0, 2: 0}, b"ab"])
def test_point_from_an_unordered_or_binary_value_is_rejected(value) -> None:
    """
    A single argument to Point must be a Point or a tuple or list of numbers.

    Otherwise a set, dict or bytes silently becomes a geometry with arbitrary
    coordinates (source: pygeoif/coordinates.py).
    """
    with pytest.raises(TypeError):
        geometry.Point(value)


class ForeignPointWithoutIsEmpty:
    """A point of another library, which does not say whether it is empty."""

    geom_type = "Point"
    has_z = False
    x = 1
    y = 2


def test_point_of_another_library_without_is_empty_is_kept_in_a_line() -> None:
    """
    Another library's point without is_empty is not empty, so a line keeps it.

    Source: pygeoif/coordinates.py (_is_geometry docstring).
    """
    line = geometry.LineString([ForeignPointWithoutIsEmpty(), (3, 4)])

    assert line.wkt == "LINESTRING (1 2, 3 4)"


def test_point_of_another_library_without_is_empty_is_read() -> None:
    """
    Another library's point without is_empty keeps its coordinates.

    It must not crash or become an empty point (source: pygeoif/coordinates.py).
    """
    point = geometry.Point(ForeignPointWithoutIsEmpty())

    assert point.wkt == "POINT (1 2)"


def test_three_dimensional_point_keeps_its_z_value() -> None:
    """A geometry built from a 3D Point must not silently lose its elevation."""
    point = geometry.Point(geometry.Point(1, 2, 3))

    assert point.wkt == "POINT Z (1 2 3)"


def test_rejected_point_is_named_in_the_error() -> None:
    """No business rule could be found for this behaviour."""
    with pytest.raises(TypeError, match="Expected a Point or two or three numbers"):
        geometry.Point("12")


def test_wrapped_point_rejection_message() -> None:
    """No business rule could be found for this behaviour."""
    with pytest.raises(TypeError, match=r"^A Point needs two or three coordinates$"):
        geometry.Point.from_coordinates([[(1, 2)]])


def test_z_with_single_point_argument_rejection_message() -> None:
    """No business rule could be found for this behaviour."""
    with pytest.raises(
        TypeError,
        match=r"^z can not be combined with a single point argument$",
    ):
        geometry.Point((1, 2), z=3)


def test_unique_lines_and_rings_given_as_iterators_keep_their_coordinates() -> None:
    lines = geometry.MultiLineString([iter(RING), iter(RING), iter(RING)], unique=True)
    polygons = geometry.MultiPolygon([(iter(RING),)], unique=True)
    hole = [(2, 1), (3, 1), (3, 2)]
    holed = geometry.MultiPolygon([(iter(RING), iter([iter(hole)]))], unique=True)

    assert lines.wkt == "MULTILINESTRING ((0 0, 1 0, 1 1))"
    assert polygons.wkt == "MULTIPOLYGON (((0 0, 1 0, 1 1, 0 0)))"
    assert holed.wkt == geometry.MultiPolygon([(RING, [hole])]).wkt


class _Ring:
    def __init__(self, coords: object) -> None:
        self.coords = coords


class _ForeignPolygon:
    geom_type = "Polygon"

    def __init__(self, exterior: _Ring, interiors: object) -> None:
        self.exterior = exterior
        self.interiors = interiors


class _SinglePass:
    """Can be read only once, but is not an Iterator."""

    def __init__(self, coords: list[tuple[int, int]]) -> None:
        self._points = iter(coords)

    def __iter__(self) -> typing.Iterator[tuple[int, int]]:
        return self._points


def test_foreign_polygon_with_one_shot_interiors_keeps_its_holes() -> None:
    """A foreign polygon with iterator interiors must keep them with unique=True."""
    hole = [(2, 1), (3, 1), (3, 2)]
    polygon = _ForeignPolygon(_Ring(tuple(RING)), iter([_Ring(tuple(hole))]))

    holed = geometry.MultiPolygon([polygon], unique=True)

    assert holed.wkt == geometry.MultiPolygon([(RING, [hole])]).wkt


def test_unique_copies_points_from_an_iterator_which_reuses_one_list() -> None:
    def points() -> typing.Iterator[list[int]]:
        point = [0, 0]
        for x, y in RING:
            point[0], point[1] = x, y
            yield point

    lines = geometry.MultiLineString([points()], unique=True)
    polygons = geometry.MultiPolygon([(points(), [points()])], unique=True)

    assert lines.wkt == "MULTILINESTRING ((0 0, 1 0, 1 1))"
    assert polygons.wkt == geometry.MultiPolygon([(RING, [RING])]).wkt


def test_foreign_polygon_with_single_pass_rings_keeps_its_holes() -> None:
    """A ring which can be read once need not be an Iterator."""
    polygon = _ForeignPolygon(
        _Ring(_SinglePass(RING)),
        [_Ring(_SinglePass(RING))],
    )

    polygons = geometry.MultiPolygon([polygon], unique=True)

    assert polygons.wkt == geometry.MultiPolygon([(RING, [RING])]).wkt


def test_unique_lines_accept_points_which_are_not_hashable() -> None:
    line = [array.array("d", point) for point in RING]

    lines = geometry.MultiLineString([line, line], unique=True)

    assert lines.wkt == geometry.MultiLineString([line]).wkt


@pytest.mark.parametrize("buffer", [[0.0, 0.0], array.array("d", [0, 0])])
def test_unique_copies_points_from_a_reused_buffer(buffer) -> None:
    # floats, as an array of doubles gives them back
    ring = [(float(x), float(y)) for x, y in RING]

    def points() -> typing.Iterator[typing.Any]:
        for x, y in ring:
            buffer[0], buffer[1] = x, y
            yield buffer

    multipoint = geometry.MultiPoint(points(), unique=True)
    lines = geometry.MultiLineString([points()], unique=True)

    assert multipoint.wkt == geometry.MultiPoint(ring).wkt
    assert lines.wkt == geometry.MultiLineString([ring]).wkt


def _multi_line_string(
    points: typing.Iterable[array.array],
) -> geometry.MultiLineString:
    return geometry.MultiLineString([points])


@pytest.mark.parametrize(
    "build",
    [geometry.LineString, _multi_line_string, geometry.Polygon],
)
def test_points_are_copied_from_a_reused_array(build) -> None:
    def points() -> typing.Iterator[array.array]:
        point = array.array("i", [0, 0])
        for x, y in RING:
            point[0], point[1] = x, y
            yield point

    assert build(points()).wkt == build(RING).wkt


def test_line_accepts_points_which_can_be_read_once() -> None:
    line = geometry.LineString([iter(point) for point in RING])

    assert line.wkt == "LINESTRING (0 0, 1 0, 1 1)"


@pytest.mark.parametrize(
    "lines",
    [
        [[(0, 0), (1, 1)], [(0, 0), (0, 0), (1, 1)]],
        [[(0, 0), (1, 1)], [(0, 0), (NAN, NAN), (1, 1)]],
        [[(0, 0), (1, 1)], [(0, 0), (None, None), (1, 1)]],
    ],
)
def test_unique_compares_lines_as_they_are_built(lines) -> None:
    unique = geometry.MultiLineString(lines, unique=True)

    assert unique.wkt == "MULTILINESTRING ((0 0, 1 1))"


def test_unique_ignores_empty_holes() -> None:
    unique = geometry.MultiPolygon([(RING,), (RING, [[]])], unique=True)

    assert len(unique.geoms) == 1


@pytest.mark.parametrize("unique", [False, True])
@pytest.mark.parametrize(
    "build",
    [
        partial(geometry.MultiPoint, [(None, None), (NAN, NAN)]),
        partial(geometry.MultiLineString, [[], [(None, None)]]),
        partial(geometry.MultiPolygon, [([],), ([], [RING])]),
    ],
)
def test_only_empty_members_make_an_empty_collection(build, unique) -> None:
    multi = build(unique=unique)

    assert len(multi.geoms) == 0
    assert multi.is_empty
    assert multi.has_z is None
    assert repr(multi) == f"{multi.geom_type}(())"


@pytest.mark.parametrize(
    "lines",
    [
        [[(0, 0), (1, 1)], [(0, 0), (0, 0), (1, 1)]],
        [[(0, 0), (0, 0), (1, 1)], [(0, 0), (1, 1)]],
        [[(0, 0), (1, 1)], [(0, 0), [0, 0], P, (1, 1)]],
        [[(0, 0), (1, 1)], [(0, 0), geometry.Point(NAN, NAN), (0, 0), (1, 1)]],
    ],
)
def test_unique_lines_ignore_consecutive_repeated_points(lines) -> None:
    unique = geometry.MultiLineString(lines, unique=True)

    assert unique.wkt == "MULTILINESTRING ((0 0, 1 1))"


def test_unique_lines_keep_non_consecutive_repeated_points() -> None:
    lines = geometry.MultiLineString(
        [[(0, 0), (1, 1)], [(0, 0), (1, 1), (0, 0)]],
        unique=True,
    )

    assert lines.wkt == "MULTILINESTRING ((0 0, 1 1),(0 0, 1 1, 0 0))"
