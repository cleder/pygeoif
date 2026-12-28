#
#   Copyright (C) 2012 - 2024 Christian Ledermann
#
#   This library is free software; you can redistribute it and/or
#   modify it under the terms of the GNU Lesser General Public
#   License as published by the Free Software Foundation; either
#   version 2.1 of the License, or (at your option) any later version.

#   This library is distributed in the hope that it will be useful,
#   but WITHOUT ANY WARRANTY; without even the implied warranty of
#   MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the GNU
#   Lesser General Public License for more details.

#   You should have received a copy of the GNU Lesser General Public License
#   along with this library; if not, write to the Free Software Foundation,
#   Inc., 51 Franklin Street, Fifth Floor, Boston, MA  02110-1301  USA
#
"""Functions for geometries."""

import math
from collections.abc import Iterable
from decimal import MAX_EMAX
from decimal import MIN_EMIN
from decimal import ROUND_HALF_EVEN
from decimal import Context
from decimal import Decimal
from decimal import DecimalException
from decimal import InvalidOperation
from decimal import Overflow
from decimal import localcontext
from itertools import groupby
from itertools import zip_longest
from numbers import Rational
from numbers import Real
from operator import index
from sys import float_info
from typing import Any
from typing import SupportsIndex
from typing import cast

from pygeoif.traversal import map_coordinates
from pygeoif.traversal import map_geo_interface
from pygeoif.types import CoordinatesType
from pygeoif.types import GeoCollectionInterface
from pygeoif.types import GeoInterface
from pygeoif.types import LineType
from pygeoif.types import MultiCoordinatesType
from pygeoif.types import Point2D
from pygeoif.types import PointType

# factor which splits a float into two halves of 26 bits each
_SPLITTER = 2.0**27 + 1
# the error of a product of two factors in this range can be held by a float
_SMALLEST_FACTOR = 2.0**-400
_LARGEST_FACTOR = 2.0**400


def _relative_coordinates(
    coords: LineType,
) -> tuple[list[float], list[float], Point2D]:
    """
    Return the x and y coordinates as offsets from the first vertex.

    Shoelace sums are translation invariant in exact arithmetic but not in
    floating point: the individual terms grow with the square of the coordinate
    magnitude while their sum only grows with the area, so for a ring that sits
    far from the origin the significant digits are cancelled away. Accumulating
    relative to a vertex of the ring keeps the terms the size of the ring
    itself. The origin is returned so a result can be shifted back.
    """
    origin_x, origin_y = coords[0][0], coords[0][1]
    return (
        [coord[0] - origin_x for coord in coords],
        [coord[1] - origin_y for coord in coords],
        (origin_x, origin_y),
    )


def _shoelace(xs: list[float], ys: list[float]) -> float:
    """Return twice the signed area of a ring, given relative to its first vertex."""
    n = len(xs)
    xs = [*xs, xs[1]]  # pragma: no mutate
    ys = [*ys, ys[1]]  # pragma: no mutate
    return sum(xs[i] * (ys[i + 1] - ys[i - 1]) for i in range(1, n))


def signed_area(coords: LineType) -> float:
    """
    Return the signed area enclosed by a ring.

    Linear time algorithm: http://www.cgafaq.info/wiki/Polygon_Area.
    A value >= 0 indicates a counter-clockwise oriented ring.
    """
    if len(coords) < 3:  # noqa: PLR2004
        return 0.0
    xs, ys, _ = _relative_coordinates(coords)
    return _shoelace(xs, ys) / 2.0


