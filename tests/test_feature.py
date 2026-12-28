"""Test Feature and FeatureCollection."""

import json
import math
import sys
import unittest
import unittest.mock
from types import SimpleNamespace
from typing import TYPE_CHECKING
from typing import cast

import pytest
from hypothesis import given
from hypothesis import strategies as st

from pygeoif import feature
from pygeoif import geometry

if TYPE_CHECKING:
    from collections.abc import Iterator

    from pygeoif.types import GeoCollectionInterface
    from pygeoif.types import GeoFeatureInterface


class TestFeature:
    def setup_method(self) -> None:
        self.a = geometry.Polygon(
            ((0.0, 0.0), (0.0, 1.0), (1.0, 1.0), (1.0, 0.0), (0.0, 0.0)),
        )
        self.b = geometry.Polygon(
            ((0.0, 0.0), (0.0, 2.0), (2.0, 1.0), (2.0, 0.0), (0.0, 0.0)),
        )
        self.f1 = feature.Feature(self.a)
        self.f2 = feature.Feature(self.b)
        self.f3 = feature.Feature(self.a, {}, feature_id="1")
        self.fc = feature.FeatureCollection([self.f1, self.f2])

    def test_feature_eq(self) -> None:
        assert self.f1 == feature.Feature(self.a)
        assert self.f3 == feature.Feature(self.a, {}, feature_id="1")

    def test_feature_eq_with_properties(self) -> None:
        """
        Features with the same geometry and non-empty properties are equal.

        Otherwise users cannot match or deduplicate features that carry attributes.
        """
        assert feature.Feature(self.a, {"name": "a"}) == feature.Feature(
            self.a,
            {"name": "a"},
        )

    def test_missing_properties_equal_empty_properties(self) -> None:
        """
        "properties" is optional in a GeoJSON-like feature interface.

        A feature that omits it must equal the same feature with empty properties.
        """
        without = cast(
            "GeoFeatureInterface",
            {"type": "Feature", "geometry": self.a.__geo_interface__},
        )
        empty = self.f1.__geo_interface__

        assert feature.feature_geo_interface_equals(without, empty)
        assert feature.feature_geo_interface_equals(empty, without)

    def test_feature_with_nested_collection(self) -> None:
        """Nested collections still compare by geometry, properties and id."""
        nested = geometry.GeometryCollection([geometry.GeometryCollection([self.a])])
        first = feature.Feature(nested, {"name": "a"}, feature_id=1)
        other = geometry.GeometryCollection([geometry.GeometryCollection([self.b])])
        assert first != feature.Feature(other, {"name": "a"}, feature_id=1)
        assert first != feature.Feature(nested, {"name": "b"}, feature_id=1)
        assert first != feature.Feature(nested, {"name": "a"}, feature_id=2)
        interface = json.loads(json.dumps(first.__geo_interface__))
        assert first == unittest.mock.Mock(__geo_interface__=interface)

    @pytest.mark.parametrize(
        "empty",
        [geometry.LineString([]), geometry.GeometryCollection([])],
    )
    def test_empty_geometry_stays_unequal(
        self,
        empty: geometry.LineString | geometry.GeometryCollection,
    ) -> None:
        """Even two collections sharing the same empty member must differ."""
        member = feature.Feature(empty)
        interface = {
            "type": "Feature",
            "geometry": (
                {"type": "LineString", "coordinates": ()}
                if isinstance(empty, geometry.LineString)
                else {"type": "GeometryCollection", "geometries": ()}
            ),
        }
        assert member != feature.Feature(empty)
        assert member != unittest.mock.Mock(__geo_interface__=interface)
        assert feature.FeatureCollection([member]) != feature.FeatureCollection(
            [member],
        )
        assert feature.FeatureCollection([member]) != unittest.mock.Mock(
            __geo_interface__={"type": "FeatureCollection", "features": [interface]},
        )

    def test_deeply_nested_feature_comparison(self) -> None:
        """Compare independent trees beyond Python's recursion limit."""
        nested = geometry.GeometryCollection([geometry.Point(1, 2)])
        same = geometry.GeometryCollection([geometry.Point(1, 2)])
        different = geometry.GeometryCollection([geometry.Point(2, 1)])
        interface: GeoCollectionInterface = nested.__geo_interface__
        for _ in range(sys.getrecursionlimit()):
            nested = geometry.GeometryCollection([nested])
            same = geometry.GeometryCollection([same])
            different = geometry.GeometryCollection([different])
            interface = {"type": "GeometryCollection", "geometries": (interface,)}
        member = feature.Feature(nested)
        assert member == feature.Feature(nested)
        assert member == feature.Feature(same)
        assert member != feature.Feature(different)
        assert member != self.f1
        assert self.f1 != member
        external = {"type": "Feature", "geometry": interface}
        assert member == unittest.mock.Mock(__geo_interface__=external)
        collection = feature.FeatureCollection([member])
        assert collection == feature.FeatureCollection([feature.Feature(same)])
        assert collection == unittest.mock.Mock(
            __geo_interface__={"type": "FeatureCollection", "features": [external]},
        )
        assert collection.bounds == (1, 2, 1, 2)

    def test_external_interface_missing_key(self) -> None:
        """A missing key in an external property should not escape equality."""
        other = unittest.mock.Mock()
        type(other).__geo_interface__ = unittest.mock.PropertyMock(side_effect=KeyError)
        assert self.f1 != other
        assert self.fc != other

    def test_feature_neq_no_geo_interface(self) -> None:
        assert self.f1 != object()

    def test_feature_neq_no_geo_interface_geometry(self) -> None:
        assert self.f1 != unittest.mock.Mock(__geo_interface__={})

    def test_feature_neq_no_geo_interface_type(self) -> None:
        assert self.f1 != unittest.mock.Mock(__geo_interface__={"type": "foo"})

    def test_feature_neq_no_geo_interface_features(self) -> None:
        assert self.f1 != unittest.mock.Mock(__geo_interface__={"type": "Feature"})

    def test_feature(self) -> None:
        with pytest.raises(TypeError):
            feature.Feature()
        assert self.f1.__geo_interface__ == {
            "type": "Feature",
            "bbox": (0.0, 0.0, 1.0, 1.0),
            "geometry": {
                "type": "Polygon",
                "bbox": (0.0, 0.0, 1.0, 1.0),
                "coordinates": (
                    ((0.0, 0.0), (0.0, 1.0), (1.0, 1.0), (1.0, 0.0), (0.0, 0.0)),
                ),
            },
            "properties": {},
        }
        self.f1.properties["coords"] = {"cube": (0, 0, 0)}
        assert self.f1.__geo_interface__ == {
            "type": "Feature",
            "bbox": (0.0, 0.0, 1.0, 1.0),
            "geometry": {
                "type": "Polygon",
                "bbox": (0.0, 0.0, 1.0, 1.0),
                "coordinates": (
                    ((0.0, 0.0), (0.0, 1.0), (1.0, 1.0), (1.0, 0.0), (0.0, 0.0)),
                ),
            },
            "properties": {"coords": {"cube": (0, 0, 0)}},
        }
        assert self.f1.geometry.bounds == (0.0, 0.0, 1.0, 1.0)
        del self.f1.properties["coords"]

    def test_feature_with_id(self) -> None:
        assert self.f3.id == "1"
        assert self.f3.__geo_interface__ == {
            "type": "Feature",
            "bbox": (0.0, 0.0, 1.0, 1.0),
            "geometry": {
                "type": "Polygon",
                "bbox": (0.0, 0.0, 1.0, 1.0),
                "coordinates": (
                    ((0.0, 0.0), (0.0, 1.0), (1.0, 1.0), (1.0, 0.0), (0.0, 0.0)),
                ),
            },
            "id": "1",
            "properties": {},
        }

    def test_feature_repr(self) -> None:
        assert (
            repr(self.f3) == "Feature("
            "Polygon(((0.0, 0.0), (0.0, 1.0), (1.0, 1.0), (1.0, 0.0), (0.0, 0.0)),),"
            " {}, '1')"
        )

    def test_feature_repr_eval(self) -> None:
        assert (
            eval(
                repr(self.f2),
                {},
                {"Polygon": geometry.Polygon, "Feature": feature.Feature},
            ).__geo_interface__
            == self.f2.__geo_interface__
        )

    def test_featurecollection(self) -> None:
        with pytest.raises(TypeError):
            feature.FeatureCollection()
        with pytest.raises(TypeError):
            feature.FeatureCollection(None)
        assert len(list(self.fc.features)) == 2
        assert len(self.fc) == 2
        assert self.fc.bounds == (0.0, 0.0, 2.0, 2.0)
        assert [self.f1, self.f2] == list(self.fc)
        assert self.fc.__geo_interface__ == {
            "bbox": (0.0, 0.0, 2.0, 2.0),
            "features": (
                {
                    "bbox": (0.0, 0.0, 1.0, 1.0),
                    "geometry": {
                        "bbox": (0.0, 0.0, 1.0, 1.0),
                        "coordinates": (
                            (
                                (0.0, 0.0),
                                (0.0, 1.0),
                                (1.0, 1.0),
                                (1.0, 0.0),
                                (0.0, 0.0),
                            ),
                        ),
                        "type": "Polygon",
                    },
                    "properties": {},
                    "type": "Feature",
                },
                {
                    "bbox": (0.0, 0.0, 2.0, 2.0),
                    "geometry": {
                        "bbox": (0.0, 0.0, 2.0, 2.0),
                        "coordinates": (
                            (
                                (0.0, 0.0),
                                (0.0, 2.0),
                                (2.0, 1.0),
                                (2.0, 0.0),
                                (0.0, 0.0),
                            ),
                        ),
                        "type": "Polygon",
                    },
                    "properties": {},
                    "type": "Feature",
                },
            ),
            "type": "FeatureCollection",
        }

    def test_featurecollection_eq(self) -> None:
        assert self.fc == feature.FeatureCollection([self.f1, self.f2])

    def test_external_features_can_be_a_sized_iterable(self) -> None:
        """A dictionary values view supports iteration and length but not indexing."""
        members = {1: self.f1.__geo_interface__, 2: self.f2.__geo_interface__}
        other = SimpleNamespace(
            __geo_interface__={
                "type": "FeatureCollection",
                "features": members.values(),
            },
        )

        assert self.fc == other
        assert feature.FeatureCollection([self.f2, self.f1]) != other

    def test_featurecollection_neq_no_geo_interface(self) -> None:
        assert self.fc != object()

    def test_featurecollection_neq_no_geo_interface_geometry(self) -> None:
        assert self.fc != unittest.mock.Mock(__geo_interface__={})

    def test_featurecollection_neq_no_geo_interface_features(self) -> None:
        assert self.fc != unittest.mock.Mock(
            __geo_interface__={"type": "FeatureCollection"},
        )

    def test_featurecollection_neq_no_geo_interface_len_features(self) -> None:
        assert self.fc != feature.FeatureCollection([self.f1])

    def test_featurecollection_repr(self) -> None:
        assert (
            repr(self.fc) == "FeatureCollection("
            "(Feature("
            "Polygon(((0.0, 0.0), (0.0, 1.0), (1.0, 1.0), (1.0, 0.0), (0.0, 0.0)),),"
            " {}, None), "
            "Feature("
            "Polygon(((0.0, 0.0), (0.0, 2.0), (2.0, 1.0), (2.0, 0.0), (0.0, 0.0)),), "
            "{}, None)))"
        )

    def test_featurecollection_repr_eval(self) -> None:
        assert (
            eval(
                repr(self.fc),
                {},
                {
                    "Polygon": geometry.Polygon,
                    "Feature": feature.Feature,
                    "FeatureCollection": feature.FeatureCollection,
                },
            ).__geo_interface__
            == self.fc.__geo_interface__
        )

    def test_featurecollection_bounds(self) -> None:
        ls1 = geometry.LineString(((0, 1), (1, 1)))
        ls2 = geometry.LineString(((2, 3), (3, 4)))
        fc = feature.FeatureCollection([feature.Feature(ls1), feature.Feature(ls2)])

        assert fc.bounds == (0, 1, 3, 4)

    def test_empty_featurecollection_bounds(self) -> None:
        assert feature.FeatureCollection([]).bounds == ()

    def test_featurecollection_geo_interface_key_order(self) -> None:
        collection = feature.FeatureCollection([self.f1])

        assert list(collection.__geo_interface__) == ["type", "bbox", "features"]

    def test_empty_featurecollection_geo_interface(self) -> None:
        collection = feature.FeatureCollection([])

        assert collection.__geo_interface__ == {
            "type": "FeatureCollection",
            "features": (),
        }
        assert json.loads(json.dumps(collection.__geo_interface__)) == {
            "type": "FeatureCollection",
            "features": [],
        }

    def test_empty_featurecollection_equality(self) -> None:
        collection = feature.FeatureCollection([])

        assert collection == feature.FeatureCollection(())
        assert collection == unittest.mock.Mock(
            __geo_interface__={"type": "FeatureCollection", "features": []},
        )
        assert collection != self.fc
        assert self.fc != collection

    @pytest.mark.parametrize(
        "interface",
        [
            {},
            {"type": "FeatureCollection"},
            {"type": "Feature", "features": []},
            {"type": "FeatureCollection", "features": ""},
        ],
    )
    def test_empty_featurecollection_invalid_interface(
        self,
        interface: dict[str, object],
    ) -> None:
        assert feature.FeatureCollection([]) != unittest.mock.Mock(
            __geo_interface__=interface,
        )


