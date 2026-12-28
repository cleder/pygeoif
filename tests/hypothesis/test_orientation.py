"""Turns and ring directions have the sign which exact arithmetic gives."""

from fractions import Fraction
from itertools import pairwise

from hypothesis import given
from hypothesis import strategies as st

from pygeoif import factories
from pygeoif import geometry
from pygeoif.functions import convex_hull
from pygeoif.functions import signed_area


# points on a line, some of them moved off it by the smallest step, so that
# turns are zero or almost zero; the scales include under and overflow
@st.composite
def near_line(draw: st.DrawFn) -> tuple[float, float]:
    """Return a point on or next to a line, at one of several scales."""
    t = draw(st.integers(-4, 4))
    slope = draw(st.sampled_from([0, 1, -1, 3, 0.1]))
    offset = draw(st.sampled_from([0.0, 13.001, 2.0**30]))
    nudge = draw(st.integers(-1, 1)) * 2.0**-40
    scale = draw(st.sampled_from([1.0, 0.001, 2.0**-600, 2.0**-520, 2.0**600]))
    return (offset + t) * scale, (offset + t * slope + nudge) * scale


def _sign(value: float | Fraction) -> int:
    return (value > 0) - (value < 0)


def _exact_area(ring: list[tuple[float, float]]) -> Fraction:
    points = [(Fraction(x), Fraction(y)) for x, y in ring]
    return sum(
        (x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in pairwise(points)),
        Fraction(),
    )


@given(st.lists(near_line(), min_size=3, max_size=6))
def test_ring_direction_is_exact(points) -> None:
    ring = [*points, points[0]]

    assert _sign(signed_area(ring)) == _sign(_exact_area(ring))


@given(st.lists(near_line(), min_size=3, max_size=3, unique=True))
def test_hull_of_a_near_line_is_exact(points) -> None:
    area = _exact_area([*points, points[0]])

    hull = convex_hull(points)

    assert len(hull) == (4 if area else 2)
    if area:
        assert _exact_area(list(hull)) > 0


@given(st.sampled_from([1e-200, 2.0**-600, 1.0]))
def test_tiny_clockwise_ring_is_not_ccw(scale) -> None:
    ring = geometry.LinearRing([(0, 0), (0, scale), (scale, 0)])

    assert not ring.is_ccw
    assert factories.orient(geometry.Polygon(ring.coords)).exterior.is_ccw


@given(st.sampled_from([1, -1]))
def test_area_too_large_for_a_float_keeps_its_sign(sign) -> None:
    ring = [(0.0, 0.0), (sign * 1e200, 0.0), (0.0, 1e200), (0.0, 0.0)]

    assert signed_area(ring) == sign * float("inf")


@given(st.sampled_from([1, -1]), st.sampled_from([1.0, 2.0**-200, 2.0**200]))
def test_hull_keeps_a_point_one_step_off_a_line(step, scale) -> None:
    off = (1.0 * scale, (1.0 + step * 2.0**-52) * scale)
    points = [(0.0, 0.0), off, (2.0 * scale, 2.0 * scale)]

    hull = convex_hull(points)

    assert len(hull) == 4
    assert _exact_area(list(hull)) > 0
