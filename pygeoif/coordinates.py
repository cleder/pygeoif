"""
Turn the input of geometries into points.

Everything which interprets what a caller passed in belongs here, so that the
rules for it are in one place.
"""

from collections.abc import Iterator
from collections.abc import Sequence
from typing import Any
from typing import cast

from pygeoif.exceptions import DimensionError
from pygeoif.functions import dedupe
from pygeoif.types import LineType
from pygeoif.types import PointType
from pygeoif.types import PolygonType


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
    # by name, so that the geometries of Shapely are accepted as well
    return getattr(value, "geom_type", None) == geom_type


def point_values(point: object) -> PointType:
    """Return the values of a point given as a Point or as a sequence."""
    if _is_geometry(point, "Point"):
        p = cast("Any", point)
        values = (p.x, p.y, p.z) if p.has_z else (p.x, p.y)
        return cast("PointType", values)
    if isinstance(point, (tuple, list)) and len(point) in {2, 3}:
        return cast("PointType", tuple(point))
    msg = f"Expected a Point or two or three coordinates, not {point!r}"
    raise TypeError(msg)


def as_point(point: object) -> PointType:
    """
    Return a Point or a list of values as a tuple, so that equal points compare equal.

    Anything else is returned unchanged.
    """
    if isinstance(point, list):
        return cast("PointType", tuple(point))
    if _is_geometry(point, "Point"):
        return point_values(point)
    return cast("PointType", point)


def line_points(coordinates: LineType) -> Iterator[PointType]:
    """Return the points of a line, without consecutive duplicates."""
    last_len = None
    points = cast("LineType", map(as_point, coordinates))
    for coord in dedupe(points):
        if len(coord) != last_len and last_len is not None:
            msg = "All coordinates must have the same dimension"
            raise DimensionError(msg)
        last_len = len(coord)
        yield coord


def unique_points(points: Sequence[PointType]) -> list[PointType]:
    """Remove duplicate points, keeping the order of first appearance."""
    unique: dict[Any, PointType] = {}
    for point in points:
        unique.setdefault(tuple(as_point(point)), point)
    return list(unique.values())


def unique_lines(lines: Sequence[LineType]) -> list[LineType]:
    """Remove duplicate lines, keeping the order of first appearance."""
    unique: dict[Any, LineType] = {}
    for line in lines:
        unique.setdefault(tuple(map(as_point, line)), line)
    return list(unique.values())


def polygon_rings(polygon: PolygonType) -> tuple[LineType, Sequence[LineType] | None]:
    """Return the shell and the holes of a Polygon or a (shell, holes) sequence."""
    if _is_geometry(polygon, "Polygon"):
        p = cast("Any", polygon)
        return p.exterior.coords, [interior.coords for interior in p.interiors]
    holes = polygon[1] if len(polygon) == 2 else None  # noqa: PLR2004
    return polygon[0], holes


def unique_polygons(polygons: Sequence[PolygonType]) -> list[PolygonType]:
    """Remove duplicate polygons, keeping the order of first appearance."""
    unique: dict[Any, PolygonType] = {}
    for polygon in polygons:
        shell, holes = polygon_rings(polygon)
        key = tuple(
            tuple(tuple(point) for point in ring) for ring in (shell, *(holes or ()))
        )
        unique.setdefault(key, polygon)
    return list(unique.values())
