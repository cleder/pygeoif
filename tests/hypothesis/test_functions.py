"""Hypothesis test cases for the `pygeoif.functions` module."""

# This test code was written by the `hypothesis.extra.ghostwriter` module
# and is provided under the Creative Commons Zero public domain dedication.

import math
import numbers
from decimal import Decimal
from decimal import Inexact
from decimal import InvalidOperation
from decimal import Rounded
from decimal import localcontext
from fractions import Fraction
from typing import NamedTuple
from typing import cast

import more_itertools
import pytest
from hypothesis import example
from hypothesis import given
from hypothesis import strategies as st

import pygeoif.functions
import pygeoif.types
from pygeoif.functions import convex_hull


@given(
    coords=st.one_of(
        st.lists(
            st.tuples(
                st.floats(
                    allow_subnormal=False,
                ),
                st.floats(allow_subnormal=False),
            ),
        ),
        st.lists(
            st.tuples(
                st.floats(allow_subnormal=False),
                st.floats(allow_subnormal=False),
                st.floats(allow_subnormal=False),
            ),
        ),
    ),
)
def test_fuzz_centroid(
    coords: pygeoif.types.LineType,
) -> None:
    center, area = pygeoif.functions.centroid(coords=coords)
    if area == 0 or math.isnan(area):
        assert math.isnan(center[0])
        assert math.isnan(center[1])
    else:  # pragma: no cover
        assert isinstance(center[0], float)
        assert isinstance(center[1], float)
        assert len(center) == 2


@given(
    vertices=st.integers(min_value=3, max_value=24),
    radius=st.floats(min_value=1.0, max_value=1_000.0),
    center=st.tuples(
        st.floats(min_value=-100.0, max_value=100.0),
        st.floats(min_value=-100.0, max_value=100.0),
    ),
    offset=st.sampled_from([0.0, 1e3, 1e5, 1e7, 1e9, 1e10]),
)
def test_centroid_of_a_regular_polygon_is_its_center(
    vertices: int,
    radius: float,
    center: tuple[float, float],
    offset: float,
) -> None:
    """
    The centroid of a regular polygon is its center by symmetry.

    A closed form expectation that does not share any arithmetic with the
    implementation, so unlike a shape-only assertion it detects a centroid
    that has silently lost its significant digits.
    """
    expected_x, expected_y = center[0] + offset, center[1] + offset
    coords = [
        (
            expected_x + radius * math.cos(2 * math.pi * step / vertices),
            expected_y + radius * math.sin(2 * math.pi * step / vertices),
        )
        for step in range(vertices)
    ]
    coords.append(coords[0])

    computed, _ = pygeoif.functions.centroid(coords=coords)

    tolerance = 32 * math.ulp(max(abs(value) for point in coords for value in point))
    assert abs(computed[0] - expected_x) <= tolerance
    assert abs(computed[1] - expected_y) <= tolerance


