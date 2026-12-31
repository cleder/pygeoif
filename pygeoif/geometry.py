#
#   Copyright (C) 2012 -2024  Christian Ledermann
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
# file deepcode ignore inconsistent~equality: Python 3 only
"""Geometries in pure Python."""

import math
import warnings
from collections.abc import Callable
from collections.abc import Hashable
from collections.abc import Iterable
from collections.abc import Iterator
from collections.abc import Sequence
from types import EllipsisType
from typing import Any
from typing import NoReturn
from typing import TypeVar
from typing import Union
from typing import cast
from typing import overload

from typing_extensions import override

from pygeoif.coordinates import line_points
from pygeoif.coordinates import normalise_point
from pygeoif.coordinates import point_values
from pygeoif.coordinates import polygon_rings
from pygeoif.coordinates import unpacked
from pygeoif.exceptions import DimensionError
from pygeoif.functions import centroid
from pygeoif.functions import compare_coordinates
from pygeoif.functions import compare_geo_interface
from pygeoif.functions import convex_hull
from pygeoif.functions import ring_direction
from pygeoif.functions import signed_area
from pygeoif.types import Bounds
from pygeoif.types import GeoCollectionInterface
from pygeoif.types import GeoCollectionType
from pygeoif.types import GeoInterface
from pygeoif.types import GeomType
from pygeoif.types import GeoType
from pygeoif.types import LineInputType
from pygeoif.types import LineType
from pygeoif.types import Point2D
from pygeoif.types import PointInputType
from pygeoif.types import PointType
from pygeoif.types import PolygonInputType
from pygeoif.types import PolygonType

_G = TypeVar("_G", bound="_Geometry")


def _unique_by(geoms: Iterable[_G], key: Callable[[_G], Hashable]) -> Iterable[_G]:
    """
    Remove geometries with the same key, keeping the order of first appearance.

    The key is taken from the geometry as it was built, so that it can not differ
    from what the constructors make of their input.
    """
    unique: dict[Hashable, _G] = {}
    for geom in geoms:
        unique.setdefault(key(geom), geom)
    return unique.values()


def _polygon_key(polygon: "Polygon") -> Hashable:
    # not Polygon.coords, which tells empty holes apart from no holes
    rings = (polygon.exterior, *polygon.interiors)
    return tuple(ring.coords for ring in rings)