def centroid(coords: LineType) -> tuple[Point2D, float]:
    """Calculate the coordinates of the centroid and the area of a LineString."""
    if len(coords) == 0:
        return ((math.nan, math.nan), 0.0)

    xs, ys, (origin_x, origin_y) = _relative_coordinates(coords)
    ans: list[float] = [0, 0]
    n = len(coords)
    signed_area = 0.0

    # For all vertices
    for i in range(n):
        j = (i + 1) % n
        # Calculate area using shoelace formula
        area = (xs[i] * ys[j]) - (xs[j] * ys[i])
        signed_area += area

        # Calculate coordinates of centroid of polygon
        ans[0] += (xs[i] + xs[j]) * area
        ans[1] += (ys[i] + ys[j]) * area

    if signed_area == 0 or math.isnan(signed_area):
        return ((math.nan, math.nan), signed_area)

    # Shift the result back out of the local coordinate system.
    ans[0] = ans[0] / (3 * signed_area) + origin_x
    ans[1] = ans[1] / (3 * signed_area) + origin_y

    return cast("Point2D", tuple(ans)), signed_area / 2.0


def dedupe(coords: LineType) -> LineType:
    """Remove duplicate Points from a LineString."""
    return cast("LineType", tuple(coord for coord, _count in groupby(coords)))


def _needs_exact_orientation(left: float, right: float, turn: float) -> bool:
    """Check for overflow, underflow or cancellation of the two products."""
    # The error bounds below only apply to native float precision.
    if not isinstance(turn, float) or not math.isfinite(turn):
        return True
    # Each product includes two rounded differences and a multiplication.
    return math.isclose(
        left,
        right,
        rel_tol=4 * float_info.epsilon,
        abs_tol=float_info.min,
    )


def _integer_ratio(value: float) -> tuple[int, int]:
    """Include integer scalars that only implement the index protocol."""
    try:
        return value.as_integer_ratio()
    except AttributeError:
        return index(cast("SupportsIndex", value)), 1


