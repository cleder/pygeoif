"""
Turn the input of geometries into points.

Everything which interprets what a caller passed in belongs here, so that the
rules for it are in one place.
"""

import math
from collections.abc import Iterable
from collections.abc import Iterator
from collections.abc import Sequence
from typing import Any
from typing import cast

from pygeoif.exceptions import DimensionError
from pygeoif.functions import dedupe
from pygeoif.traversal import is_coordinate_value
from pygeoif.types import LineInputType
from pygeoif.types import LineType
from pygeoif.types import PointType
from pygeoif.types import PolygonInputType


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
    return len(value) in {2, 3} and all(map(is_coordinate_value, value))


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
    Return a copy of the values of a point, so that equal points compare equal.

    The values are copied, as the point may only be readable once, or its source
    may reuse and overwrite it for the next one.
    Anything which has no values to copy is returned unchanged and is not checked.
    """
    if _is_geometry(point, "Point"):
        return point_values(point)
    if isinstance(point, Iterable) and not isinstance(point, (str, bytes)):
        return cast("PointType", tuple(point))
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


def polygon_rings(
    polygon: PolygonInputType,
) -> tuple[LineInputType, Sequence[LineInputType] | None]:
    """Return the shell and the holes of a Polygon or a (shell, holes) sequence."""
    if _is_geometry(polygon, "Polygon"):
        p = cast("Any", polygon)
        return p.exterior.coords, [interior.coords for interior in p.interiors]
    rings = cast("Sequence[Any]", polygon)
    if len(rings) > 2:  # noqa: PLR2004
        # anything further would be dropped, such as holes which are not nested
        msg = f"Expected (shell, holes) or (shell,), not {len(rings)} items"
        raise TypeError(msg)
    holes = rings[1] if len(rings) == 2 else ()  # noqa: PLR2004
    return rings[0], holes
