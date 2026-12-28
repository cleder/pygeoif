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
"""
Walk coordinates and geo interfaces, applying a rule to every point.

Callers only say what happens to a point. How coordinates are nested, what counts
as a coordinate value and how geometry collections recurse is known here.
"""

from collections.abc import Callable
from collections.abc import Iterable
from numbers import Number
from typing import Any
from typing import cast

from pygeoif.types import CoordinatesType
from pygeoif.types import GeoCollectionInterface
from pygeoif.types import GeoInterface
from pygeoif.types import MultiCoordinatesType
from pygeoif.types import PointType


def is_coordinate_value(value: object) -> bool:
    """Check whether the value is a single x, y or z value of a point."""
    return isinstance(value, Number)


def map_coordinates(
    coordinates: CoordinatesType | MultiCoordinatesType,
    point_rule: Callable[[PointType], PointType],
) -> CoordinatesType | MultiCoordinatesType:
    """Apply the rule to every point of arbitrarily nested coordinates."""
    if not coordinates:
        return coordinates
    if is_coordinate_value(coordinates[0]):
        return point_rule(cast("PointType", coordinates))
    return cast(
        "CoordinatesType | MultiCoordinatesType",
        tuple(
            map_coordinates(c, point_rule)
            for c in cast(
                "Iterable[CoordinatesType | MultiCoordinatesType]",
                coordinates,
            )
        ),
    )


def map_geo_interface(
    interface: GeoInterface | GeoCollectionInterface,
    point_rule: Callable[[PointType], PointType],
) -> GeoInterface | GeoCollectionInterface:
    """Apply the rule to every point of a geometry or geometry collection."""
    # Index untyped: a missing member must raise KeyError.
    members = cast("dict[str, Any]", interface)
    if interface["type"] == "GeometryCollection":
        return {
            "type": "GeometryCollection",
            "geometries": tuple(
                map_geo_interface(g, point_rule) for g in members["geometries"]
            ),
        }
    return {
        "type": interface["type"],
        "coordinates": map_coordinates(members["coordinates"], point_rule),
    }
