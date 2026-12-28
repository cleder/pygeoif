"""Test geometric functions."""

import itertools
import math
import random
from collections.abc import Sequence
from decimal import Decimal
from fractions import Fraction
from typing import NoReturn

import pytest

from pygeoif.functions import centroid
from pygeoif.functions import compare_coordinates
from pygeoif.functions import compare_geo_interface
from pygeoif.functions import convex_hull
from pygeoif.functions import dedupe
from pygeoif.functions import move_coordinate
from pygeoif.functions import signed_area


def circle_ish(x, y, r, steps):
    pts = []
    steps = max(steps, 3)
    for step in range(steps):
        phi = 2 * math.pi * step / steps
        pts.append((r * math.cos(phi) + x, r * math.sin(phi) + y))
    pts.append((x + r, y))
    return pts


def star_ish(x, y, r, steps):
    pts = []
    steps = max(steps, 3)
    for step in range(steps):
        phi = 2 * math.pi * step / steps
        pts.append(
            (random.randrange(1, r + 1) * math.cos(phi) + x, r * math.sin(phi) + y),
        )
    pts.append((x + r, y))
    return pts


def spiral_ish(x, y, r, steps):
    pts = []
    for step in range(1, steps):
        phi = math.pi * step / steps
        pts.append((step * r * math.cos(phi) + x, step * r * math.sin(phi) + y))
    pts.append((x + r, y))
    return pts


def crescent_ish(x, y, r, steps):
    pts = []
    for step in range(1, steps):
        phi = math.pi * step / steps
        pts.append((step * r * 2 * math.cos(phi) + x, step * r * math.sin(phi) + y))
    for step in range(steps, 0, -1):
        phi = math.pi * step / steps
        pts.append((step * r * math.cos(phi) + x, step * r * math.sin(phi) + y))
    pts.append(pts[0])
    return pts


def test_signed_area() -> None:
    a0 = [(0, 0), (0, 2), (2, 2), (2, 0), (0, 0)]
    a1 = [(0, 0, 1), (0, 2, 2), (2, 2, 3), (2, 0, 4), (0, 0, 1)]
    assert signed_area(a0) == signed_area(a1) == -4
    assert centroid(a0)[1] == centroid(a1)[1] == -4


def test_signed_area2() -> None:
    a0 = [(0, 0), (0, 1), (1, 1), (0, 0)]
    assert centroid(a0)[1] == signed_area(a0)


def test_centroid_line() -> None:
    a0 = [(0, 0), (1, 1), (0, 0)]
    assert centroid(a0) == ((math.nan, math.nan), 0)


def test_centroid_single_point() -> None:
    """A one-vertex line gives the caller a NaN centroid and zero area, not a crash."""
    assert centroid([(1, 2)]) == ((math.nan, math.nan), 0)


def test_centroid_far_from_origin_on_one_axis() -> None:
    """
    Rings with a large false easting or northing keep an accurate centroid.

    Otherwise users of projected coordinate systems get silently wrong centres
    (see docs/HISTORY.md).
    """
    x = 100_000_000.1
    ring = [(x, 0.0), (x + 1, 0.0), (x + 1, 1.0), (x, 1.0), (x, 0.0)]

    assert centroid(ring) == ((x + 0.5, 0.5), 1.0)


def test_signed_area_0_3d() -> None:
    assert signed_area(((0.0, 0.0, 0.0), (0.0, 0.0, 0.0))) == 0.0


def test_signed_area_0_2d() -> None:
    assert signed_area(((0.0, 0.0), (0.0, 0.0), (0.0, 0.0))) == 0.0


def test_signed_area_circle_ish() -> None:
    for i in range(100):
        x = random.randrange(20)
        y = random.randrange(20)
        r = random.randrange(1, 20 + i)
        pts = []
        steps = random.randrange(3, 30 + i)
        pts = circle_ish(x, y, r, steps)

        center1, area1 = centroid(pts)
        center2, area2 = centroid(list(reversed(pts)))

        # both area computations should be approximately equal
        assert math.isclose(area1, signed_area(pts))
        assert math.isclose(area2, signed_area(list(reversed(pts))))
        assert center1, area1 == (center2, area2)
        assert math.isclose(center1[0], x, abs_tol=0.000_000_1)
        assert math.isclose(center1[1], y, abs_tol=0.000_000_1)
        # we are computing an approximation of math.pi
        if steps > 12:
            assert 3.0 * r**2 < area1 < 3.2 * r**2
        if steps > 30:
            assert 3.1 * r**2 < area1 < 3.2 * r**2


