#
#   Copyright (C) 2012 -2022  Christian Ledermann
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
"""Exceptions for pygeoif."""


class ShapelyError(Exception):
    """Base class for exceptions shared with the Shapely API."""


class GeometryError(ShapelyError):
    """
    Base class for geometry input which cannot be processed.

    Shapely calls this ``GEOSException``, which is its alias in ``pygeoif.errors``.
    """


class DimensionError(ValueError, ShapelyError):
    """Geometries must have 2 or 3 dimensions."""


class WKTParserError(AttributeError, GeometryError):
    """WKT not supported or cannot be parsed."""


class InvalidGeometryError(ValueError):
    """Geometry is not valid."""


__all__ = [
    "DimensionError",
    "GeometryError",
    "InvalidGeometryError",
    "ShapelyError",
    "WKTParserError",
]
