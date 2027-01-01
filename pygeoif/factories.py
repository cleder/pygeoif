#
#   Copyright (C) 2012 -2024 Christian Ledermann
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
"""Geometry Factories."""

import math
import re
import warnings
from collections.abc import Callable
from functools import partial
from functools import wraps
from re import Pattern
from typing import ParamSpec
from typing import TypeAlias
from typing import TypeVar
from typing import cast

from pygeoif.coordinates import num
from pygeoif.exceptions import DimensionError
from pygeoif.exceptions import WKTParserError
from pygeoif.functions import ring_direction
from pygeoif.geometry import Geometry
from pygeoif.geometry import GeometryCollection
from pygeoif.geometry import LinearRing
from pygeoif.geometry import LineString
from pygeoif.geometry import MultiLineString
from pygeoif.geometry import MultiPoint
from pygeoif.geometry import MultiPolygon
from pygeoif.geometry import Point
from pygeoif.geometry import Polygon
from pygeoif.geometry import box
from pygeoif.geometry import mapping
from pygeoif.geometry import shape
from pygeoif.traversal import map_geo_interface
from pygeoif.types import GeoCollectionType
from pygeoif.types import GeoType
from pygeoif.types import LineType
from pygeoif.types import PointType
from pygeoif.types import PolygonType

# A group is the content of a pair of parentheses, split at its commas.
# Each of these items holds words and nested groups.
_Group: TypeAlias = "list[list[str | _Group]]"

_SRID: Pattern[str] = re.compile(r"^SRID=\d+;(?!\s)")
_TOKEN: Pattern[str] = re.compile(r"[(),]|[^\s(),]+")
_NUMBER: Pattern[str] = re.compile(r"[+-]?(\d+(\.\d*)?|\.\d+)(E[+-]?\d+)?")
_TYPE_TAG: Pattern[str] = re.compile(
    "(?P<type>POINT|LINESTRING|LINEARRING|POLYGON|"
    "MULTIPOINT|MULTILINESTRING|MULTIPOLYGON|"
    "GEOMETRYCOLLECTION) *(?P<dimension>ZM|Z|M)?",
)


def get_oriented_ring(ring: LineType, ccw: bool) -> LineType:  # noqa: FBT001
    s = 1.0 if ccw else -1.0
    return ring if ring_direction(ring) / s >= 0 else ring[::-1]


def orient(
    polygon: Polygon,
    sign: float | None = 1.0,
    *,
    ccw: bool | None = None,
) -> Polygon:
    """
    Return a polygon with the requested ring orientation.

    For numeric signs, the exterior is clockwise if sign < 0.0 and
    counterclockwise otherwise. True and False request counterclockwise
    and clockwise exteriors, respectively. The ccw keyword overrides sign
    when it is set to True or False. The sign and ccw cannot both be None.

    Holes wind in the opposite direction. Rings with zero area keep their
    point order.
    """
    if ccw is None:
        if sign is None:
            msg = "sign and ccw cannot both be None"
            raise TypeError(msg)
        ccw = sign if isinstance(sign, bool) else not (sign < 0.0)
    shell = get_oriented_ring(polygon.exterior.coords, ccw)
    ccw = not ccw  # flip orientation for holes
    holes = [get_oriented_ring(ring.coords, ccw) for ring in polygon.interiors]
    return Polygon(shell=shell, holes=holes)


def _parse_groups(text: str) -> _Group:
    """
    Split a WKT string into nested groups.

    >>> _parse_groups("POINT (1 2)")
    [['POINT', [['1', '2']]]]
    """
    root: _Group = [[]]
    stack = [root]
    for token in _TOKEN.findall(text):
        match token:
            case "(":
                group: _Group = [[]]
                stack[-1][-1].append(group)
                stack.append(group)
            case ")" if len(stack) > 1:
                stack.pop()
            case ")":
                msg = "Unbalanced parentheses"
                raise WKTParserError(msg)
            case ",":
                stack[-1].append([])
            case _:
                stack[-1][-1].append(token)
    if len(stack) > 1:
        msg = "Unbalanced parentheses"
        raise WKTParserError(msg)
    return root