class _Geometry:
    """Base Class for geometry objects."""

    __slots__ = ("_geoms",)

    _geoms: Sequence[Any]

    def __setattr__(self, *args: Any) -> NoReturn:  # noqa: ANN401
        msg = f"Attributes of {self.__class__.__name__} cannot be changed"
        raise AttributeError(
            msg,
        )

    def __delattr__(self, *args: Any) -> NoReturn:  # noqa: ANN401
        msg = f"Attributes of {self.__class__.__name__} cannot be deleted"
        raise AttributeError(
            msg,
        )

    @override
    def __getstate__(self) -> object:
        """Explicitly opt in to pickling slots with protocols 0 and 1."""
        return object.__getstate__(self)

    def __setstate__(
        self,
        state: dict[str, Any] | tuple[dict[str, Any] | None, dict[str, Any] | None],
    ) -> None:
        """Restore a copied or unpickled geometry without using __setattr__."""
        # the state is a plain dict if no slot is set or a subclass returns one
        attributes, slots = state if isinstance(state, tuple) else (state, {})
        if attributes:
            self.__dict__.update(attributes)
        for name, value in (slots or {}).items():
            object.__setattr__(self, name, value)

    def __str__(self) -> str:
        return self.wkt

    def __eq__(self, other: object) -> bool:
        """
        Check if the geometry objects have the same coordinates and type.

        Empty geometries are always considered as not equal.
        """
        try:
            other_geo = cast("Any", other).__geo_interface__
        except AttributeError:
            return False
        try:
            my_geo = self.__geo_interface__
            if "coordinates" not in my_geo or "coordinates" not in other_geo:
                return False
            return all(
                (
                    not self.is_empty,
                    my_geo["type"] == other_geo.get("type"),
                    compare_coordinates(
                        coords=my_geo["coordinates"],
                        other=other_geo.get("coordinates"),
                    ),
                ),
            )
        except (KeyError, TypeError, AttributeError):
            return False

    def __bool__(self) -> bool:
        return self.is_empty is False

    @property
    def bounds(self) -> Bounds | tuple[()]:
        """
        Return minimum bounding region (min x, min y, max x, max y).

        An empty geometry returns an empty tuple.
        """
        return () if self.is_empty else self._get_bounds()

    @property
    def convex_hull(self) -> Union["Point", "LineString", "Polygon"] | None:
        """
        Return the Convex Hull.

        Returns a representation of the smallest convex Polygon containing
        all the points in the object unless the number of points in the object
        is fewer than three.
        For two points, the convex hull collapses to a LineString;
        for 1, to a Point.
        """
        if self.has_z:
            warnings.warn(
                "The convex Hull will only return the projection to"
                " 2 dimensions xy coordinates",
                stacklevel=2,
            )

        hull = convex_hull(self._prepare_hull())
        if len(hull) == 0:
            return None
        if len(hull) == 1:
            return Point(*hull[0])
        return LineString(hull) if len(hull) == 2 else Polygon(hull)  # noqa: PLR2004

    @property
    def geom_type(self) -> str:
        """Return a string specifying the Geometry Type of the object."""
        return self.__class__.__name__

    @property
    def has_z(self) -> bool | None:
        """
        Return True if the geometry's coordinate sequence(s) have z values.

        Return None if the geometry is empty.
        """
        msg = "Must be implemented by subclass"
        raise NotImplementedError(msg)

    @property
    def is_empty(self) -> bool:
        """Return if this geometry is empty."""
        msg = "Must be implemented by subclass"
        raise NotImplementedError(msg)

    @property
    def wkt(self) -> str:
        """Return the Well Known Text representation of the object."""
        if self.is_empty:
            return f"{self._wkt_type} EMPTY"
        return f"{self._wkt_type}{self._wkt_inset}({self._wkt_coords})"

    @property
    def __geo_interface__(self) -> GeoInterface | GeoCollectionInterface:
        if self.is_empty:
            msg = "Empty Geometry"
            raise AttributeError(msg)
        return {
            "type": cast("GeomType", self.geom_type),
            "bbox": cast("Bounds", self.bounds),
            "coordinates": (),
        }

    @property
    def _wkt_coords(self) -> str:
        msg = "Must be implemented by subclass"
        raise NotImplementedError(msg)

    @property
    def _wkt_inset(self) -> str:
        """Return Z if every point is 3 dimensional, otherwise a blank."""
        return " Z " if self._all_z else " "

    @property
    def _all_z(self) -> bool:
        """Return True if every point of the geometry has a z value."""
        return bool(self.has_z)

    @property
    def _wkt_type(self) -> str:
        """Return the WKT name of the geometry."""
        return self.__class__.__name__.upper()

    @classmethod
    def _check_dict(cls, geo_interface: GeoInterface) -> None:
        if geo_interface["type"] != cls.__name__:
            msg = f"You cannot assign {geo_interface['type']} to {cls.__name__}"
            raise ValueError(
                msg,
            )

    @classmethod
    def _from_dict(cls, geo_interface: GeoInterface) -> "_Geometry":
        cls._check_dict(geo_interface)
        msg = "Must be implemented by subclass"
        raise NotImplementedError(msg)

    @classmethod
    def _from_interface(cls, obj: GeoType) -> "_Geometry":
        return cls._from_dict(cast("GeoInterface", obj.__geo_interface__))

    def _prepare_hull(self) -> Iterable[Point2D]:
        msg = "Must be implemented by subclass"
        raise NotImplementedError(msg)

    def _get_bounds(self) -> Bounds:
        msg = "Must be implemented by subclass"
        raise NotImplementedError(msg)