def _integer_coordinates(*values: float) -> tuple[int, ...]:
    """Scale finite coordinates to a common denominator."""
    ratios = [_integer_ratio(v) for v in values]
    scale = math.lcm(*(d for _, d in ratios))
    return tuple(n * (scale // d) for n, d in ratios)


def _is_constant_axis(a: float, b: float, c: float) -> bool:
    """Check for a constant axis using only exact native comparisons."""
    # Other scalars may compare equal after a lossy conversion to float.
    return all(type(v) in (float, int) for v in (a, b, c)) and a == b == c


def _exact_factor(a: float, b: float) -> float | None:
    """
    Return a - b if it can be used in an exact product, otherwise None.

    The difference must not be rounded, and it must be in a range where the
    error of its products can be held by a float.
    """
    result = a - b
    b_virtual = a - result
    a_virtual = result + b_virtual
    lost = (a - a_virtual) + (b_virtual - b)
    in_range = result == 0 or _SMALLEST_FACTOR < abs(result) < _LARGEST_FACTOR
    return result if lost == 0 and in_range else None


def _product_error(a: float, b: float, product: float) -> float:
    """Return what rounding removed from the product of a and b (Dekker)."""
    split_a, split_b = _SPLITTER * a, _SPLITTER * b
    a_high = split_a - (split_a - a)
    b_high = split_b - (split_b - b)
    a_low, b_low = a - a_high, b - b_high
    return a_low * b_low - (
        ((product - a_high * b_high) - a_low * b_high) - a_high * b_low
    )


def _float_orientation(values: tuple[float, ...]) -> int | None:
    """
    Return the exact sign of a turn using float arithmetic only.

    This is possible if no difference of the coordinates is rounded, which is
    the usual case for points close to each other, such as on a grid. Otherwise
    return None.
    """
    px, py, qx, qy, rx, ry = values
    factors = (
        _exact_factor(qy, py),
        _exact_factor(rx, qx),
        _exact_factor(qx, px),
        _exact_factor(ry, qy),
    )
    if None in factors:
        return None
    a, b, c, d = cast("tuple[float, float, float, float]", factors)
    left, right = a * b, c * d
    if left != right:
        # rounding keeps the order of two numbers, or makes them equal
        return 1 if left > right else -1
    left_error = _product_error(a, b, left)
    right_error = _product_error(c, d, right)
    return (left_error > right_error) - (left_error < right_error)


def _quick_orientation(values: tuple[float, ...]) -> int | None:
    """Return the sign of a turn of finite floats if it is cheap to find."""
    # an infinite or NaN value makes the sum not finite
    if set(map(type, values)) != {float} or not math.isfinite(sum(values)):
        return None
    px, py, qx, qy, rx, ry = values
    if px == qx == rx or py == qy == ry:
        return 0
    return _float_orientation(values)


def _decimal_orientation(values: tuple[float, ...]) -> int:
    """Keep decimal exponents compact, even for very large or small triangles."""
    # This sign calculation can round small terms without triggering the
    # caller's traps for inexact or rounded intermediate results.
    context = Context(
        rounding=ROUND_HALF_EVEN,
        Emin=MIN_EMIN,
        Emax=MAX_EMAX,
        traps=[InvalidOperation, Overflow],
    )
    with localcontext(context) as ctx:
        coords = tuple(Decimal(v) for v in values)
        # Allow two full coefficients per product and cancel large terms first.
        ctx.prec = 2 * max(len(v.as_tuple().digits) for v in coords) + 2
        px, py, qx, qy, rx, ry = coords
        terms = (qy * rx, py * qx, px * ry, -py * rx, -qx * ry, -px * qy)
        total = sum(sorted(terms, key=Decimal.copy_abs, reverse=True))
    return (total > 0) - (total < 0)


def _exact_orientation(values: tuple[float, ...]) -> int:
    """Recompute the sign from the original values when subtraction can overflow."""
    if _is_constant_axis(*values[::2]) or _is_constant_axis(*values[1::2]):
        return 0
    if any(isinstance(v, Decimal) for v in values):
        return _decimal_orientation(values)
    px, py, qx, qy, rx, ry = _integer_coordinates(*values)
    exact = (qy - py) * (rx - qx) - (qx - px) * (ry - qy)
    return (exact > 0) - (exact < 0)


def _safe_as_float(values: tuple[float, ...]) -> bool:
    """
    Check whether all coordinates are exactly representable native numbers.

    Conversion can raise OverflowError for integers outside the float range.
    """
    for value in values:
        if type(value) is float:
            continue
        if type(value) is not int or float(value) != value:
            return False
    return True


def _finite_coordinate(value: float | Decimal) -> bool:
    """Avoid converting a finite Decimal or large integer to float."""
    if isinstance(value, Decimal):
        return value.is_finite()
    return isinstance(value, Rational) or math.isfinite(value)


def _all_finite(values: tuple[float, ...]) -> bool:
    """Check that no coordinate is infinite or NaN."""
    return all(_finite_coordinate(v) for v in values)


def _fallback_orientation(values: tuple[float, ...], turn: float) -> float:
    """Use the exact sign if the values allow it, otherwise keep the rounded turn."""
    sign = _quick_orientation(values)
    if sign is not None:
        return sign
    try:
        if not _all_finite(values):
            return turn
        return _exact_orientation(values)
    except TypeError:
        # A custom scalar may support arithmetic but no exact conversion.
        return turn


def _orientation(p: Point2D, q: Point2D, r: Point2D) -> float:
    """
    Calculate orientation of three points (p, q, r).

    The exact fallback returns only the sign of the determinant.

    Returns
    -------
    negative if counterclockwise
    0 if colinear
    positive if clockwise

    """
    # Direct callers may supply a third coordinate. Orientation uses x and y only.
    values = (p[0], p[1], q[0], q[1], r[0], r[1])
    try:
        left = (q[1] - p[1]) * (r[0] - q[0])
        right = (q[0] - p[0]) * (r[1] - q[1])
        turn = left - right
        if isinstance(turn, int):
            return turn
        if not _needs_exact_orientation(left, right, turn) and _safe_as_float(values):
            return turn
    except OverflowError:
        turn = math.nan
    except DecimalException:
        # Finite values are recomputed below. Otherwise there is no correct sign,
        # so the caller gets the error.
        if not _all_finite(values):
            raise
        turn = math.nan
    return _fallback_orientation(values, turn)


def _widened(value: Any) -> float:  # noqa: ANN401
    """
    Return a real number such as numpy.float32 as a float of the same value.

    Arithmetic on narrower floats underflows and overflows much earlier.
    Integers, fractions and values which a float cannot hold are kept.
    """
    # the common types first, as checking the abstract classes is slow
    if type(value) is float or type(value) is int:
        return value
    if isinstance(value, Real) and not isinstance(value, Rational):
        widened = float(value)
        if widened == value:
            return widened
    return cast("float", value)


def _hull(points: Iterable[Point2D]) -> list[Point2D]:
    """Construct the upper/lower hull of a set of points."""
    stack: list[Point2D] = []
    for p in points:
        while (
            len(stack) >= 2  # noqa: PLR2004
            and _orientation(stack[-2], stack[-1], p) >= 0
        ):
            stack.pop()
        stack.append(p)
    return stack


def convex_hull(points: Iterable[Point2D]) -> LineType:
    """
    Return the convex hull of a set of points using Andrew's monotone chain algorithm.

    Args:
    ----
        points (Iterable[Point2D]): A collection of 2D points.

    Returns:
    -------
        LineType: The convex hull, represented as a list of points.

    """
    # the hull is calculated with widened values and returns the points as given
    originals = {cast("Point2D", tuple(map(_widened, p))): p for p in points}
    hull = _monotone_chain(sorted(originals))
    return cast("LineType", type(hull)(originals[p] for p in hull))


def _monotone_chain(points: list[Point2D]) -> list[Point2D] | tuple[Point2D, ...]:
    """Return the hull of sorted and unique points."""
    # No points, a single point or a line between two points
    if len(points) <= 2:  # noqa: PLR2004
        return points

    # Construct the upper and lower hulls
    upper = _hull(points)
    lower = _hull(reversed(points))
    if len(lower) == len(upper) == 2 and set(lower) == set(upper):  # noqa: PLR2004
        # all points are in a straight line
        return upper
    # Remove duplicate points (at the end of upper and beginning of lower)
    return cast("tuple[Point2D, ...]", dedupe(upper + lower))


def _is_float_arithmetic(types: set[object], values: tuple[float, ...]) -> bool:
    """Check that the area is rounded as floats are, so its error is known."""
    if types == {float}:
        return True
    return types == {float, int} and _safe_as_float(values)


def _rounding_bound(xs: list[float], ys: list[float]) -> float:
    """Return how far twice the rounded area can be from the exact one."""
    x0, y0 = xs[0], ys[0]
    size = 2 * max(abs(y - y0) for y in ys) * sum(abs(x - x0) for x in xs)
    # each term is rounded three times and the sum once for every term
    return (len(xs) + 4) * float_info.epsilon * size + float_info.min


def _is_beyond_rounding(coords: LineType, area: float) -> bool:
    """Check that rounding can not have changed the sign of the area."""
    xs = [coord[0] for coord in coords]
    ys = [coord[1] for coord in coords]
    types: set[object] = {*map(type, xs), *map(type, ys)}
    if types == {int}:
        return True
    if not _is_float_arithmetic(types, (*xs, *ys)):
        return False
    return bool(abs(2 * area) > _rounding_bound(xs, ys))


def ring_direction(coords: LineType) -> float:
    """
    Return a number with the sign of the exact signed area of a ring.

    Positive is counter-clockwise, negative is clockwise and 0 is neither.
    Unlike signed_area, this is correct where rounding would lose the area.
    If there is no exact conversion for the coordinates, the rounded area is
    returned.
    """
    area = signed_area(coords)
    try:
        if len(coords) < 3 or _is_beyond_rounding(coords, area):  # noqa: PLR2004
            return area
        values = tuple(_widened(v) for coord in coords for v in coord[:2])
        if not _all_finite(values):
            return area
        ints = _integer_coordinates(*values)
    except (TypeError, OverflowError):
        return area
    points = cast("LineType", list(zip(ints[::2], ints[1::2], strict=True)))
    xs, ys, _ = _relative_coordinates(points)
    twice = _shoelace(xs, ys)
    return (twice > 0) - (twice < 0)


def compare_coordinates(
    coords: float | CoordinatesType | MultiCoordinatesType,
    other: float | CoordinatesType | MultiCoordinatesType,
) -> bool:
    """Compare two coordinate sequences."""
    if isinstance(coords, Iterable) and isinstance(other, Iterable):
        return all(
            compare_coordinates(
                coords=cast("float | CoordinatesType | MultiCoordinatesType", c),
                other=cast("float | CoordinatesType | MultiCoordinatesType", o),
            )
            for c, o in zip_longest(coords, other, fillvalue=math.nan)
        )
    try:
        return math.isclose(a=cast("float", coords), b=cast("float", other))
    except (TypeError, ValueError, OverflowError):
        return False


def compare_geo_interface(
    first: GeoInterface | GeoCollectionInterface,
    second: GeoInterface | GeoCollectionInterface,
) -> bool:
    """Compare two geo interfaces."""
    try:
        first_type = first["type"]
        second_type = second["type"]
        if first_type != second_type:
            return False
        if first_type == "GeometryCollection":
            first_geometries = cast("GeoCollectionInterface", first)["geometries"]
            second_geometries = cast("GeoCollectionInterface", second)["geometries"]
            return len(first_geometries) == len(second_geometries) and all(
                compare_geo_interface(first=g1, second=g2)
                for g1, g2 in zip(first_geometries, second_geometries, strict=True)
            )
        return compare_coordinates(
            coords=cast("GeoInterface", first)["coordinates"],
            other=cast("GeoInterface", second)["coordinates"],
        )
    except KeyError:
        return False


def move_coordinate(
    coordinate: PointType,
    move_by: PointType,
) -> PointType:
    """
    Move the coordinate by the given vector.

    This forcefully changes the dimensions of the coordinate to match the latter.
    >>> move_coordinate((0, 0), (-1, 1))
    (-1, 1)
    >>> move_coordinate((0, 0, 0), (-1, 1))
    (-1, 1)
    >>> move_coordinate((0, 0), (-1, 1, 0))
    (-1, 1, 0)
    """
    if len(coordinate) < len(move_by):
        return cast(
            "PointType",
            tuple(c + m for c, m in zip_longest(coordinate, move_by, fillvalue=0)),
        )

    return cast(
        "PointType",
        tuple(c + m for c, m in zip(coordinate, move_by, strict=False)),
    )


def move_coordinates(
    coordinates: CoordinatesType | MultiCoordinatesType,
    move_by: PointType,
) -> CoordinatesType | MultiCoordinatesType:
    """
    Move the coordinates recursively by the given vector.

    This forcefully changes the dimension of each of the coordinate to match
    the dimensionality of the vector.
    >>> move_coordinates(((0, 0), (-1, 1)), (-1, 1))
    ((-1, 1), (-2, 2))
    >>> move_coordinates(((0, 0, 0), (-1, 1, 0)), (-1, 1))
    ((-1, 1), (-2, 2))
    >>> move_coordinates(((0, 0), (-1, 1)), (-1, 1, 0))
    ((-1, 1, 0), (-2, 2, 0))
    """
    return map_coordinates(coordinates, lambda point: move_coordinate(point, move_by))


def move_geo_interface(
    interface: GeoInterface | GeoCollectionInterface,
    move_by: PointType,
) -> GeoInterface | GeoCollectionInterface:
    """Move the coordinates of the geo interface by the given vector."""
    return map_geo_interface(interface, lambda point: move_coordinate(point, move_by))


__all__ = [
    "centroid",
    "compare_coordinates",
    "compare_geo_interface",
    "convex_hull",
    "dedupe",
    "move_coordinate",
    "move_coordinates",
    "ring_direction",
    "signed_area",
]