@given(
    coords=st.one_of(
        st.floats(),
        st.lists(st.tuples(st.floats(), st.floats())),
        st.lists(st.tuples(st.floats(), st.floats(), st.floats())),
        st.lists(
            st.one_of(
                st.lists(st.tuples(st.floats(), st.floats())),
                st.lists(st.tuples(st.floats(), st.floats(), st.floats())),
            ),
        ),
        st.lists(
            st.one_of(
                st.lists(st.tuples(st.floats(), st.floats())),
                st.lists(st.tuples(st.floats(), st.floats(), st.floats())),
                st.lists(
                    st.one_of(
                        st.lists(st.tuples(st.floats(), st.floats())),
                        st.lists(st.tuples(st.floats(), st.floats(), st.floats())),
                    ),
                ),
                st.tuples(st.floats(), st.floats()),
                st.tuples(st.floats(), st.floats(), st.floats()),
            ),
        ),
        st.tuples(st.floats(), st.floats()),
        st.tuples(st.floats(), st.floats(), st.floats()),
    ),
    other=st.one_of(
        st.floats(),
        st.lists(st.tuples(st.floats(), st.floats())),
        st.lists(st.tuples(st.floats(), st.floats(), st.floats())),
        st.lists(
            st.one_of(
                st.lists(st.tuples(st.floats(), st.floats())),
                st.lists(st.tuples(st.floats(), st.floats(), st.floats())),
            ),
        ),
        st.lists(
            st.one_of(
                st.lists(st.tuples(st.floats(), st.floats())),
                st.lists(st.tuples(st.floats(), st.floats(), st.floats())),
                st.lists(
                    st.one_of(
                        st.lists(st.tuples(st.floats(), st.floats())),
                        st.lists(st.tuples(st.floats(), st.floats(), st.floats())),
                    ),
                ),
                st.tuples(st.floats(), st.floats()),
                st.tuples(st.floats(), st.floats(), st.floats()),
            ),
        ),
        st.tuples(st.floats(), st.floats()),
        st.tuples(st.floats(), st.floats(), st.floats()),
    ),
)
def test_fuzz_compare_coordinates(
    coords: float | pygeoif.types.CoordinatesType | pygeoif.types.MultiCoordinatesType,
    other: float | pygeoif.types.CoordinatesType | pygeoif.types.MultiCoordinatesType,
) -> None:
    assert isinstance(
        pygeoif.functions.compare_coordinates(coords=coords, other=other),
        bool,
    )

    flat_coords = (
        [coords] if isinstance(coords, float) else more_itertools.collapse(coords)
    )
    flat_other = [other] if isinstance(other, float) else more_itertools.collapse(other)

    if any(math.isnan(c) for c in flat_coords):  # pragma: no cover
        assert not pygeoif.functions.compare_coordinates(coords=coords, other=coords)
    else:  # pragma: no cover
        assert pygeoif.functions.compare_coordinates(coords=coords, other=coords)
    if any(math.isnan(c) for c in flat_other):  # pragma: no cover
        assert not pygeoif.functions.compare_coordinates(coords=other, other=other)
    else:  # pragma: no cover
        assert pygeoif.functions.compare_coordinates(coords=other, other=other)


@given(
    first=st.from_type(pygeoif.types.GeoInterface),
    second=st.from_type(pygeoif.types.GeoInterface),
)
def test_fuzz_compare_geo_interface(
    first: pygeoif.types.GeoInterface,
    second: pygeoif.types.GeoInterface,
) -> None:
    assert isinstance(
        pygeoif.functions.compare_geo_interface(first=first, second=second),
        bool,
    )


@given(
    points=st.lists(
        st.tuples(
            st.floats(
                allow_nan=False,
                allow_infinity=False,
                allow_subnormal=False,
                width=32,
            ),
            st.floats(
                allow_nan=False,
                allow_infinity=False,
                allow_subnormal=False,
                width=32,
            ),
        ),
    ),
)
def test_fuzz_convex_hull(points: list[tuple[float, float]]) -> None:
    hull = pygeoif.functions.convex_hull(points=points)

    for coord in hull:
        assert coord in points
    assert len(hull) <= len(points) + 1
    assert pygeoif.functions.signed_area(hull) >= 0


@given(
    points=st.lists(
        st.tuples(st.integers(-32, 32), st.integers(-32, 32)),
        min_size=3,
        max_size=20,
    ),
    exponent=st.integers(-1074, 1018),
)
def test_hull_is_invariant_under_binary_scaling(
    points: list[tuple[int, int]],
    exponent: int,
) -> None:
    """Scale small integers exactly, even at the limits of the float range."""
    scale = 2.0**exponent
    expected = pygeoif.functions.convex_hull(points)
    scaled = pygeoif.functions.convex_hull((x * scale, y * scale) for x, y in points)

    assert [(p[0] / scale, p[1] / scale) for p in scaled] == list(expected)