class Point(_Geometry):
    """
    A zero dimensional geometry.

    A point has zero length and zero area.

    Attributes:
    ----------
    x, y, z : float
        Coordinate values

    Example:
    -------
      >>> p = Point(1.0, -1.0)
      >>> print p
      POINT (1.0 -1.0)
      >>> p.y
      -1.0
      >>> p.x
      1.0

    """

    @overload
    def __init__(self, x: float, y: float, z: float | None = None) -> None: ...

    @overload
    def __init__(self, x: "Point | tuple[float, ...] | list[float]") -> None: ...

    def __init__(
        self,
        x: "float | Point | tuple[float, ...] | list[float]",
        y: float | EllipsisType | None = ...,
        z: float | None = None,
    ) -> None:
        """
        Initialize a Point.

        Parameters
        ----------
        2 or 3 coordinate parameters: x, y, [z] : float
            Easting, northing, and elevation.
            Alternatively a single Point or sequence of these values.

        """
        if y is Ellipsis:
            if z is not None:
                msg = "z can not be combined with a single point argument"
                raise TypeError(msg)
            x, y, *rest = point_values(x)
            z = rest[0] if rest else None
        geoms = (x, y, z) if z is not None else (x, y)
        object.__setattr__(
            self,
            "_geoms",
            geoms,
        )

    def __repr__(self) -> str:
        """Return the representation."""
        if self.is_empty:
            return f"{self.geom_type}()"
        return f"{self.geom_type}{self._geoms}"

    @property
    @override
    def is_empty(self) -> bool:
        """
        Return if this geometry is empty.

        A Point is considered empty when it has no valid coordinates.
        """
        return any(coord is None or math.isnan(coord) for coord in self._geoms)

    @property
    def x(self) -> float:
        """Return x coordinate."""
        return cast("float", self._geoms[0])

    @property
    def y(self) -> float:
        """Return y coordinate."""
        return cast("float", self._geoms[1])

    @property
    def z(self) -> float | None:
        """Return z coordinate."""
        if self.has_z:
            return cast("tuple[float, float, float]", self._geoms)[2]
        msg = f"The {self!r} geometry does not have z values"
        raise DimensionError(msg)

    @property
    def coords(self) -> tuple[PointType] | tuple[()]:
        """Return the geometry coordinates."""
        if self.is_empty:
            return ()
        point: PointType = cast("PointType", tuple(self._geoms))
        return (point,)

    @property
    @override
    def has_z(self) -> bool:
        """Return True if the geometry's coordinate sequence(s) have z values."""
        return len(self._geoms) == 3  # noqa: PLR2004

    @property
    @override
    def _wkt_coords(self) -> str:
        return " ".join(str(coordinate) for coordinate in self._geoms)

    @property
    @override
    def __geo_interface__(self) -> GeoInterface:
        """Return the geo interface."""
        geo_interface = cast("GeoInterface", super().__geo_interface__)
        geo_interface["coordinates"] = cast("PointType", tuple(self._geoms))
        return geo_interface

    @classmethod
    def from_coordinates(cls, coordinates: Sequence[PointType]) -> "Point":
        """Construct a point from coordinates."""
        return cls(*unpacked(coordinates[0]))

    @classmethod
    @override
    def _from_dict(cls, geo_interface: GeoInterface) -> "Point":
        cls._check_dict(geo_interface)
        coordinates = cast("Sequence[float]", geo_interface["coordinates"])
        return cls(*unpacked(coordinates))

    @override
    def _get_bounds(self) -> Bounds:
        return self.x, self.y, self.x, self.y

    @override
    def _prepare_hull(self) -> Iterable[Point2D]:
        return ((self.x, self.y),)


