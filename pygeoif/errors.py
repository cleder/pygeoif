"""Shapely-compatible exception names for pygeoif."""

from pygeoif.exceptions import DimensionError
from pygeoif.exceptions import GeometryError as GEOSException
from pygeoif.exceptions import ShapelyError

__all__ = ["DimensionError", "GEOSException", "ShapelyError"]