@given(
    offset=st.integers(-(2**1100), 2**1100),
    step=st.integers(1, 2**1100),
)
@example(offset=2**57 + 1, step=1)
@example(offset=2**1050, step=1)
def test_hull_of_mixed_integer_and_float_coordinates(offset: int, step: int) -> None:
    """Translation and positive horizontal scaling preserve a triangle."""
    a, b, c = (offset, 0.0), (offset + step, 1.0), (offset + 2 * step, 0.0)

    assert pygeoif.functions.convex_hull([a, b, c]) == (a, c, b, a)


@given(offset=st.integers())
@example(offset=0)
def test_hull_with_indexable_integer_coordinates(offset: int) -> None:
    """Model an integer scalar with __index__ but no as_integer_ratio."""

    class IndexInteger(NamedTuple):
        value: int

        def __index__(self) -> int:
            return self.value

        def __sub__(self, other: "IndexInteger") -> int:
            return self.value - other.value

    a, b, c = [(IndexInteger(offset + i), float(i)) for i in range(3)]

    assert pygeoif.functions.convex_hull([a, b, c]) == [a, c]


@given(exponent=st.integers(27, 51))
def test_hull_when_products_round_to_the_same_value(exponent: int) -> None:
    """The exact products n**2 and (n-1)*(n+1) differ by one."""
    for n in (2.0**exponent, Decimal(2**exponent)):
        a, b, c = (0, 0), (n, n - 1), (2 * n + 1, 2 * n - 1)

        assert pygeoif.functions.convex_hull([a, b, c]) == (a, b, c, a)


@given(z=st.integers())
@example(z=1)
def test_hull_preserves_z_on_collinear_points(z: int) -> None:
    a, b, c = (0, 0.0, z), (1, 1.0, z + 1), (2, 2.0, z + 2)

    assert convex_hull([a, b, c]) == [a, c]


@given(exponent=st.integers(-1074, -540))
def test_hull_ignores_nan_z_when_xy_products_underflow(exponent: int) -> None:
    scale = 2.0**exponent
    a, b, c = (0, 0, math.nan), (scale, 0, 1), (0, scale, 2)

    assert convex_hull([a, b, c]) == (a, b, c, a)


@given(side=st.integers(1, 100))
def test_hull_with_scalars_without_an_integer_ratio(side: int) -> None:
    class Scalar(NamedTuple):
        value: int

        def __float__(self) -> float:
            return float(self.value)

        def __sub__(self, other: "Scalar") -> float:
            return float(self) - float(other)

    zero, length = Scalar(0), Scalar(side)
    a, b, c = (zero, zero), (length, zero), (zero, length)

    assert convex_hull([a, b, c]) == (a, b, c, a)


@given(exponent=st.integers(309, 450))
@example(exponent=400)
def test_hull_with_large_fraction_and_infinity(exponent: int) -> None:
    offset = Fraction(10**exponent)
    a, b, c = (offset, 0), (offset + 1, 1), (offset + 2, math.inf)

    assert convex_hull([a, b, c]) == (a, b, c, a)


@given(exponent=st.sampled_from([600_000, -999_999]))
def test_hull_at_extreme_decimal_scales(exponent: int) -> None:
    """Keep the triangle without expanding its scale into a million-digit ratio."""

    class CompactDecimal(Decimal):
        def as_integer_ratio(self) -> tuple[int, int]:  # pragma: no cover
            raise AssertionError

    scale = CompactDecimal(f"1e{exponent}")
    a, b, c = (0, 0), (scale, 0), (0, scale)

    assert convex_hull([a, b, c]) == (a, b, c, a)


@given(exponent=st.integers(5, 13))
@example(exponent=10)
def test_decimal_hull_respects_caller_traps(exponent: int) -> None:
    """Keep exact input operations independent of rounding inside the fallback."""
    one = Decimal(1)
    large = Decimal(f"1e{exponent}")
    a, b, c = (one, one), (large, one), (one, large)
    with localcontext(prec=28) as context:
        context.clear_flags()
        context.traps[Inexact] = True
        context.traps[Rounded] = True
        assert convex_hull([a, b, c]) == (a, b, c, a)
        assert context.traps[Inexact]
        assert context.traps[Rounded]
        assert not context.flags[Inexact]
        assert not context.flags[Rounded]