class LineString(_Geometry):
    """
    A one-dimensional figure comprising one or more line segments.

    A LineString has non-zero length and zero area. It may approximate a curve
    and need not be straight. Unlike a LinearRing, a LineString is not closed.

    Attributes
    ----------
    geoms : sequence
        A sequence of Points

    """

    def __init__(self, coordinates: LineInputType) -> None:
        """
        Initialize a Linestring.

        Parameters
        ----------
        coordinates : sequence
            A sequence of (x, y [,z]) numeric coordinate pairs or triples

        Example
        -------
        Create a line with two segments

          >>> a = LineString([(0, 0), (1, 0), (1, 1)])

        """
        object.__setattr__(self, "_geoms", self._set_geoms(coordinates))

    def __repr__(self) -> str:
        """Return the representation."""
        return f"{self.geom_type}({self.coords})"

    @property
    def geoms(self) -> tuple[Point, ...]:
        """Return the underlying geometries."""
        return cast("tuple[Point, ...]", self._geoms)

    @property
    def coords(self) -> LineType:
        """Return the geometry coordinates."""
        coordinates = tuple(
            point.coords[0]  # zuban: ignore
            for point in self._geoms
            if point.coords
        )
        return cast("LineType", coordinates)

    @property
    @override
    def is_empty(self) -> bool:
        """
        Return if this geometry is empty.

        A Linestring is considered empty when it has no points.
        """
        return len(self._geoms) == 0

    @property
    @override
    def has_z(self) -> bool | None:
        """Return True if the geometry's coordinate sequence(s) have z values."""
        return self._geoms[0].has_z if self._geoms else None

    @property
    @override
    def _wkt_coords(self) -> str:
        return ", ".join(point._wkt_coords for point in self._geoms)  # noqa: SLF001

    @property
    @override
    def __geo_interface__(self) -> GeoInterface:
        """Return the geo interface."""
        geo_interface = cast("GeoInterface", super().__geo_interface__)
        geo_interface["coordinates"] = self.coords
        return geo_interface

    @classmethod
    def from_coordinates(cls, coordinates: LineType) -> "LineString":
        """Construct a linestring from coordinates."""
        return cls(coordinates)

    @classmethod
    def from_points(cls, *args: Point) -> "LineString":
        """Create a linestring from points."""
        coordinates = tuple(
            point.coords[0]  # zuban: ignore
            for point in args
            if point.coords
        )
        return cls(cast("LineType", coordinates))

    @classmethod
    @override
    def _from_dict(cls, geo_interface: GeoInterface) -> "LineString":
        cls._check_dict(geo_interface)
        return cls(cast("LineType", geo_interface["coordinates"]))

    @staticmethod
    def _set_geoms(coordinates: LineInputType) -> tuple[Point, ...]:
        points = (Point(*unpacked(coord)) for coord in line_points(coordinates))
        return tuple(point for point in points if point)

    @override
    def _get_bounds(self) -> Bounds:
        """Return the X-Y bounding box."""
        xy = list(zip(*((p.x, p.y) for p in self._geoms), strict=True))
        return (
            min(xy[0]),
            min(xy[1]),
            max(xy[0]),
            max(xy[1]),
        )

    @override
    def _prepare_hull(self) -> Iterable[Point2D]:
        return ((pt.x, pt.y) for pt in self._geoms)


class LinearRing(LineString):
    """
    A closed one-dimensional geometry comprising one or more line segments.

    A LinearRing that crosses itself or touches itself at a single point is
    invalid and operations on it may fail.

    A Linear Ring is self closing
    """

    def __init__(self, coordinates: LineInputType) -> None:
        """
        Initialize a LinearRing.

        Args:
        ----
            coordinates (Sequence):
                A sequence of (x, y [,z]) numeric coordinate pairs or triples

        """
        super().__init__(coordinates)
        if not self.is_empty and self._geoms[0].coords != self._geoms[-1].coords:
            object.__setattr__(self, "_geoms", (*self._geoms, self._geoms[0]))

    @property
    def centroid(self) -> Point | None:
        """Return the centroid of the ring."""
        if self.has_z:
            msg = "Centeroid is only implemented for 2D coordinates"
            raise DimensionError(msg)

        cent, area = centroid(self.coords)
        if any(math.isnan(coord) for coord in cent):
            return None
        return (
            Point(x=cent[0], y=cent[1])
            if math.isclose(a=area, b=signed_area(self.coords))
            else None
        )

    @property
    def is_ccw(self) -> bool:
        """Return True if the ring is oriented counter clock-wise."""
        return ring_direction(self.coords) >= 0


