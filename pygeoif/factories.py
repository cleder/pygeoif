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
from re import Pattern
from typing import TYPE_CHECKING
from typing import Any
from typing import TypeAlias
from typing import cast

from pygeoif.coordinates import num
from pygeoif.exceptions import DimensionError
from pygeoif.exceptions import WKTParserError
from pygeoif.functions import move_geo_interface
from pygeoif.functions import signed_area
from pygeoif.geometry import Geometry
from pygeoif.geometry import GeometryCollection
from pygeoif.geometry import LinearRing
from pygeoif.geometry import LineString
from pygeoif.geometry import MultiLineString
from pygeoif.geometry import MultiPoint
from pygeoif.geometry import MultiPolygon
from pygeoif.geometry import Point
from pygeoif.geometry import Polygon
from pygeoif.types import CoordinatesType
from pygeoif.types import GeoCollectionInterface
from pygeoif.types import GeoCollectionType
from pygeoif.types import GeoInterface
from pygeoif.types import GeoType
from pygeoif.types import LineType
from pygeoif.types import MultiCoordinatesType
from pygeoif.types import PointType
from pygeoif.types import PolygonType

if TYPE_CHECKING:
    from collections.abc import Iterable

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
    return ring if signed_area(ring) / s >= 0 else ring[::-1]


def orient(polygon: Polygon, ccw: bool = True) -> Polygon:  # noqa: FBT001, FBT002
    """
    Return a polygon with exteriors and interiors in the right orientation.

    if ccw is True than the exterior will be in counterclockwise orientation
    and the interiors will be in clockwise orientation, or
    the other way round when ccw is False.
    """
    shell = get_oriented_ring(polygon.exterior.coords, ccw)
    ccw = not ccw  # flip orientation for holes
    holes = [get_oriented_ring(ring.coords, ccw) for ring in polygon.interiors]
    return Polygon(shell=shell, holes=holes)


def box(
    minx: float,
    miny: float,
    maxx: float,
    maxy: float,
    ccw: bool = True,  # noqa: FBT001, FBT002
) -> Polygon:
    """Return a rectangular polygon with configurable normal vector."""
    coords = [(maxx, miny), (maxx, maxy), (minx, maxy), (minx, miny)]
    if not ccw:
        coords.reverse()
    return Polygon(coords)


def shape(
    context: GeoType | GeoCollectionType | GeoInterface | GeoCollectionInterface,
) -> Geometry | GeometryCollection:
    """
    Return a new geometry with coordinates *copied* from the context.

    Changes to the original context will not be reflected in the
    geometry object.

    Parameters
    ----------
    context :
        a GeoJSON-like dict, which provides a "type" member describing the type
        of the geometry and "coordinates" member providing a list of coordinates,
        or an object which implements __geo_interface__.

    Returns
    -------
    Geometry object
    Example
    -------
    Create a Point from GeoJSON, and then create a copy using __geo_interface__.
    >>> context = {'type': 'Point', 'coordinates': [0, 1]}
    >>> geom = shape(context)
    >>> geom.geom_type == 'Point'
    True
    >>> geom.wkt
    'POINT (0 1)'
    >>> geom2 = shape(geom)
    >>> geom == geom2
    True

    """
    type_map = {
        "Point": Point,
        "LineString": LineString,
        "LinearRing": LinearRing,
        "Polygon": Polygon,
        "MultiPoint": MultiPoint,
        "MultiLineString": MultiLineString,
        "MultiPolygon": MultiPolygon,
    }
    geometry = (
        cast("GeoInterface | GeoCollectionInterface", context)
        if isinstance(context, dict)
        else mapping(cast("GeoType | GeoCollectionType", context))
    )
    if not geometry:  # ty: ignore[redundant-condition]
        msg = (  # zuban: ignore
            "Object does not implement __geo_interface__"
        )
        raise TypeError(msg)

    if constructor := type_map.get(geometry["type"]):
        return constructor._from_dict(  # zuban: ignore
            cast("GeoInterface", geometry),
        )
    if geometry["type"] == "GeometryCollection":
        members = cast("dict[str, Any]", geometry)
        geometries = [shape(fi) for fi in members["geometries"]]
        return GeometryCollection(geometries)
    msg = f"[{geometry['type']} is not implemented"
    raise NotImplementedError(msg)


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


def mapping(
    ob: GeoType | GeoCollectionType,
) -> GeoCollectionInterface | GeoInterface:
    """
    Return a GeoJSON-like mapping.

    Parameters
    ----------
    ob :
        An object which implements __geo_interface__.

    Returns
    -------
    dict
    Example
    -------
    >>> pt = Point(0, 0)
    >>> mapping(pt)
    {'type': 'Point', 'bbox': (0, 0, 0, 0), 'coordinates': (0, 0)}

    """
    return ob.__geo_interface__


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


def force_2d(
    context: GeoType | GeoCollectionType,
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
    if (empty := _empty_geometry(context)) is not None:
        return empty
    geometry = mapping(context)
    return shape(move_geo_interface(geometry, (0, 0)))


def _force_3d_coordinates(
    coordinates: CoordinatesType | MultiCoordinatesType,
    z: float,
) -> CoordinatesType | MultiCoordinatesType:
    if not coordinates:
        return coordinates
    if isinstance(coordinates[0], (int, float)):
        point = cast("PointType", coordinates)
        x, y, *rest = point
        return cast("PointType", (x, y, rest[0] if rest else z))
    return cast(
        "CoordinatesType | MultiCoordinatesType",
        tuple(
            _force_3d_coordinates(
                c,
                z,
            )
            for c in cast(
                "Iterable[CoordinatesType | MultiCoordinatesType]",
                coordinates,
            )
        ),
    )


def _force_3d_geo_interface(
    interface: GeoInterface | GeoCollectionInterface,
    z: float,
) -> GeoInterface | GeoCollectionInterface:
    members = cast("dict[str, Any]", interface)
    if interface["type"] == "GeometryCollection":
        return {
            "type": "GeometryCollection",
            "geometries": tuple(
                _force_3d_geo_interface(g, z) for g in members["geometries"]
            ),
        }
    return {
        "type": interface["type"],
        "coordinates": _force_3d_coordinates(members["coordinates"], z),
    }


def force_3d(
    context: GeoType | GeoCollectionType,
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
    if (empty := _empty_geometry(context)) is not None:
        return empty
    geometry = mapping(context)
    return shape(_force_3d_geo_interface(geometry, z))


__all__ = [
    "box",
    "force_2d",
    "force_3d",
    "from_wkt",
    "mapping",
    "orient",
    "shape",
]