@given(k=st.integers(1, 127))
def test_hull_preserves_a_rational_vertex_above_a_binary_fraction(k: int) -> None:
    """An odd denominator cannot divide a power of two."""
    denominator = 2 * k + 1
    a, b = (0.0, 0.0), (Fraction(1, denominator), 1.0)
    c = ((256 // denominator) / 256, 1.0)

    assert pygeoif.functions.convex_hull([a, b, c]) == (a, b, c, a)


@given(exponent=st.integers(309, 450))
@example(exponent=370)
def test_hull_with_finite_decimals_beyond_float_range(exponent: int) -> None:
    """Scaling a narrow triangle must preserve its third vertex."""
    n = 10**16
    scale = Decimal(f"1e{exponent}")
    a = (0, 0)
    b = (n * scale, (n + 1) * scale)
    c = ((2 * n + 1) * scale, (2 * n + 3) * scale)

    assert pygeoif.functions.convex_hull([a, b, c]) == (a, c, b, a)


@given(height=st.floats(allow_nan=False, allow_infinity=False))
def test_hull_with_an_infinite_coordinate(height: float) -> None:
    a, b, c = (0.0, 0.0), (1.0, height), (2.0, math.inf)

    assert pygeoif.functions.convex_hull([a, b, c]) == (a, b, c, a)


@given(
    coords=st.one_of(
        st.lists(st.tuples(st.floats(), st.floats())),
        st.lists(st.tuples(st.floats(), st.floats(), st.floats())),
    ),
)
def test_fuzz_dedupe(
    coords: pygeoif.types.LineType,
) -> None:
    deduped = pygeoif.functions.dedupe(coords=coords)

    assert len(deduped) <= len(coords)
    for coord in deduped:
        assert coord in coords


@given(
    coordinate=st.one_of(
        st.tuples(st.floats(), st.floats()),
        st.tuples(st.floats(), st.floats(), st.floats()),
    ),
    move_by=st.one_of(
        st.tuples(st.floats(), st.floats()),
        st.tuples(st.floats(), st.floats(), st.floats()),
    ),
)
def test_fuzz_move_coordinate(
    coordinate: pygeoif.types.PointType,
    move_by: pygeoif.types.PointType,
) -> None:
    moved = pygeoif.functions.move_coordinate(coordinate=coordinate, move_by=move_by)

    assert len(moved) == len(move_by)


@given(
    coordinates=st.one_of(
        st.lists(st.tuples(st.floats(), st.floats())),
        st.lists(st.tuples(st.floats(), st.floats(), st.floats())),
        st.lists(
            st.one_of(
                st.lists(st.tuples(st.floats(), st.floats())),
                st.lists(st.tuples(st.floats(), st.floats(), st.floats())),
            ),
        ),
        st.tuples(st.floats(), st.floats()),
        st.tuples(st.floats(), st.floats(), st.floats()),
    ),
    move_by=st.one_of(
        st.tuples(st.floats(), st.floats()),
        st.tuples(st.floats(), st.floats(), st.floats()),
    ),
)
def test_fuzz_move_coordinates(
    coordinates: pygeoif.types.CoordinatesType,
    move_by: pygeoif.types.PointType,
) -> None:
    moved = pygeoif.functions.move_coordinates(coordinates=coordinates, move_by=move_by)

    assert moved if coordinates else not moved


@given(
    coords=st.one_of(
        st.lists(st.tuples(st.floats(), st.floats())),
        st.lists(st.tuples(st.floats(), st.floats(), st.floats())),
    ),
)
def test_fuzz_signed_area(
    coords: pygeoif.types.LineType,
) -> None:
    assert isinstance(pygeoif.functions.signed_area(coords=coords), float)


@given(
    ring=st.lists(
        st.tuples(st.integers(-1_000, 1_000), st.integers(-1_000, 1_000)),
        max_size=10,
    ),
    offset=st.integers(-(10**9), 10**9),
)
@example(ring=[], offset=0)
def test_area_is_translation_invariant(
    ring: list[tuple[int, int]],
    offset: int,
) -> None:
    closed = [(float(x), float(y)) for x, y in ring + ring[:1]]
    moved = [(x + offset, y + offset) for x, y in closed]

    assert pygeoif.functions.signed_area(moved) == pygeoif.functions.signed_area(
        closed,
    )
    assert pygeoif.functions.centroid(moved)[1] == pygeoif.functions.centroid(closed)[1]
    if not ring:
        assert math.isnan(pygeoif.functions.centroid(moved)[0][0])


class _NarrowFloat:
    """A real number whose arithmetic loses everything, like an underflow."""

    def __init__(self, value: float) -> None:
        self.value = value

    def __float__(self) -> float:
        return float(self.value)

    def __eq__(self, other: object) -> bool:
        return self.value == other

    __hash__ = object.__hash__

    def __sub__(self, other: object) -> float:  # pragma: no cover
        # only reached if the hull is calculated without widening
        return 0.0


numbers.Real.register(_NarrowFloat)


@given(
    st.lists(
        st.tuples(st.integers(-100, 100), st.integers(-100, 100)),
        min_size=3,
        max_size=10,
    ),
)
def test_convex_hull_of_narrow_floats_matches_floats(
    coords: list[tuple[int, int]],
) -> None:
    narrow = [(_NarrowFloat(x), _NarrowFloat(y)) for x, y in coords]

    hull = convex_hull(cast("list[tuple[float, float]]", narrow))

    assert [(float(p[0]), float(p[1])) for p in hull] == [
        (float(p[0]), float(p[1])) for p in convex_hull(coords)
    ]
    assert all(isinstance(p[0], _NarrowFloat) for p in hull)


class _WideFloat(_NarrowFloat):
    """A real number which a float cannot hold exactly."""

    def __float__(self) -> float:
        return float(self.value + 1)


@given(st.integers(-100, 100), st.integers(-100, 100))
def test_convex_hull_keeps_values_a_float_cannot_hold(x: int, y: int) -> None:
    point = (_WideFloat(x), _WideFloat(y))

    hull = convex_hull(cast("list[tuple[float, float]]", [point]))

    assert hull[0][0] is point[0]


class _SubtractOnly:
    """A coordinate type with arithmetic but no conversion to a number."""

    def __init__(self, value: int) -> None:
        self.value = value

    def __sub__(self, other: "_SubtractOnly") -> float:
        return float(self.value - other.value)

    def __lt__(self, other: "_SubtractOnly") -> bool:
        return self.value < other.value

    def __eq__(self, other: object) -> bool:
        return isinstance(other, _SubtractOnly) and self.value == other.value

    def __hash__(self) -> int:
        return hash(self.value)


@given(size=st.integers(min_value=1, max_value=2**20))
def test_hull_with_scalars_without_any_conversion(size: int) -> None:
    zero, side = _SubtractOnly(0), _SubtractOnly(size)
    points = cast(
        "list[pygeoif.types.Point2D]",
        [(zero, zero), (side, zero), (zero, side)],
    )

    assert convex_hull(points) == (*points, points[0])


@given(
    heights=st.lists(st.integers(-1000, 1000), min_size=2, max_size=2, unique=True),
    sign=st.sampled_from(["", "-"]),
)
def test_hull_with_two_infinite_decimals_raises(
    heights: list[int],
    sign: str,
) -> None:
    infinity = Decimal(f"{sign}Infinity")
    points = cast(
        "list[pygeoif.types.Point2D]",
        [(0, 0), (infinity, heights[0]), (infinity, heights[1])],
    )

    with pytest.raises(InvalidOperation):
        convex_hull(points)