class Polygon(_Geometry):
    """
    A two-dimensional figure bounded by a linear ring.

    A polygon has a non-zero area. It may have one or more negative-space
    "holes" which are also bounded by linear rings. If any rings cross each
    other, the geometry is invalid and operations on it may fail.

    Attributes
    ----------
    exterior : LinearRing
        The ring which bounds the positive space of the polygon.
    interiors : sequence
        A sequence of rings which bound all existing holes.

    """

    def __init__(
        self,
        shell: LineInputType,
        holes: Sequence[LineInputType] | None = None,
    ) -> None:
        """
        Initialize the polygon.

        Parameters
        ----------
        shell : sequence
            A sequence of (x, y [,z]) numeric coordinate pairs or triples
        holes : sequence
            A sequence of objects which satisfy the same requirements as the
            shell parameters above

        Example
        -------
        Create a square polygon with no holes

          >>> coords = ((0., 0.), (0., 1.), (1., 1.), (1., 0.), (0., 0.))
          >>> polygon = Polygon(coords)

        """
        interiors = tuple(LinearRing(hole) for hole in holes) if holes else ()
        exterior = LinearRing(shell)
        object.__setattr__(self, "_geoms", (exterior, interiors))

    def __repr__(self) -> str:
        """Return the representation."""
        return f"{self.geom_type}{self._coords}"

    @property
    def exterior(self) -> LinearRing:
        """Return the exterior Linear Ring of the polygon."""
        return cast("LinearRing", self._geoms[0])

    @property
    def interiors(self) -> Iterator[LinearRing]:
        """Interiors (Holes) of the polygon."""
        yield from (interior for interior in self._geoms[1] if interior)

    @property
    @override
    def is_empty(self) -> bool:
        """
        Return if this geometry is empty.

        A polygon is empty when it does not have an exterior.
        """
        return self.exterior.is_empty

    @property
    def coords(self) -> PolygonType:
        """
        Return Coordinates of the Polygon.

        Note that this is not implemented in Shapely.
        """
        return self._coords

    @property
    def _coords(self) -> PolygonType:
        if self._geoms[1]:
            return cast(
                "PolygonType",
                (
                    self.exterior.coords,
                    tuple(interior.coords for interior in self.interiors if interior),
                ),
            )
        return cast("PolygonType", (self.exterior.coords,))

    @property
    @override
    def has_z(self) -> bool | None:
        """Return True if the geometry's coordinate sequence(s) have z values."""
        return self.exterior.has_z

    @property
    @override
    def _all_z(self) -> bool:
        rings = (self.exterior, *self.interiors)
        return all(ring.has_z for ring in rings)

    @property
    @override
    def _wkt_coords(self) -> str:
        ec = self.exterior._wkt_coords  # noqa: SLF001
        ic = "".join(
            f",({interior._wkt_coords})"  # noqa: SLF001
            for interior in self.interiors
        )
        return f"({ec}){ic}"

    @property
    @override
    def __geo_interface__(self) -> GeoInterface:
        """Return the geo interface."""
        geo_interface = cast("GeoInterface", super().__geo_interface__)
        coords = (self.exterior.coords, *tuple(hole.coords for hole in self.interiors))
        geo_interface["coordinates"] = coords
        return geo_interface

    @classmethod
    def from_coordinates(cls, coordinates: PolygonType) -> "Polygon":
        """Construct a linestring from coordinates."""
        return cls(*cast("tuple[LineType, Sequence[LineType]]", coordinates))

    @classmethod
    def from_linear_rings(cls, shell: LinearRing, *args: LinearRing) -> "Polygon":
        """Construct a Polygon from linear rings."""
        return cls(
            shell=shell.coords,
            holes=tuple(lr.coords for lr in args),
        )

    @classmethod
    @override
    def _from_dict(cls, geo_interface: GeoInterface) -> "Polygon":
        cls._check_dict(geo_interface)
        if not geo_interface["coordinates"]:
            return cls(shell=(), holes=())
        return cls(
            shell=cast("LineType", geo_interface["coordinates"][0]),
            holes=cast("tuple[LineType]", geo_interface["coordinates"][1:]),
        )

    @override
    def _get_bounds(self) -> Bounds:
        return self.exterior._get_bounds()  # noqa: SLF001

    @override
    def _prepare_hull(self) -> Iterable[Point2D]:
        return self.exterior._prepare_hull()  # noqa: SLF001


class _MultiGeometry(_Geometry):
    """
    Heterogeneous collections of geometric objects.

    The collection may be homogeneous (MultiPoint etc.) or heterogeneous.
    Empty geometries are not kept as members.
    """

    @property
    def coords(self) -> NoReturn:
        """
        Raise a NotImplementedError.

        Multi-part geometries do not provide a coordinate sequence.
        """
        msg = "Multi-part geometries do not provide a coordinate sequence"
        raise NotImplementedError(
            msg,
        )

    @property
    @override
    def has_z(self) -> bool | None:
        """Return True if any geometry of the collection have z values."""
        return any(geom.has_z for geom in self.geoms) if self._geoms else None

    @property
    @override
    def _all_z(self) -> bool:
        return bool(self.has_z) and all(geom._all_z for geom in self.geoms)  # noqa: SLF001

    def _set_members(self, geoms: Iterable[_Geometry]) -> None:
        """Keep the geometries which are not empty."""
        object.__setattr__(
            self,
            "_geoms",
            tuple(geom for geom in geoms if not geom.is_empty),
        )

    @property
    def geoms(self) -> Iterator[_Geometry]:
        """Iterate over the geometries."""
        yield from self._geoms

    @property
    @override
    def is_empty(self) -> bool:
        """Return True if the collection has no geometries."""
        return not self._geoms

    @override
    def _get_bounds(self) -> Bounds:
        """Return the X-Y bounding box."""
        geom_bounds = list(
            zip(*(geom.bounds for geom in self.geoms), strict=True),
        )
        return (
            min(geom_bounds[0]),
            min(geom_bounds[1]),
            max(geom_bounds[2]),
            max(geom_bounds[3]),
        )