@given(st.integers(-100, 100), st.integers(-100, 100))
def test_geometry_without_equality(x: int, y: int) -> None:
    """Two independent wrappers need no geometry-specific equality method."""
    point = geometry.Point(x, y)

    class External:
        """Expose only the geometry interface and its bounds."""

        bounds = point.bounds
        __geo_interface__ = point.__geo_interface__

    first = feature.Feature(cast("geometry.Point", External()))
    second = feature.Feature(cast("geometry.Point", External()))
    assert first == second
    assert first == feature.Feature(point)
    assert feature.Feature(point) == second
    assert first != feature.Feature(geometry.Point(x + 1, y))
    assert feature.FeatureCollection([first]) == feature.FeatureCollection([second])


def test_missing_geometry_interface_does_not_match() -> None:
    """Malformed wrappers do not compare equal to a real geometry."""
    invalid = feature.Feature(cast("geometry.Point", SimpleNamespace(bounds=())))
    valid = feature.Feature(geometry.Point(1, 2))
    assert valid != invalid
    assert invalid != valid
    assert invalid != feature.Feature(invalid.geometry)


@given(st.integers(-100, 100), st.integers(-100, 100))
def test_array_like_bounds(x: int, y: int) -> None:
    """Bounds can be iterable without supporting a scalar truth test."""

    class ArrayBounds:
        """Mimic the ambiguous truth value of a multi-element array."""

        __bool__ = unittest.mock.Mock(side_effect=ValueError)

        def __iter__(self) -> "Iterator[int]":
            return iter((x, y, x + 1, y + 1))

    proxy = cast("geometry.Point", SimpleNamespace(bounds=ArrayBounds()))
    member = feature.Feature(proxy)
    point = feature.Feature(geometry.Point(x - 1, y - 1))
    collection = feature.FeatureCollection([member, point])
    assert collection.bounds == (x - 1, y - 1, x + 1, y + 1)
    ArrayBounds.__bool__.assert_not_called()


