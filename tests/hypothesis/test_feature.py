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

from pygeoif import feature
from pygeoif import geometry
from pygeoif.hypothesis.strategies import epsg4326
from pygeoif.hypothesis.strategies import points

if TYPE_CHECKING:
    from collections.abc import Iterator

    from pygeoif.types import Bounds
    from pygeoif.types import GeoCollectionInterface
    from pygeoif.types import GeoFeatureCollectionInterface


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


@given(points(srs=epsg4326))
def test_collection_exports_members_chosen_by_subclass(point: geometry.Point) -> None:
    empty = geometry.GeometryCollection([])

    class WithEmpty(geometry.GeometryCollection):
        @property
        def geoms(self) -> "Iterator[geometry.Point | geometry.GeometryCollection]":
            yield point
            yield empty

        @property
        def bounds(self) -> "Bounds | tuple[()]":
            return point.bounds

    group = WithEmpty([point])
    expected = feature.Feature(point).__geo_interface__
    expected["geometry"] = {
        "type": "GeometryCollection",
        "geometries": (point.__geo_interface__, empty.__geo_interface__),
    }
    assert group.__geo_interface__ == expected["geometry"]
    assert feature.Feature(group) == SimpleNamespace(__geo_interface__=expected)


@given(points(srs=epsg4326))
def test_collection_equality_uses_exported_properties(point: geometry.Point) -> None:
    class WithSource(feature.FeatureCollection):
        @property
        def __geo_interface__(self) -> "GeoFeatureCollectionInterface":
            exported = super().__geo_interface__
            exported["features"][0]["properties"] = {"source": "other"}
            return exported

    member = feature.Feature(geometry.GeometryCollection([point]))
    assert WithSource([member]) != feature.FeatureCollection([member])


@given(points(srs=epsg4326), st.integers(1, 12))
def test_nested_geometry_collection_features(point: geometry.Point, depth: int) -> None:
    """Keep the original nesting, member order and bounds in the interface."""
    nested = geometry.GeometryCollection([point])
    interface: GeoCollectionInterface = nested.__geo_interface__
    anchor = geometry.Point(-200, -100)
    for _ in range(depth):
        nested = geometry.GeometryCollection([anchor, nested])
        interface = {
            "type": "GeometryCollection",
            "geometries": (anchor.__geo_interface__, interface),
        }
    wrapped = feature.Feature(nested)
    exported = wrapped.__geo_interface__
    assert exported["geometry"] == interface
    assert exported["bbox"] == geometry.GeometryCollection([anchor, point]).bounds
    assert wrapped == SimpleNamespace(__geo_interface__=exported)
    assert wrapped != feature.Feature(geometry.GeometryCollection([nested, anchor]))


@given(st.integers(1, 12), points(srs=epsg4326))
def test_nested_members_can_become_empty(depth: int, point: geometry.Point) -> None:
    member = SimpleNamespace(is_empty=False)
    nested = geometry.GeometryCollection([member])
    for _ in range(depth):
        nested = geometry.GeometryCollection([nested])
    outer = geometry.GeometryCollection([geometry.GeometryCollection([point, nested])])
    assert not nested.is_empty
    member.is_empty = True
    assert nested.is_empty
    assert outer.bounds == point.bounds
    assert outer.__geo_interface__["geometries"] == (
        geometry.GeometryCollection([point]).__geo_interface__,
    )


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
    assert "bbox" not in collection.__geo_interface__