def test_centroid_empty() -> None:
    center, area = centroid([])

    assert math.isnan(center[0])
    assert math.isnan(center[1])
    assert area == 0


def test_centroid_empty_sequence_with_ambiguous_truthiness() -> None:
    class EmptySequence(Sequence[tuple[float, float]]):
        def __getitem__(self, index: object) -> NoReturn:
            raise IndexError(index)  # pragma: no cover

        def __len__(self) -> int:
            return 0

        def __bool__(self) -> bool:
            raise AssertionError  # pragma: no cover

    center, area = centroid(EmptySequence())

    assert math.isnan(center[0])
    assert math.isnan(center[1])
    assert area == 0


def test_signed_area_crescent_ish() -> None:
    for i in range(100):
        x = random.randrange(20) - i
        y = random.randrange(20 + i)
        r = random.randrange(1, 20)
        pts = []
        steps = random.randrange(4, 20)
        pts = crescent_ish(x, y, r, steps)

        center1, area1 = centroid(pts)
        center2, area2 = centroid(list(reversed(pts)))

        assert math.isclose(area1, signed_area(pts))
        assert math.isclose(area2, signed_area(list(reversed(pts))))
        assert center1, area1 == (center2, area2)


def test_empty_hull() -> None:
    assert convex_hull([]) == []


def test_hull_excludes_interior_points_when_products_overflow() -> None:
    a, b, c = (0.0, 0.0), (4e200, 0.0), (2e200, 4e200)
    points = [a, b, c, (2e200, 1e200), (1e200, 5e199)]

    assert convex_hull(points) == (a, b, c, a)


@pytest.mark.parametrize("scale", [1.0, 1e200, 10**400])
def test_hull_of_collinear_points_at_different_scales(scale: float) -> None:
    a, b, c = (0, 0), (scale, scale), (2 * scale, 2 * scale)

    assert convex_hull([a, b, c]) == [a, c]


def test_hull_with_non_binary_denominator() -> None:
    a, b, c = (0.0, 0.0), (Fraction(1, 3), 1.0), (0.328125, 1.0)

    assert convex_hull([a, b, c]) == (a, b, c, a)


def test_hull_of_horizontal_points() -> None:
    assert convex_hull([(0.0, 1.0), (1.0, 1.0), (2.0, 1.0)]) == [(0, 1), (2, 1)]


def test_hull_when_coordinate_difference_overflows() -> None:
    a, b, c = (-1e308, 0.0), (9e307, 1.0), (1e308, 1.0)

    assert convex_hull([a, b, c]) == (a, c, b, a)


@pytest.mark.parametrize("step", [10**200, 10**400])
def test_hull_with_large_integer_coordinates_and_float_heights(step: int) -> None:
    start = 10**400
    a, b, c = (start, 0.0), (start + step, 1e200), (start + 2 * step, 0.0)

    assert convex_hull([a, b, c]) == (a, c, b, a)


@pytest.mark.parametrize("n", [2**57, -(2**57)])
def test_hull_when_mixed_subtraction_loses_a_difference(n: int) -> None:
    """Converting n - 2 to float before subtraction hides a turn."""
    interior = (n, float(n))
    a, b, c = (n - 15, n + 9), (n + 1, n - 2), (n + 13, n - 4)

    assert convex_hull([interior, a, b, c]) == (a, b, c, a)


def test_hull_when_rounded_products_are_equal() -> None:
    """The products n**2 and (n-1)*(n+1) differ by one."""
    n = 2.0**27
    a, b, c = (0.0, 0.0), (n, n - 1), (2 * n + 1, 2 * n - 1)

    assert convex_hull([a, b, c]) == (a, b, c, a)


def test_hull_when_rounding_reverses_the_turn() -> None:
    a = (-8.654397772862558e16, -8.654397772862557e16)
    b = (-5894667662849737.0, -5894667662849733.0)
    c = (8.382801452281154e16, 8.382801452281154e16)

    assert convex_hull([a, b, c]) == (a, b, c, a)


def test_hull_when_products_underflow_to_zero() -> None:
    a, b, c = (0.0, 0.0), (1e-200, 0.0), (0.0, 1e-200)

    assert convex_hull([a, b, c]) == (a, b, c, a)