class MultiPoint(_MultiGeometry):
    """
    A collection of one or more points.

    Attributes
    ----------
    geoms : sequence
        A sequence of Points

    """

    def __init__(self, points: Sequence[PointInputType], unique: bool = False) -> None:
        """
        Create a collection of one or more points.

        Parameters
        ----------
        points : sequence
            A sequence of (x, y [,z]) numeric coordinate pairs or triples.
        unique: boolean,
            when unique is true duplicates will be removed,
            the first occurrence of each is kept, in the original order.

        Example
        -------
        Construct a 2 point collection

          >>> ob = MultiPoint([[0.0, 0.0], [1.0, 2.0]])
          >>> len(ob.geoms)
          2
          >>> type(ob.geoms[0]) == Point
          True

        """
        geoms: Iterable[Point] = (Point(*unpacked(normalise_point(p))) for p in points)
        if unique:
            geoms = _unique_by(geoms, lambda point: point.coords)
        self._set_members(geoms)

    def __len__(self) -> int:
        """Return the number of points in this MultiPoint."""
        return len(self._geoms)

    def __repr__(self) -> str:
        """Return the representation."""
        coordinates = tuple(c for geom in self.geoms for c in geom.coords)
        return f"{self.geom_type}({coordinates})"

    @property
    @override
    def geoms(self) -> Iterator[Point]:
        """Iterate over the points."""
        yield from (cast("Point", p) for p in super().geoms)

    @property
    @override
    def _wkt_coords(self) -> str:
        return ", ".join(
            f"({point._wkt_coords})"  # noqa: SLF001
            for point in self.geoms
        )

    @property
    @override
    def __geo_interface__(self) -> GeoInterface:
        """Return the geo interface."""
        geo_interface = cast("GeoInterface", super().__geo_interface__)
        coordinates = tuple(c for geom in self.geoms for c in geom.coords)
        geo_interface["coordinates"] = cast("Sequence[PointType]", coordinates)
        return geo_interface

    @classmethod
    def from_points(cls, *args: Point, unique: bool = False) -> "MultiPoint":
        """Create a MultiPoint from Points."""
        coordinates = [
            point.coords[0]  # zuban: ignore
            for point in args
            if point.coords
        ]
        return cls(coordinates, unique=unique)

    @classmethod
    @override
    def _from_dict(cls, geo_interface: GeoInterface) -> "MultiPoint":
        cls._check_dict(geo_interface)
        return cls(cast("Sequence[PointType]", geo_interface["coordinates"]))

    @override
    def _prepare_hull(self) -> Iterable[Point2D]:
        return ((pt.x, pt.y) for pt in self.geoms)


