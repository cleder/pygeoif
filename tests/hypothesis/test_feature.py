"""Test Feature and FeatureCollection with Hypothesis."""

from types import MappingProxyType
from types import SimpleNamespace

from hypothesis import given
from hypothesis.strategies import SearchStrategy
from hypothesis.strategies import dictionaries
from hypothesis.strategies import integers
from hypothesis.strategies import lists
from hypothesis.strategies import none
from hypothesis.strategies import text

from pygeoif import feature
from pygeoif.hypothesis.strategies import epsg4326
from pygeoif.hypothesis.strategies import points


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