def _coordinate(word: str) -> float:
    if not _NUMBER.fullmatch(word):
        msg = f"Not a number: {word}"
        raise WKTParserError(msg)
    return num(word)


def _point(item: "list[str | _Group]") -> PointType:
    match item:
        case [str(x), str(y)]:
            return _coordinate(x), _coordinate(y)
        case [str(x), str(y), str(z)]:
            return _coordinate(x), _coordinate(y), _coordinate(z)
        case _:
            msg = "A point needs two or three coordinates"
            raise WKTParserError(msg)


def _points(group: _Group) -> LineType:
    return cast("LineType", [_point(item) for item in group])


def _ring(item: "list[str | _Group]") -> LineType:
    """Return the points of an item which is enclosed in parentheses."""
    match item:
        case [list(group)]:
            return _points(group)
        case _:
            msg = "Expected a list of points in parentheses"
            raise WKTParserError(msg)


def _polygon(group: _Group) -> tuple[LineType, list[LineType]]:
    """Return the shell and the holes of a polygon."""
    shell, *holes = [_ring(item) for item in group]
    return shell, holes


def _multipoint_member(item: "list[str | _Group]") -> PointType:
    """Return a point which may or may not be enclosed in parentheses."""
    match item:
        case [[point]]:
            return _point(point)
        case _:
            return _point(item)


def _multipolygon_member(item: "list[str | _Group]") -> PolygonType:
    match item:
        case [list(group)]:
            shell, holes = _polygon(group)
            return cast("PolygonType", (shell, holes) if holes else (shell,))
        case _:
            msg = "Expected a polygon in parentheses"
            raise WKTParserError(msg)


def _construct(  # noqa: PLR0911
    geometry_type: str,
    body: _Group,
) -> Geometry | GeometryCollection:
    """Create a geometry of the given type from the content of its parentheses."""
    match geometry_type, body:
        case "POINT", [point]:
            return Point(*_point(point))
        case "LINESTRING", _:
            return LineString(_points(body))
        case "LINEARRING", _:
            return LinearRing(_points(body))
        case "POLYGON", _:
            shell, holes = _polygon(body)
            return Polygon(shell=shell, holes=holes)
        case "MULTIPOINT", _:
            return MultiPoint([_multipoint_member(member) for member in body])
        case "MULTILINESTRING", _:
            return MultiLineString([_ring(member) for member in body])
        case "MULTIPOLYGON", _:
            return MultiPolygon([_multipolygon_member(member) for member in body])
        case "GEOMETRYCOLLECTION", _:
            return GeometryCollection(
                [cast("Geometry", _geometry(member)) for member in body],
            )
        case _:
            msg = f"Wrong number of elements for {geometry_type}"
            raise WKTParserError(msg)


def _check_three_coordinates(group: _Group) -> None:
    """Check that every point in the group and its subgroups has three numbers."""
    for item in group:
        subgroups = [part for part in item if isinstance(part, list)]
        for subgroup in subgroups:
            _check_three_coordinates(subgroup)
        if not subgroups and len(item) != 3:  # noqa: PLR2004
            msg = "Z requires three coordinates for every point"
            raise WKTParserError(msg)


def _geometry(item: "list[str | _Group]") -> Geometry | GeometryCollection:
    """Create a geometry from a type tag followed by a group."""
    match item:
        case [*words, list(body)] if tag := _TYPE_TAG.fullmatch(
            " ".join(map(str, words)),
        ):
            if tag["dimension"] in {"M", "ZM"}:
                msg = "M values are not supported"
                raise WKTParserError(msg)
            if tag["dimension"] == "Z":
                _check_three_coordinates(body)
            return _construct(tag["type"], body)
        case _:
            msg = "Expected a geometry type followed by parentheses"
            raise WKTParserError(msg)


def _single_geometry(text: str) -> Geometry | GeometryCollection:
    match _parse_groups(text):
        case [item]:
            return _geometry(item)
        case _:
            msg = "Expected a single geometry"
            raise WKTParserError(msg)


