"""
Turn the input of geometries into points.

Everything which interprets what a caller passed in belongs here, so that the
rules for it are in one place.
"""

import math
from collections.abc import Callable
from collections.abc import Hashable
from collections.abc import Iterable
from collections.abc import Iterator
from collections.abc import Sequence
from numbers import Number
from typing import Any
from typing import TypeVar
from typing import cast

from pygeoif.exceptions import DimensionError
from pygeoif.functions import dedupe
from pygeoif.types import LineInputType
from pygeoif.types import LineType
from pygeoif.types import PointInputType
from pygeoif.types import PointType
from pygeoif.types import PolygonInputType

_T = TypeVar("_T")


def num(number: str) -> float:
    """
    Return a float or integer from a string.

    Parameters
    ----------
    number : str
        a string representing a number

    Returns
    -------
    float or an integer if the string can be converted to an integer

    """
    f = float(number)
    return int(f) if int(f) == f else f


def _is_geometry(value: object, geom_type: str) -> bool:
    """
    Check whether the value is a geometry of this type.

    Geometries of other libraries are recognised by their ``geom_type``, and
    subclasses of pygeoif geometries by their base class, as their ``geom_type``
    is the name of the subclass.
    """
    if getattr(value, "geom_type", None) == geom_type:
        return True
    return any(
        base.__module__ == "pygeoif.geometry" and base.__name__ == geom_type
        for base in type(value).__mro__
    )


def unpacked(values: Iterable[float]) -> PointType:
    """
    Return the values which are to be spread over the x, y and z of a Point.

    A single value is rejected, so that a wrapped point such as ``[(1, 2)]`` is
    not mistaken for the one argument form of Point.
    """
    result = tuple(values)
    if len(result) == 1:
        msg = "A Point needs two or three coordinates"
        raise TypeError(msg)
    return cast("PointType", result)


def _is_number_pair_or_triple(value: object) -> bool:
    """Check for a tuple or list of two or three numbers."""
    if not isinstance(value, (tuple, list)):
        return False
    return len(value) in {2, 3} and all(isinstance(item, Number) for item in value)


def point_values(point: object) -> PointType:
    """Return the values of a point given as a Point or as a sequence."""
    if _is_geometry(point, "Point"):
        p = cast("Any", point)
        if getattr(p, "is_empty", False):
            # other libraries raise when a value of an empty point is read
            return (math.nan, math.nan)
        values = (p.x, p.y, p.z) if p.has_z else (p.x, p.y)
        return cast("PointType", values)
    if _is_number_pair_or_triple(point):
        return cast("PointType", tuple(cast("Sequence[float]", point)))
    msg = f"Expected a Point or two or three numbers, not {point!r}"
    raise TypeError(msg)


def normalise_point(point: object) -> PointType:
    """
    Return a Point or a list of values as a tuple, so that equal points compare equal.

    Anything else is returned unchanged and is not checked.
    """
    if isinstance(point, list):
        return cast("PointType", tuple(point))
    if _is_geometry(point, "Point"):
        return point_values(point)
    return cast("PointType", point)


def _normalised(coordinates: LineInputType) -> Iterator[PointType]:
    """Normalise the points of a line, leaving out empty Point objects."""
    for point in coordinates:
        if _is_geometry(point, "Point") and getattr(point, "is_empty", False):
            continue
        yield normalise_point(point)


def line_points(coordinates: LineInputType) -> Iterator[PointType]:
    """Return the points of a line, without consecutive duplicates."""
    last_len = None
    for coord in dedupe(cast("LineType", _normalised(coordinates))):
        if len(coord) != last_len and last_len is not None:
            msg = "All coordinates must have the same dimension"
            raise DimensionError(msg)
        last_len = len(coord)
        yield coord


def _unique_by(items: Iterable[_T], key: Callable[[_T], Hashable]) -> list[_T]:
    """Remove items with the same key, keeping the order of first appearance."""
    unique: dict[Hashable, _T] = {}
    for item in items:
        unique.setdefault(key(item), item)
    return list(unique.values())


def _line_key(line: LineInputType) -> tuple[PointType, ...]:
    return tuple(_normalised(line))


def _ring_key(ring: LineInputType) -> Hashable:
    """Key a ring as the LinearRing it becomes: deduplicated and closed."""
    # tuple() of each point, so that anything which is not a point raises here
    points = tuple(dedupe(cast("LineType", map(tuple, _normalised(ring)))))
    if points and points[0] != points[-1]:
        return (*points, points[0])
    return points


def unique_points(points: Sequence[PointInputType]) -> list[PointInputType]:
    """Remove duplicate points, keeping the order of first appearance."""
    return _unique_by(points, lambda point: tuple(normalise_point(point)))


def _materialised(value: _T) -> _T:
    """Read a one-shot iterator once, so that its key and its geometry both see it."""
    if isinstance(value, Iterator):
        # Copy each point: an iterator may reuse one mutable list for every point.
        return cast("_T", [list(p) if isinstance(p, list) else p for p in value])
    return value


def unique_lines(lines: Sequence[LineInputType]) -> list[LineInputType]:
    """Remove duplicate lines, keeping the order of first appearance."""
    return _unique_by((_materialised(line) for line in lines), _line_key)


def polygon_rings(
    polygon: PolygonInputType,
) -> tuple[LineInputType, Sequence[LineInputType] | None]:
    """Return the shell and the holes of a Polygon or a (shell, holes) sequence."""
    if _is_geometry(polygon, "Polygon"):
        p = cast("Any", polygon)
        return p.exterior.coords, [interior.coords for interior in p.interiors]
    rings = cast("Sequence[Any]", polygon)
    holes = rings[1] if len(rings) == 2 else ()  # noqa: PLR2004
    return rings[0], holes


def _polygon_key(polygon: PolygonInputType) -> Hashable:
    shell, holes = polygon_rings(polygon)
    rings = (shell, *cast("Sequence[LineInputType]", holes or ()))
    return tuple(map(_ring_key, rings))


def _read_geometry(polygon: PolygonInputType) -> PolygonInputType:
    """Read a Polygon or (shell, holes) once, as its rings may be one-shot iterators."""
    is_polygon = _is_geometry(polygon, "Polygon")
    # Check before polygon_rings() consumes a one-shot interiors iterator.
    one_shot_interiors = is_polygon and isinstance(
        cast("Any", polygon).interiors,
        Iterator,
    )
    shell, holes = polygon_rings(polygon)
    hole_values = cast("Iterable[LineInputType]", holes or ())
    if (
        is_polygon
        and not one_shot_interiors
        and not (
            isinstance(shell, Iterator)
            or any(isinstance(hole, Iterator) for hole in hole_values)
        )
    ):
        return polygon
    return cast(
        "PolygonInputType",
        (_materialised(shell), [_materialised(hole) for hole in hole_values]),
    )


def unique_polygons(polygons: Sequence[PolygonInputType]) -> list[PolygonInputType]:
    """Remove duplicate polygons, keeping the order of first appearance."""
    return _unique_by([_read_geometry(p) for p in polygons], _polygon_key)