@given(st.integers(-100, 100), st.integers(-100, 100))
def test_all_nan_bounds_do_not_poison_a_collection(x: int, y: int) -> None:
    """An empty external geometry may report four NaNs instead of ()."""
    empty = feature.Feature(
        cast("geometry.Point", SimpleNamespace(bounds=(math.nan,) * 4)),
    )
    point = feature.Feature(geometry.Point(x, y))
    assert feature.FeatureCollection([empty, point]).bounds == point.geometry.bounds
    assert feature.FeatureCollection([point, empty]).bounds == point.geometry.bounds
    assert feature.FeatureCollection([empty]).bounds == ()


def test_geometry_without_is_empty() -> None:
    """A third-party geometry can provide just its interface and bounds."""
    point = geometry.Point(1, 2)
    proxy = SimpleNamespace(
        __geo_interface__=point.__geo_interface__,
        bounds=point.bounds,
    )
    member = feature.Feature(cast("geometry.Point", proxy))
    other = SimpleNamespace(__geo_interface__=feature.Feature(point).__geo_interface__)

    assert member == other
    empty = feature.Feature(geometry.GeometryCollection([]))
    collection = feature.FeatureCollection([empty, member])
    assert collection.bounds == point.bounds
    assert collection.__geo_interface__["bbox"] == point.bounds


def test_not_equal_to_feature_without_geometry() -> None:
    interface = cast("GeoFeatureInterface", {"type": "Feature", "properties": {}})

    assert not feature.feature_geo_interface_equals(interface, interface)