def from_wkt(geo_str: str) -> Geometry | GeometryCollection | None:
    """Create a geometry from its WKT representation."""
    wkt = geo_str.upper().strip()
    wkt = " ".join(line.strip() for line in wkt.splitlines())
    try:
        return _single_geometry(_SRID.sub("", wkt))
    except (
        WKTParserError,
        DimensionError,
        TypeError,
        OverflowError,
        RecursionError,
    ) as exc:
        msg = f"Cannot parse {wkt}: {exc}"
        raise WKTParserError(msg) from exc


def _empty_geometry(
    context: GeoType | GeoCollectionType,
) -> Geometry | GeometryCollection | None:
    if isinstance(context, GeometryCollection) and context.is_empty:
        return GeometryCollection(())
    if isinstance(context, Point) and context.is_empty:
        return type(context)(math.nan, math.nan)
    if (
        isinstance(
            context,
            (
                LineString,
                LinearRing,
                Polygon,
                MultiPoint,
                MultiLineString,
                MultiPolygon,
            ),
        )
        and context.is_empty
    ):
        return type(context)(())
    return None


def _drop_z(point: PointType) -> PointType:
    x, y, *_ = point
    return (x, y)


def _add_z(point: PointType, z: float) -> PointType:
    x, y, *rest = point
    return (x, y, rest[0] if rest else z)


_P = ParamSpec("_P")
_R = TypeVar("_R")


def _accept_context(func: Callable[_P, _R]) -> Callable[_P, _R]:
    """Accept the old context keyword for a factory's geometry argument."""

    @wraps(func)
    def wrapper(*args: _P.args, **kwargs: _P.kwargs) -> _R:
        if "context" in kwargs:
            if args or "geometry" in kwargs:
                name = wrapper.__name__
                msg = f"{name}() got multiple values for argument 'geometry'"
                raise TypeError(msg)
            keywords = cast("dict[str, object]", kwargs)
            keywords["geometry"] = keywords.pop("context")
            warnings.warn(
                "The 'context' keyword is deprecated. Use 'geometry' instead.",
                DeprecationWarning,
                stacklevel=2,
            )
        return func(*args, **kwargs)

    return wrapper


@_accept_context
def force_2d(
    geometry: GeoType | GeoCollectionType,
) -> Geometry | GeometryCollection:
    """
    Force the dimensionality of a geometry to 2D.

    >>> force_2d(Point(0, 0, 1))
    Point(0, 0)
    >>> force_2d(Point(0, 0))
    Point(0, 0)
    >>> force_2d(LineString([(0, 0, 0), (0, 1, 1), (1, 1, 2)]))
    LineString(((0, 0), (0, 1), (1, 1)))
    """
    if (empty := _empty_geometry(geometry)) is not None:
        return empty
    return shape(map_geo_interface(mapping(geometry), _drop_z))


@_accept_context
def force_3d(
    geometry: GeoType | GeoCollectionType,
    z: float = 0,
) -> Geometry | GeometryCollection:
    """
    Force the dimensionality of a geometry to 3D.

    Existing z values are preserved; only coordinates without a z value get ``z``.

    >>> force_3d(Point(0, 0))
    Point(0, 0, 0)
    >>> force_3d(Point(0, 0), 1)
    Point(0, 0, 1)
    >>> force_3d(Point(0, 0, 0))
    Point(0, 0, 0)
    >>> force_3d(Point(0, 0, 5), 1)
    Point(0, 0, 5)
    >>> force_3d(LineString([(0, 0), (0, 1), (1, 1)]))
    LineString(((0, 0, 0), (0, 1, 0), (1, 1, 0)))
    """
    if (empty := _empty_geometry(geometry)) is not None:
        return empty
    return shape(map_geo_interface(mapping(geometry), partial(_add_z, z=z)))


__all__ = [
    "box",
    "force_2d",
    "force_3d",
    "from_wkt",
    "mapping",
    "orient",
    "shape",
]