def test_hull_when_products_round_to_the_same_subnormal() -> None:
    scale = 2.0**-538
    a, b, c = (0.0, 0.0), (2 * scale, scale), (5 * scale, 3 * scale)

    assert convex_hull([a, b, c]) == (a, b, c, a)


def test_hull_with_an_infinite_coordinate() -> None:
    """Keep the original behaviour for non-finite inputs."""
    for infinity in (math.inf, Decimal("Infinity")):
        a, b, c = (0, 0), (1, 1), (2, infinity)
        assert convex_hull([a, b, c]) == (a, b, c, a)


def test_point() -> None:
    pts = [(0, 0)]

    hull = convex_hull(pts)

    assert hull == [(0, 0)]


def test_line() -> None:
    pts = [(0, 0), (1, 1)]

    hull = convex_hull(pts)

    assert hull == [(0, 0), (1, 1)]


def test_line_minimal() -> None:
    pts = [(0, 0), (1, 1), (1, 0)]

    hull = convex_hull(pts)

    assert hull == ((0, 0), (1, 0), (1, 1), (0, 0))


def test_line2() -> None:
    pts = ((x, x) for x in range(5))

    hull = convex_hull(pts)

    assert hull == [(0, 0), (4, 4)]


def test_line3() -> None:
    pts = ((x, x) for x in range(3))

    hull = convex_hull(pts)

    assert hull == [(0, 0), (2, 2)]


def test_square() -> None:
    pts = list(itertools.product(range(100), range(100)))
    hull = convex_hull(pts)
    assert hull == ((0, 0), (99, 0), (99, 99), (0, 99), (0, 0))


def test_triangle() -> None:
    pts = []
    for x in range(100):
        pts.extend((x, y) for y in range(x + 1))
    hull = convex_hull(pts)
    assert hull == ((0, 0), (99, 0), (99, 99), (0, 0))


def test_trapezoid() -> None:
    pts = []
    for x in range(100):
        pts.extend((x, y) for y in range(-x - 1, x + 1))
    hull = convex_hull(pts)
    assert hull == ((0, -1), (99, -100), (99, 99), (0, 0), (0, -1))


def test_circles() -> None:
    for _ in range(10):
        x = random.randrange(20)
        y = random.randrange(20)
        r = random.randrange(1, 20)
        steps = random.randrange(4, 20)
        pts = circle_ish(x, y, r, steps)

        hull = convex_hull(pts)

        assert set(hull) == set(pts)
        assert len(hull) == len(pts)


def test_spiral() -> None:
    for _ in range(10):
        x = random.randrange(20)
        y = random.randrange(20)
        pts = []
        steps = random.randrange(4, 20)
        spiral_ish(x, y, 1, steps)

        hull = convex_hull(pts)

        assert set(hull) == set(pts)
        assert len(hull) == len(pts)


def test_crescent() -> None:
    for _ in range(10):
        x = random.randrange(20)
        y = random.randrange(20)
        pts = []
        steps = random.randrange(4, 20)
        crescent_ish(x, y, 1, steps)

        hull = convex_hull(pts)
        assert len(hull) == len(pts) / 2


def test_star() -> None:
    for _ in range(10):
        x = random.randrange(20)
        y = random.randrange(20)
        pts = []
        steps = random.randrange(4, 20)
        star_ish(x, y, 1, steps)

        hull = convex_hull(pts)

        assert set(hull).issubset(set(pts))
        assert len(hull) <= len(pts)


def test_random() -> None:
    """The convex hull of an exiting hull must be the same as the hull itself."""
    for i in range(100):
        pts = (
            (random.randrange(-x, x + 1), random.randrange(-x, x + 1))
            for x in range(i + 1)
        )
        hull = convex_hull(pts)

        assert convex_hull(hull) == hull
        if len(hull) > 3:
            _, area = centroid(tuple(hull))
            assert math.isclose(area, signed_area(hull))


def test_dedupe_point() -> None:
    assert dedupe(((1, 2, 3),) * 10) == ((1, 2, 3),)


def test_dedupe_line() -> None:
    assert dedupe(((1, 2, 3), (4, 5, 6)) * 3) == (
        (1, 2, 3),
        (4, 5, 6),
        (1, 2, 3),
        (4, 5, 6),
        (1, 2, 3),
        (4, 5, 6),
    )


