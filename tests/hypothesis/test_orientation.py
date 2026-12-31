"""Turns and ring directions have the sign which exact arithmetic gives."""

from decimal import Decimal
from decimal import FloatOperation
from decimal import localcontext
from fractions import Fraction
from itertools import pairwise

from hypothesis import given
from hypothesis import strategies as st

from pygeoif import factories
from pygeoif import geometry
from pygeoif.functions import convex_hull
from pygeoif.functions import ring_direction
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
    ring = geometry.LinearRing([*points, points[0]])
    area = _exact_area(list(ring.coords))

    assert ring.is_ccw is (area >= 0)
    for ccw, wrong in ((True, -1), (False, 1)):
        oriented = factories.get_oriented_ring(ring.coords, ccw)
        assert _sign(_exact_area(list(oriented))) != wrong


@given(st.lists(near_line(), min_size=3, max_size=3, unique=True))
def test_hull_of_a_near_line_is_exact(points) -> None:
    area = _exact_area([*points, points[0]])

    hull = convex_hull(points)

    assert len(hull) == (4 if area else 2)
    # closed, as a hull which is a line is only its two ends, and has no area
    assert _sign(_exact_area([*hull, hull[0]])) == bool(area)


@given(st.sampled_from([1e-200, 2.0**-600, 1.0]), st.floats())
def test_winding_of_a_tiny_ring_follows_sign(scale, sign) -> None:
    ring = geometry.LinearRing([(0, 0), (0, scale), (scale, 0)])

    assert not ring.is_ccw
    oriented = factories.orient(geometry.Polygon(ring.coords), sign)
    assert oriented.exterior.is_ccw is (not (sign < 0.0))


@given(st.sampled_from([1, -1]), st.sampled_from([1.0, 2.0**-200, 2.0**200]))
def test_hull_keeps_a_point_one_step_off_a_line(step, scale) -> None:
    off = (1.0 * scale, (1.0 + step * 2.0**-52) * scale)
    points = [(0.0, 0.0), off, (2.0 * scale, 2.0 * scale)]

    hull = convex_hull(points)

    assert len(hull) == 4
    assert _exact_area(list(hull)) > 0


@given(st.integers(150, 300), st.integers(1, 1000))
def test_direction_of_a_ring_of_huge_integers(exponent, step) -> None:
    size = 10**exponent
    ccw = geometry.LinearRing([(0, 0), (size, size), (size, size + step)])
    line = geometry.LinearRing([(0, 0), (size, size), (2 * size, 2 * size)])

    assert ccw.is_ccw
    assert line.is_ccw


@given(st.integers(309, 500))
def test_direction_of_a_ring_of_integers_no_float_can_hold(exponent) -> None:
    far = 10**exponent
    # a LinearRing can not be built from these
    ring = [(far, 0.0), (far + 1, 0.0), (far, 1.0), (far, 0.0)]

    assert factories.get_oriented_ring(ring, True) == ring


# ruff: disable[D105, D107, ANN204]
class Scalar:
    """A number which supports arithmetic but no conversion."""

    def __init__(self, value: float) -> None:
        self.value = value

    def __add__(self, other):
        return Scalar(self.value + getattr(other, "value", other))

    __radd__ = __add__

    def __sub__(self, other):
        return Scalar(self.value - getattr(other, "value", other))

    def __mul__(self, other):
        return Scalar(self.value * getattr(other, "value", other))

    def __truediv__(self, other):
        return self.value / other


# ruff: enable[D105, D107, ANN204]


@given(st.integers(1, 100))
def test_direction_of_a_ring_of_scalars_without_a_conversion(size) -> None:
    ring = [(0, 0), (size, 0), (0, size), (0, 0)]
    coords = [(Scalar(x), Scalar(y)) for x, y in ring]

    assert factories.get_oriented_ring(coords, True) == coords


@given(st.integers(1, 100))
def test_hull_of_collinear_decimals_respects_float_traps(step) -> None:
    points = [(Decimal(i * step), Decimal(0)) for i in range(3)]

    with localcontext() as context:
        context.traps[FloatOperation] = True
        hull = convex_hull(points)

    assert list(hull) == [points[0], points[2]]


@given(st.sampled_from([float("nan"), float("inf"), -float("inf")]))
def test_hull_of_a_shared_axis_keeps_what_is_not_finite(value) -> None:
    points = [(1.0, 0.0), (1.0, value), (1.0, 5.0)]

    hull = convex_hull(points)

    assert len(hull) == 5


def test_centroid_of_a_thin_ring() -> None:
    ring = geometry.LinearRing(
        [
            (0.0, 0.0),
            (2.793594051416395, 7.645750027932728),
            (18.437193052442264, 50.46050596515268),
        ],
    )

    assert ring.centroid is not None


@given(st.sampled_from([0.0, 1.0, 2.0**600]), st.permutations([0.0, 1.0, 2.0]))
def test_hull_of_floats_on_a_shared_axis(shared, others) -> None:
    for points in ([(shared, v) for v in others], [(v, shared) for v in others]):
        assert len(convex_hull(points)) == 2


@given(st.integers(200, 400))
def test_direction_of_a_tiny_ring_of_fractions(exponent) -> None:
    size = Fraction(1, 10**exponent)
    clockwise = [(0, 0), (0, size), (size, 0), (0, 0)]

    assert factories.get_oriented_ring(clockwise, True) == clockwise[::-1]


@given(st.sampled_from([0.0, 1.0]), st.permutations([0, 1, 2]))
def test_hull_of_mixed_numbers_on_a_shared_axis(shared, others) -> None:
    assert len(convex_hull([(v, shared) for v in others])) == 2


@given(st.integers(53, 80))
def test_direction_of_a_ring_of_integers_a_float_would_round(exponent) -> None:
    far = 2**exponent
    clockwise = [(far, 0.0), (far, 1.0), (far + 1, 0.0), (far, 0.0)]

    assert factories.get_oriented_ring(clockwise, True) == clockwise[::-1]


@given(st.sampled_from([float("inf"), -float("inf")]))
def test_direction_of_an_infinite_ring_is_that_of_the_rounded_area(value) -> None:
    ring = [(0.0, 0.0), (value, 0.0), (0.0, 1.0), (0.0, 0.0)]

    assert repr(ring_direction(ring)) == repr(signed_area(ring))
