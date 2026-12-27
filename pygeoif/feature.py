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
#
# file deepcode ignore inconsistent~equality: Python 3 only
"""Features."""

import math
from collections.abc import Generator
from collections.abc import Iterable
from collections.abc import Iterator
from collections.abc import Mapping
from collections.abc import Sequence
from collections.abc import Sized
from typing import TYPE_CHECKING
from typing import Any
from typing import cast

from pygeoif.functions import compare_geo_interface
from pygeoif.geometry import Geometry
from pygeoif.geometry import GeometryCollection
from pygeoif.types import Bounds
from pygeoif.types import GeoFeatureCollectionInterface
from pygeoif.types import GeoFeatureInterface

if TYPE_CHECKING:
    from pygeoif.types import GeoCollectionInterface
    from pygeoif.types import GeoInterface


def _external_interface(other: object) -> object:
    """Treat a missing key in an external geo interface as a failed match."""
    try:
        return getattr(other, "__geo_interface__", None)
    except KeyError:
        return None


def feature_geo_interface_equals(
    my_interface: GeoFeatureInterface,
    other_interface: GeoFeatureInterface,
) -> bool:
    """Check if my interface is the same as the other interface."""
    my_geometry = my_interface.get("geometry")
    other_geometry = other_interface.get("geometry")
    if my_geometry is None or not isinstance(other_geometry, Mapping):
        return False
    return all(
        [
            my_interface.get("id") == other_interface.get("id"),
            my_interface["type"] == other_interface.get("type"),
            my_interface.get("properties", {}) == other_interface.get("properties", {}),
            compare_geo_interface(my_geometry, other_geometry),
        ],
    )


def _is_empty(geometry: object) -> bool:
    """Check for an empty geometry, others without is_empty are not empty."""
    return bool(getattr(geometry, "is_empty", False))


def _geometries_equal(
    left: Geometry | GeometryCollection,
    right: Geometry | GeometryCollection,
) -> bool:
    """Compare geometry interfaces without requiring a custom equality operator."""
    if _is_empty(left) or _is_empty(right):
        return False
    first = _external_interface(left)
    second = _external_interface(right)
    if not isinstance(first, Mapping) or not isinstance(second, Mapping):
        return False
    return compare_geo_interface(
        cast("GeoInterface | GeoCollectionInterface", first),
        cast("GeoInterface | GeoCollectionInterface", second),
    )


class Feature:
    """
    Aggregates a geometry instance with associated user-defined properties.

    Attributes:
    ----------
    geometry : object
        A geometry instance
    properties : dict
        A dictionary linking field keys with values
        associated with geometry instance

    Example:
    -------
     >>> p = Point(1.0, -1.0)
     >>> props = {'Name': 'Sample Point', 'Other': 'Other Data'}
     >>> a = Feature(p, props)
     >>> a.properties
     {'Name': 'Sample Point', 'Other': 'Other Data'}
      >>> a.properties['Name']
     'Sample Point'

    """

    def __init__(
        self,
        geometry: Geometry | GeometryCollection,
        properties: dict[str, Any] | None = None,
        feature_id: str | int | None = None,
    ) -> None:
        """Initialize the feature."""
        self._geometry = geometry
        self._properties = properties or {}
        self._feature_id = feature_id

    def __eq__(self, other: object) -> bool:
        """Compare features by id, properties and geometry."""
        # A subclass may provide additional properties through its interface.
        if (
            isinstance(other, Feature)
            and type(self).__geo_interface__ is Feature.__geo_interface__
            and type(other).__geo_interface__ is Feature.__geo_interface__
        ):
            return (
                self.id == other.id
                and self.properties == other.properties
                and _geometries_equal(self.geometry, other.geometry)
            )
        return _matches_external_feature(self, _external_interface(other))

    def __repr__(self) -> str:
        """Return the representation."""
        return (
            f"{self.__class__.__name__}({self._geometry!r},"
            f" {self._properties}, {self._feature_id!r})"
        )

    @property
    def id(self) -> str | int | None:
        """Return the id of the feature."""
        return self._feature_id

    @property
    def geometry(self) -> Geometry | GeometryCollection:
        """Return the geometry of the feature."""
        return self._geometry

    @property
    def properties(self) -> dict[str, Any]:
        """Return a dictionary of properties."""
        return self._properties

    @property
    def __geo_interface__(self) -> GeoFeatureInterface:
        """
        Return the GeoInterface of the geometry with properties.

        A feature with an empty geometry is unlocated: its geometry is None.
        """
        empty = _is_empty(self._geometry)
        geo_interface: GeoFeatureInterface = {
            "type": "Feature",
            "geometry": None if empty else self._geometry.__geo_interface__,
            "properties": self._properties,
        }
        if not empty:
            geo_interface["bbox"] = cast("Bounds", self._geometry.bounds)
        if self._feature_id is not None:
            geo_interface["id"] = self._feature_id

        return geo_interface