class MultiLineString(_MultiGeometry):
    """
    A collection of one or more line strings.

    A MultiLineString has non-zero length and zero area.

    Attributes
    ----------
    geoms : sequence
        A sequence of LineStrings

    """

    def __init__(self, lines: Sequence[LineInputType], unique: bool = False) -> None:
        """
        Initialize the MultiLineString.

        Parameters
        ----------
        lines : sequence
            A sequence of line-like coordinate sequences.
        unique: boolean,
            when unique is true duplicates will be removed,
            the first occurrence of each is kept, in the original order.

        Example
        -------
        Construct a collection containing one line string.

          >>> lines = MultiLineString( [[[0.0, 0.0], [1.0, 2.0]]] )

        """
        geoms: Iterable[LineString] = (LineString(line) for line in lines)
        if unique:
            geoms = _unique_by(geoms, lambda line: line.coords)
        self._set_members(geoms)

    def __len__(self) -> int:
        """Return the number of lines in the collection."""
        return len(self._geoms)

    def __repr__(self) -> str:
        """Return the representation."""
        return f"{self.geom_type}({tuple(geom.coords for geom in self.geoms)})"

    @property
    @override
    def geoms(self) -> Iterator[LineString]:
        """Iterate over the points."""
        yield from (cast("LineString", line) for line in super().geoms)

    @property
    @override
    def _wkt_coords(self) -> str:
        return ",".join(
            f"({linestring._wkt_coords})"  # noqa: SLF001
            for linestring in self.geoms
        )

    @property
    @override
    def __geo_interface__(self) -> GeoInterface:
        """Return the geo interface."""
        geo_interface = cast("GeoInterface", super().__geo_interface__)
        coordinates = tuple(geom.coords for geom in self.geoms)
        geo_interface["coordinates"] = cast("Sequence[LineType]", coordinates)
        return geo_interface

    @classmethod
    def from_linestrings(
        cls,
        *args: LineString,
        unique: bool = False,
    ) -> "MultiLineString":
        """Create a MultiLineString from LineStrings."""
        return cls([line.coords for line in args], unique=unique)

    @classmethod
    @override
    def _from_dict(cls, geo_interface: GeoInterface) -> "MultiLineString":
        cls._check_dict(geo_interface)
        return cls(cast("Sequence[LineType]", geo_interface["coordinates"]))

    @override
    def _prepare_hull(self) -> Iterable[Point2D]:
        for geom in self.geoms:
            yield from geom._prepare_hull()  # noqa: SLF001


class MultiPolygon(_MultiGeometry):
    """
    A collection of one or more polygons.

    If component polygons overlap the collection is `invalid` and some
    operations on it may fail.

    Attributes
    ----------
    geoms : sequence
        A sequence of `Polygon` instances

    """

    def __init__(
        self,
        polygons: Sequence[PolygonInputType],
        unique: bool = False,
    ) -> None:
        """
        Initialize a Multipolygon.

        Parameters
        ----------
        polygons : sequence
            A sequence of (shell, holes) tuples where shell is the sequence
            representation of a linear ring and holes is
            a sequence of such linear rings
        unique: boolean,
            when unique is true duplicates will be removed,
            the first occurrence of each is kept, in the original order.


        Example
        -------
        Construct a collection from a sequence of coordinate tuples

          >>> ob = MultiPolygon([
          ...     (
          ...     ((0.0, 0.0), (0.0, 1.0), (1.0, 1.0), (1.0, 0.0)),
          ...     [((0.1, 0.1), (0.1, 0.2), (0.2, 0.2), (0.2, 0.1))]
          ...)
          ...])
          >>> len(ob.geoms)
          1
          >>> type(ob.geoms[0]) == Polygon
          True

        """
        rings = (polygon_rings(polygon) for polygon in polygons)
        geoms: Iterable[Polygon] = (
            Polygon(shell=shell, holes=holes) for shell, holes in rings
        )
        if unique:
            geoms = _unique_by(geoms, _polygon_key)
        self._set_members(geoms)

    def __len__(self) -> int:
        """Return the number of polygons in the collection."""
        return len(self._geoms)

    def __repr__(self) -> str:
        """Return the representation."""
        coords = tuple(poly._coords for poly in self.geoms)  # noqa: SLF001
        return f"{self.geom_type}({coords})"

    @property
    @override
    def geoms(self) -> Iterator[Polygon]:
        """Iterate over the points."""
        yield from (cast("Polygon", p) for p in super().geoms)

    @property
    @override
    def _wkt_coords(self) -> str:
        return ",".join(f"({poly._wkt_coords})" for poly in self.geoms)  # noqa: SLF001

    @property
    @override
    def __geo_interface__(self) -> GeoInterface:
        """Return the geo interface."""
        geo_interface = cast("GeoInterface", super().__geo_interface__)
        coords = tuple(
            (geom.exterior.coords, *tuple(hole.coords for hole in geom.interiors))
            for geom in self.geoms
        )
        geo_interface["coordinates"] = coords
        return geo_interface

    @classmethod
    def from_polygons(cls, *args: Polygon, unique: bool = False) -> "MultiPolygon":
        """Create a MultiPolygon from Polygons."""
        return cls([poly._coords for poly in args], unique=unique)  # noqa: SLF001

    @classmethod
    @override
    def _from_dict(cls, geo_interface: GeoInterface) -> "MultiPolygon":
        cls._check_dict(geo_interface)
        polygons = cast("Sequence[PolygonType]", geo_interface["coordinates"])
        coords = tuple((poly[0], poly[1:]) for poly in polygons)
        return cls(cast("Sequence[PolygonType]", coords))

    @override
    def _prepare_hull(self) -> Iterable[Point2D]:
        for geom in self.geoms:
            yield from geom._prepare_hull()  # noqa: SLF001


