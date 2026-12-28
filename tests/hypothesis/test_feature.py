"""Test Feature and FeatureCollection with Hypothesis."""

import json
from types import MappingProxyType
from types import SimpleNamespace
from typing import TYPE_CHECKING

from hypothesis import example
from hypothesis import given
from hypothesis import strategies as st
from hypothesis.strategies import SearchStrategy
from hypothesis.strategies import dictionaries
from hypothesis.strategies import integers
from hypothesis.strategies import lists
from hypothesis.strategies import none
from hypothesis.strategies import text
from typing_extensions import override

from pygeoif import feature
from pygeoif import geometry
from pygeoif.hypothesis.strategies import epsg4326
from pygeoif.hypothesis.strategies import geometry_collections
from pygeoif.hypothesis.strategies import points

if TYPE_CHECKING:
    from pygeoif.types import GeoFeatureInterface


class ReadOnlyGeoInterface:
    """Expose a geo interface which is a Mapping but not a dict."""

    def __init__(self, source: feature.Feature | feature.FeatureCollection) -> None:
        """Wrap the geo interface of the source in a read only view."""
        self.__geo_interface__ = MappingProxyType(dict(source.__geo_interface__))


def features() -> SearchStrategy[feature.Feature]:
    return points(srs=epsg4326).flatmap(
        lambda point: dictionaries(text(), integers()).map(
            lambda properties: feature.Feature(point, properties),
        ),
    )


@given(features())
def test_feature_eq_non_dict_mapping(a_feature: feature.Feature) -> None:
    assert a_feature == ReadOnlyGeoInterface(a_feature)


@given(points(srs=epsg4326), integers())
def test_feature_equality_respects_exported_properties(
    point: geometry.Point,
    value: int,
) -> None:
    """A subclass can add properties only when exporting a feature."""

    class Dynamic(feature.Feature):
        """Supply the feature interface at attribute lookup time."""

        @override
        def __getattribute__(self, name: str) -> object:
            if name == "__geo_interface__":
                return feature.Feature(point, {"label": value}).__geo_interface__
            return super().__getattribute__(name)

    class Labelled(feature.Feature):
        """Expose a separate label in the exported properties."""

        label: int

        @property
        @override
        def __geo_interface__(self) -> "GeoFeatureInterface":
            result = super().__geo_interface__
            result["properties"] = {"label": self.label}
            return result

    first, second = Labelled(point), Labelled(point)
    first.label, second.label = value, value + 1
    equivalent = feature.Feature(point, {"label": value})
    assert first != second
    assert first != ReadOnlyGeoInterface(second)
    assert first == equivalent
    assert equivalent == first
    dynamic = Dynamic(point)
    assert dynamic.properties == {}
    assert dynamic == equivalent
    assert dynamic != feature.Feature(point)
    assert feature.FeatureCollection([first]) != feature.FeatureCollection([second])


@given(none() | st.booleans() | integers() | text())
@example(False)
@example(None)
def test_invalid_external_geometry_or_member(value: object) -> None:
    """Reject non-mapping geometries and non-feature collection members."""
    member = feature.Feature(geometry.Point(1, 2))
    invalid = {"type": "Feature", "geometry": value}
    assert member != SimpleNamespace(__geo_interface__=invalid)
    collection = feature.FeatureCollection([member])
    for members in ([value], [invalid], "x"):
        interface = {"type": "FeatureCollection", "features": members}
        assert collection != SimpleNamespace(__geo_interface__=interface)


@given(lists(points(), max_size=5))
@example([])
def test_omit_empty_bounds_in_geo_interface(members: list[geometry.Point]) -> None:
    """Only non-empty geometries contribute to a bounding box."""
    empty = feature.Feature(geometry.GeometryCollection([]))
    collection = feature.FeatureCollection([empty, *map(feature.Feature, members)])
    interface = collection.__geo_interface__
    assert "bbox" not in interface["features"][0]
    assert ("bbox" in interface) == bool(members)
    if members:
        assert interface["bbox"] == geometry.GeometryCollection(members).bounds


@given(geometry_collections(srs=epsg4326))
def test_geometry_collection_as_feature(gc: geometry.GeometryCollection) -> None:
    """Compare a collection with an independent copy and a read-only mapping."""
    first = feature.Feature(gc)
    second = feature.Feature(geometry.GeometryCollection(gc.geoms))
    assert first == second
    assert first == ReadOnlyGeoInterface(second)
    collection = feature.FeatureCollection([first])
    assert collection == feature.FeatureCollection([second])
    assert collection == ReadOnlyGeoInterface(collection)