def _matches_external_feature(member: Feature, interface: object) -> bool:
    """Check an external feature, including members of a feature collection."""
    if not isinstance(interface, Mapping):
        return False
    return feature_geo_interface_equals(
        my_interface=member.__geo_interface__,
        other_interface=cast("GeoFeatureInterface", interface),
    )


class FeatureCollection:
    """
    A heterogenous collection of Features.

    Attributes:
    ----------
    features : sequence
        A sequence of feature instances


    Example:
    -------
    >>> from pygeoif import geometry
    >>> p = geometry.Point(1.0, -1.0)
    >>> props = {'Name': 'Sample Point', 'Other': 'Other Data'}
    >>> a = geometry.Feature(p, props)
    >>> p2 = geometry.Point(1.0, -1.0)
    >>> props2 = {'Name': 'Sample Point2', 'Other': 'Other Data2'}
    >>> b = geometry.Feature(p2, props2)
    >>> features = [a, b]
    >>> c = geometry.FeatureCollection(features)
    >>> c.__geo_interface__
    {'type': 'FeatureCollection',
     'features': [{'geometry': {'type': 'Point', 'coordinates': (1.0, -1.0)},
     'type': 'Feature',
     'properties': {'Other': 'Other Data', 'Name': 'Sample Point'}},
    {'geometry': {'type': 'Point', 'coordinates': (1.0, -1.0)},
     'type': 'Feature',
     'properties': {'Other': 'Other Data2', 'Name': 'Sample Point2'}}]}

    """

    def __init__(self, features: Sequence[Feature]) -> None:
        """Initialize the feature."""
        self._features = tuple(features)

    def __eq__(self, other: object) -> bool:
        """Compare corresponding features in order."""
        if isinstance(other, FeatureCollection):
            return len(self) == len(other) and all(
                mine == theirs for mine, theirs in zip(self, other, strict=True)
            )
        return self._equals_geo_interface(_external_interface(other))

    def _equals_geo_interface(self, interface: object) -> bool:
        """Compare the collection with an external geo interface."""
        if (
            not isinstance(interface, Mapping)
            or interface.get("type") != "FeatureCollection"
        ):
            return False
        features = interface.get("features")
        if not isinstance(features, Sized) or not isinstance(features, Iterable):
            return False
        if isinstance(features, (str, bytes, Mapping)) or len(self) != len(features):
            return False
        return all(
            _matches_external_feature(mine, theirs)
            for mine, theirs in zip(self, features, strict=True)
        )

    def __len__(self) -> int:
        """Return the umber of features in this collection."""
        return len(self._features)

    def __iter__(self) -> Iterator[Feature]:
        """Iterate over the features of the collection."""
        return iter(self._features)

    def __repr__(self) -> str:
        """Return the representation."""
        return f"{self.__class__.__name__}({self._features!r})"

    @property
    def features(self) -> Generator[Feature, None, None]:
        """Iterate over the features of the collection."""
        yield from self._features

    @property
    def bounds(self) -> Bounds | tuple[()]:
        """Return the bounds of non-empty members, or () if there are none."""
        # Empty external geometries may report four NaNs instead of ().
        bounds = [
            box
            for feature in self
            if not _is_empty(feature.geometry)
            and (box := feature.geometry.bounds)
            and not all(isinstance(value, float) and math.isnan(value) for value in box)
        ]
        if not bounds:
            return ()
        min_x, min_y, max_x, max_y = zip(*bounds, strict=True)
        return min(min_x), min(min_y), max(max_x), max(max_y)

    @property
    def __geo_interface__(self) -> GeoFeatureCollectionInterface:
        """Return the GeoInterface of the feature."""
        features = tuple(feature.__geo_interface__ for feature in self._features)
        bounds = self.bounds
        if len(bounds) == 0:
            return {"type": "FeatureCollection", "features": features}
        return {
            "type": "FeatureCollection",
            "bbox": bounds,
            "features": features,
        }


__all__ = [
    "Feature",
    "FeatureCollection",
]