Geometry = (
    Point
    | LineString
    | LinearRing
    | Polygon
    | MultiPoint
    | MultiLineString
    | MultiPolygon
)


class GeometryCollection(_MultiGeometry):
    """
    A heterogenous collection of geometries.

    Attributes:
    ----------
    geoms : sequence
        A sequence of geometry instances

    Please note:
    GEOMETRYCOLLECTION isn't supported by the Shapefile format. And this sub-
    class isn't generally supported by ordinary GIS sw (viewers and so on). So
    it's very rarely used in the real GIS professional world.

    Example:
    -------
    Initialize Geometries and construct a GeometryCollection

    >>> from pygeoif import geometry
    >>> p = geometry.Point(1.0, -1.0)
    >>> p2 = geometry.Point(1.0, -1.0)
    >>> geoms = [p, p2]
    >>> c = geometry.GeometryCollection(geoms)
    >>> c.__geo_interface__
    {'type': 'GeometryCollection',
    'geometries': [{'type': 'Point', 'coordinates': (1.0, -1.0)},
    {'type': 'Point', 'coordinates': (1.0, -1.0)}]}

    """

    def __init__(
        self,
        geometries: Iterable[Union[Geometry, "GeometryCollection"]],
    ) -> None:
        """
        Initialize the MultiGeometry with Geometries.

        Args:
        ----
            geometries (Iterable[Geometry]

        """
        object.__setattr__(self, "_geoms", tuple(geom for geom in geometries if geom))

    @override
    def __eq__(self, other: object) -> bool:
        """
        Return equality between collections.

        Types and coordinates from all contained geometries must be equal.
        """
        try:
            other_geo = cast("Any", other).__geo_interface__
        except AttributeError:
            return False
        try:
            if self.is_empty:
                return False
            if other_geo.get("type") != "GeometryCollection":
                return False
            if len(other_geo.get("geometries", [])) != len(self._geoms):
                return False
        except (AttributeError, TypeError, KeyError):
            return False
        return compare_geo_interface(
            first=self.__geo_interface__,
            second=cast("GeoCollectionInterface", other_geo),
        )

    def __len__(self) -> int:
        """
        Length of the collection.

        Returns
        -------
            int: Number of geometries in the collection.

        """
        return len(self._geoms)

    def __repr__(self) -> str:
        """Return the representation."""
        return f"{self.geom_type}({tuple(self.geoms)})"

    @property
    @override
    def _wkt_coords(self) -> str:
        return ", ".join(geom.wkt for geom in self.geoms)

    @property
    @override
    def __geo_interface__(self) -> GeoCollectionInterface:
        """Return the geo interface of the collection."""
        return {
            "type": "GeometryCollection",
            "geometries": tuple(geom.__geo_interface__ for geom in self.geoms),
        }

    @override
    def _prepare_hull(self) -> Iterable[Point2D]:
        for geom in self.geoms:
            yield from geom._prepare_hull()  # noqa: SLF001


def box(
    minx: float,
    miny: float,
    maxx: float,
    maxy: float,
    ccw: bool = True,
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
        return constructor._from_dict(  # noqa: SLF001  # zuban: ignore
            cast("GeoInterface", geometry),
        )
    if geometry["type"] == "GeometryCollection":
        members = cast("dict[str, Any]", geometry)
        geometries = [shape(fi) for fi in members["geometries"]]
        return GeometryCollection(geometries)
    msg = f"[{geometry['type']} is not implemented"
    raise NotImplementedError(msg)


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


__all__ = [
    "Geometry",
    "GeometryCollection",
    "LineString",
    "LinearRing",
    "MultiLineString",
    "MultiPoint",
    "MultiPolygon",
    "Point",
    "Polygon",
    "box",
    "mapping",
    "shape",
]