@given(points(srs=epsg4326), integers(min_value=1, max_value=10))
def test_shared_nested_collection(point: geometry.Point, depth: int) -> None:
    """Repeated references to a subcollection preserve equality and bounds."""
    nested = geometry.GeometryCollection([point])
    for _ in range(depth):
        nested = geometry.GeometryCollection([nested])
    shared = nested.__geo_interface__
    external = SimpleNamespace(
        __geo_interface__={
            "type": "Feature",
            "geometry": {"type": "GeometryCollection", "geometries": [shared, shared]},
        },
    )
    member = feature.Feature(geometry.GeometryCollection([nested, nested]))
    assert member == external
    assert member.geometry.bounds == point.bounds
    assert feature.feature_geo_interface_equals(
        external.__geo_interface__,
        external.__geo_interface__,
    )


@given(lists(points(), max_size=10))
@example([])
def test_feature_bounds_ignore_empty_members(members: list[geometry.Point]) -> None:
    """An empty line does not change the extent of the surrounding features."""
    empty = feature.Feature(geometry.LineString([]))
    collection = feature.FeatureCollection([empty, *map(feature.Feature, members)])
    assert collection.bounds == geometry.GeometryCollection(members).bounds


@given(lists(points(srs=epsg4326), min_size=2, max_size=8))
def test_sized_feature_views_preserve_order(members: list[geometry.Point]) -> None:
    """A values view has a length and an order but no integer indexing."""
    items = [feature.Feature(point, feature_id=i) for i, point in enumerate(members)]
    mapping = {item.id: item.__geo_interface__ for item in items}
    external = SimpleNamespace(
        __geo_interface__={"type": "FeatureCollection", "features": mapping.values()},
    )
    assert feature.FeatureCollection(items) == external
    assert feature.FeatureCollection(items[::-1]) != external
    assert feature.FeatureCollection(items[1:]) != external


@given(lists(features(), min_size=1, max_size=3))
def test_feature_collection_eq_non_dict_mapping(
    members: list[feature.Feature],
) -> None:
    collection = feature.FeatureCollection(members)

    assert collection == ReadOnlyGeoInterface(collection)


@given(dictionaries(text().filter(lambda key: key != "features"), none() | text()))
def test_empty_collection_rejects_interface_without_features(
    members: dict[str, str | None],
) -> None:
    other = SimpleNamespace(
        __geo_interface__={**members, "type": "FeatureCollection"},
    )

    assert feature.FeatureCollection([]) != other


@given(st.lists(points(), max_size=10))
@example([])
def test_featurecollection_json_roundtrip(geometries: list[geometry.Point]) -> None:
    collection = feature.FeatureCollection(
        [feature.Feature(point, feature_id=i) for i, point in enumerate(geometries)],
    )
    interface = json.loads(json.dumps(collection.__geo_interface__))

    assert collection == SimpleNamespace(__geo_interface__=interface)
    assert len(interface["features"]) == len(geometries)
    assert ("bbox" in interface) == bool(geometries)
    assert (collection.bounds == ()) == (not geometries)


class _SubCollection(geometry.GeometryCollection):
    pass


class _EmptyWithNanBounds:
    """An empty geometry as other libraries report it."""

    is_empty = True
    bounds = (float("nan"),) * 4


def empty_geometries() -> SearchStrategy[object]:
    return st.sampled_from(
        [
            geometry.Point(None, None),
            geometry.LineString([]),
            geometry.Polygon([]),
            geometry.MultiPoint([]),
            geometry.GeometryCollection([]),
            _EmptyWithNanBounds(),
            SimpleNamespace(is_empty=True),
        ],
    )


@given(lists(points(srs=epsg4326), min_size=1, max_size=3))
def test_feature_with_geometry_collection_subclass_equals_itself(members) -> None:
    a_feature = feature.Feature(_SubCollection(members))

    assert a_feature == feature.Feature(_SubCollection(members))
    assert a_feature == feature.Feature(geometry.GeometryCollection(members))


@given(empty_geometries())
def test_feature_with_empty_geometry_is_unlocated(empty) -> None:
    geo_interface = feature.Feature(empty).__geo_interface__

    assert geo_interface["geometry"] is None
    assert "bbox" not in geo_interface
    assert feature.Feature(empty) != feature.Feature(empty)


@given(points(srs=epsg4326), lists(empty_geometries(), max_size=3), st.integers(0, 3))
def test_feature_collection_skips_empty_members_in_bounds(point, empties, at) -> None:
    geometries = [*empties]
    geometries.insert(at, point)
    collection = feature.FeatureCollection([feature.Feature(g) for g in geometries])

    assert collection.bounds == point.bounds
    assert collection.__geo_interface__["bbox"] == point.bounds
    assert len(collection.__geo_interface__["features"]) == len(geometries)


@given(lists(empty_geometries(), min_size=1, max_size=3))
def test_feature_collection_of_empty_members_has_no_bounds(empties) -> None:
    collection = feature.FeatureCollection([feature.Feature(g) for g in empties])

    assert collection.bounds == ()
    interface = collection.__geo_interface__
    assert "bbox" not in interface
    for member in interface["features"]:
        assert member["geometry"] is None
        assert "bbox" not in member