def test_dedupe_line2() -> None:
    assert dedupe(((1, 2, 3),) * 2 + ((4, 5, 6),) * 3) == ((1, 2, 3), (4, 5, 6))


@pytest.mark.parametrize(
    ("numbers", "expected"),
    [
        ((0, 0), True),
        ((0, 1), False),
        ((1, 0), False),
        ((1, 1), True),
        ((0.3, 0.2 + 0.1), True),
        ((1, "1"), False),
        (("10", 10), False),
        ((None, 1), False),
        ((1, None), False),
        ((None, None), False),
        ((1, 1.0), True),
        ((1.0, 1), True),
        ((math.inf, math.inf), True),
        ((-math.inf, -math.inf), True),
        ((math.inf, -math.inf), False),
        ((math.nan, math.nan), False),
    ],
)
def test_compare_numbers(numbers: tuple[float, float], expected: bool) -> None:
    """Compare numbers for equality."""
    assert compare_coordinates(*numbers) is expected


@pytest.mark.parametrize(
    ("points", "expected"),
    [
        (((1, 2), [1, 2]), True),
        (((1, 2), [1, 3]), False),
        (((1, 2), [2, 2]), False),
        (((1, 2, 0), (1, 2)), False),
        (((1, 2), (1, 2, 0)), False),
        (((1, 2, 0), [1, 2, 0]), True),
        (((1, 2, 0), [1, 2, 1]), False),
        (((1, 2, 0), [1, 3, 0]), False),
        (((1, 2, 0), [2, 2, 0]), False),
        (((0.3, 0.3), (0.1 + 0.2, 0.1 + 0.2)), True),
        (((0.3, 0.3), ("0.3", "0.3")), False),
    ],
)
def test_compare_points(points, expected: bool) -> None:
    """Compare a single set of coordinates."""
    assert compare_coordinates(*points) is expected


@pytest.mark.parametrize(
    ("lines", "expected"),
    [
        ((((1, 2), (3, 4)), ((1, 2), (3, 4))), True),
        ((((1, 2), (3, 4)), [[1, 2], [3, 4]]), True),
        ((((1, 2), (3, 4)), ((1, 2), (3, 5))), False),
        ((((1, 2), (3, (3, 5))), ((1, 2), (3, (3, 5)))), True),
        ((((1, 2), (3, 4)), ((1, 2), (3, 4), (3, 4))), False),
    ],
)
def test_compare_lines(lines, expected: bool) -> None:
    """Compare a sequence of coordinates."""
    assert compare_coordinates(*lines) is expected


@pytest.mark.parametrize(
    ("polygons", "expected"),
    [
        (
            (
                (((1, 2), (3, 4)), ((5, 6), (7, 8))),
                (((1, 2), (3, 4)), ((5, 6), (7, 8))),
            ),
            True,
        ),
        (
            (
                (((1, 2), (3, 4)), ((5, 6), (7, 8))),
                (((1, 2), (3, 4)), ((5, 6), (7, 8)), ((5, 6), (7, 8))),
            ),
            False,
        ),
        (
            (
                (((1, 2), (3, 4)), ((5, 6), (7, 8))),
                (((1, 2), (3, 4)), (((5, 6), (7, 8)), ((5, 6), (7, 8)))),
            ),
            False,
        ),
        (
            (
                [[[1, 2], [3, 4]], ([[5, 6], (7, 8)], ([5, 6], [7, 8]))],
                (((1, 2), (3, 4)), (((5, 6), (7, 8)), ((5, 6), (7, 8)))),
            ),
            True,
        ),
    ],
)
def test_compare_polygons(polygons, expected: bool) -> None:
    """Compare nested sequences of coordinates."""
    assert compare_coordinates(*polygons) is expected


