"""Test that centroid and signed area stay precise far from the origin."""

import itertools
import math
from collections.abc import Callable
from fractions import Fraction

from hypothesis import example
from hypothesis import given
from hypothesis import strategies as st

from pygeoif.functions import centroid
from pygeoif.functions import signed_area
from tests.test_functions import circle_ish

Ring = list[tuple[float, float]]


def exact_centroid_and_area(coords: Ring) -> tuple[Fraction, Fraction, Fraction]:
    """
    Centroid and area of a ring in exact rational arithmetic.

    Independent oracle for the floating point implementation: the vertices are
    the same but no rounding takes place anywhere in the computation.
    """
    points = [(Fraction(coord[0]), Fraction(coord[1])) for coord in coords]
    double_area = Fraction(0)
    acc_x = Fraction(0)
    acc_y = Fraction(0)
    for (x0, y0), (x1, y1) in zip(points, points[1:] + points[:1], strict=True):
        cross = x0 * y1 - x1 * y0
        double_area += cross
        acc_x += (x0 + x1) * cross
        acc_y += (y0 + y1) * cross
    return acc_x / (3 * double_area), acc_y / (3 * double_area), double_area / 2


def offset_ring(ring: Ring, offset: float) -> Ring:
    return [(x + offset, y + offset) for x, y in ring]


def ulp_tolerance(ring: Ring, ulps: int = 32) -> float:
    return ulps * math.ulp(max(abs(value) for point in ring for value in point))


SQUARE = [(0.0, 0.0), (10.0, 0.0), (10.0, 10.0), (0.0, 10.0), (0.0, 0.0)]
TRIANGLE = [(0.0, 0.0), (10.0, 0.0), (0.0, 10.0), (0.0, 0.0)]
L_SHAPE = [
    (0.0, 0.0),
    (10.0, 0.0),
    (10.0, 5.0),
    (5.0, 5.0),
    (5.0, 10.0),
    (0.0, 10.0),
    (0.0, 0.0),
]
# a 10 m long, 1 mm thick wall
WALL = [(0.0, 0.0), (10.0, 0.0), (10.0, 0.001), (0.0, 0.001), (0.0, 0.0)]
RINGS = (SQUARE, TRIANGLE, L_SHAPE, WALL)
# 1e12 is the last decade where the 1 mm thick wall is still representable
OFFSETS = [10.0**exponent for exponent in range(13)]


def translated_rings(
    rings: tuple[Ring, ...] = RINGS,
) -> st.SearchStrategy[tuple[Ring, float]]:
    """Pair one of the rings with the offset it is to be moved by."""
    return st.tuples(st.sampled_from(rings), st.sampled_from(OFFSETS))


def every_case(
    rings: tuple[Ring, ...] = RINGS,
) -> Callable[[Callable[..., None]], Callable[..., None]]:
    """Run each ring at each offset in every Hypothesis profile."""

    def apply(test: Callable[..., None]) -> Callable[..., None]:
        for case in itertools.product(rings, OFFSETS):
            test = example(case)(test)
        return test

    return apply


@every_case()
@given(translated_rings())
def test_centroid_far_from_the_origin(case: tuple[Ring, float]) -> None:
    moved = offset_ring(*case)

    center, area = centroid(moved)
    expected_x, expected_y, expected_area = exact_centroid_and_area(moved)

    tolerance = ulp_tolerance(moved)
    assert abs(center[0] - float(expected_x)) <= tolerance
    assert abs(center[1] - float(expected_y)) <= tolerance
    assert math.isclose(area, float(expected_area))


@every_case()
@given(translated_rings())
def test_centroid_is_translation_invariant(case: tuple[Ring, float]) -> None:
    ring, offset = case
    moved = offset_ring(ring, offset)

    base, _ = centroid(ring)
    center, _ = centroid(moved)

    tolerance = ulp_tolerance(moved)
    assert abs(center[0] - (base[0] + offset)) <= tolerance
    assert abs(center[1] - (base[1] + offset)) <= tolerance


@every_case()
@given(translated_rings())
def test_centroid_area_agrees_with_signed_area_far_from_the_origin(
    case: tuple[Ring, float],
) -> None:
    moved = offset_ring(*case)

    assert math.isclose(centroid(moved)[1], signed_area(moved))


@every_case((*RINGS, circle_ish(0, 0, 10, 24)))
@given(translated_rings((*RINGS, circle_ish(0, 0, 10, 24))))
def test_signed_area_far_from_the_origin(case: tuple[Ring, float]) -> None:
    moved = offset_ring(*case)

    *_, expected_area = exact_centroid_and_area(moved)

    assert math.isclose(signed_area(moved), float(expected_area), rel_tol=1e-15)