def test_compare_eq_geo_interface() -> None:
    geo_if = {
        "geometries": (
            {
                "geometries": (
                    {
                        "geometries": (
                            {
                                "bbox": (0, 0, 0, 0),
                                "coordinates": (0, 0),
                                "type": "Point",
                            },
                            {
                                "bbox": (0, 0, 2, 2),
                                "coordinates": ((0, 0), (1, 1), (1, 2), (2, 2)),
                                "type": "MultiPoint",
                            },
                        ),
                        "type": "GeometryCollection",
                    },
                    {
                        "bbox": (0, 0, 3, 1),
                        "coordinates": ((0, 0), (3, 1)),
                        "type": "LineString",
                    },
                ),
                "type": "GeometryCollection",
            },
            {"coordinates": (((0, 0), (1, 1), (1, 0), (0, 0)),), "type": "Polygon"},
            {
                "bbox": (0, 0, 2, 2),
                "coordinates": (
                    ((0, 0), (0, 2), (2, 2), (2, 0), (0, 0)),
                    ((1, 0), (0.5, 0.5), (1, 1), (1.5, 0.5), (1, 0)),
                ),
                "type": "Polygon",
            },
            {"coordinates": (0, 0), "type": "Point"},
            {"bbox": (-1, -1, -1, -1), "coordinates": (-1, -1), "type": "Point"},
            {"coordinates": ((0, 0), (1, 1), (1, 0), (0, 0)), "type": "LinearRing"},
            {
                "bbox": (0, 0, 1, 1),
                "coordinates": ((0, 0), (1, 1)),
                "type": "LineString",
            },
        ),
        "type": "GeometryCollection",
    }

    assert compare_geo_interface(geo_if, geo_if) is True


def test_compare_neq_geo_interface() -> None:
    geo_if1 = {
        "type": "Point",
        "bbox": (0, 1, 0, 1),
        "coordinates": (0.0, 1.0, 2.0),
    }
    geo_if2 = {
        "coordinates": (0.0, 1.0, 3.0),
    }

    assert compare_geo_interface(geo_if1, geo_if2) is False


def test_compare_neq_empty_geo_interface() -> None:
    geo_if = {
        "type": "Point",
        "bbox": (0, 1, 0, 1),
        "coordinates": (0.0, 1.0, 2.0),
    }

    assert compare_geo_interface(geo_if, {}) is False


def test_compare_coordinates_decimal() -> None:
    assert compare_coordinates((Decimal(1), Decimal(2)), (Decimal(1), Decimal(2)))
    assert not compare_coordinates((Decimal(1),), (Decimal(2),))
    assert not compare_coordinates((1, 2), 1)


def test_compare_geo_interface_extra_empty_point() -> None:
    empty = {"type": "Point", "coordinates": ()}
    first = {"type": "GeometryCollection", "geometries": ()}
    second = {"type": "GeometryCollection", "geometries": (empty,)}

    assert not compare_geo_interface(first, second)


@pytest.mark.parametrize("geom_type", ["Point", "GeometryCollection"])
def test_compare_geo_interface_missing_members(geom_type: str) -> None:
    assert not compare_geo_interface({"type": geom_type}, {"type": geom_type})


def test_move_coordinate_adds_vector() -> None:
    """
    Geometries are moved in the direction of the vector, not the opposite way.

    See the move_coordinate docstring in pygeoif/functions.py.
    """
    assert move_coordinate((1, 2), (3, 4)) == (4, 6)


def test_move_coordinate_takes_the_dimensions_of_the_vector() -> None:
    """A 2D coordinate moved by a 3D vector gets its z value from the vector."""
    assert move_coordinate((1, 2), (10, 20, 30)) == (11, 22, 30)


def test_signed_area_three_vertices() -> None:
    """No business rule could be found for this behaviour."""
    assert signed_area([(0, 0), (1, 0), (0, 1)]) == 0.5


def test_compare_geo_interface_longer_collection_is_not_equal() -> None:
    """An extra member must make collections differ, whatever it looks like."""
    point = {"type": "Point", "coordinates": (0, 0)}
    shorter = {"type": "GeometryCollection", "geometries": (point,)}
    longer = {
        "type": "GeometryCollection",
        "geometries": (point, {"type": None, "coordinates": ()}),
    }

    assert not compare_geo_interface(longer, shorter)
    assert not compare_geo_interface(shorter, longer)


def test_signed_area_infinite_second_vertex() -> None:
    """No business rule could be found for this behaviour."""
    assert signed_area([(0, 0), (0, math.inf), (-1, 0), (1, 0)]) == math.inf


@pytest.mark.parametrize("value", [10**400, Decimal("sNaN")])
def test_compare_coordinates_unconvertible_value_is_not_equal(value) -> None:
    """A value which cannot become a float must not make a comparison raise."""
    assert not compare_coordinates((1, 2), (1, value))


def test_hull_with_overflowing_coordinates_is_closed() -> None:
    """No business rule could be found for this behaviour."""
    pts = [(0, 0), (1e200, 2e200), (3e200, 3e200)]

    hull = convex_hull(pts)

    assert hull[0] == hull[-1]
