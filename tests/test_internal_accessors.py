"""Exercise geometry operations without the public accessors targeted by #430."""

from unittest.mock import Mock
from unittest.mock import PropertyMock

import pytest
from hypothesis import given
from hypothesis import settings
from hypothesis import strategies as st

from pygeoif import factories
from pygeoif import geometry
from pygeoif.feature import Feature
from pygeoif.feature import FeatureCollection
from pygeoif.hypothesis.strategies import geometry_collections
from pygeoif.hypothesis.strategies import line_strings
from pygeoif.hypothesis.strategies import multi_line_strings
from pygeoif.hypothesis.strategies import multi_points
from pygeoif.hypothesis.strategies import multi_polygons
from pygeoif.hypothesis.strategies import polygons

SHELL = ((0, 0), (0, 4), (4, 4), (4, 0))
HOLE = ((1, 1), (1, 2), (2, 1))
POINT = geometry.Point(1, 2)
LINE = geometry.LineString(SHELL)
LINE_Z = geometry.LineString(((0, 0, 1), (1, 2, 3)))
POLYGON = geometry.Polygon(SHELL, (HOLE,))
EMPTY_HOLE = geometry.Polygon(SHELL, ((),))
MULTI_POINT = geometry.MultiPoint(((1, 2), (2, 3)))


def _disable_accessors(monkeypatch: pytest.MonkeyPatch) -> None:
    for cls, name in ((geometry.LineString, "geoms"), (geometry.Polygon, "coords")):
        unavailable = PropertyMock(side_effect=AssertionError(f"{cls.__name__}.{name}"))
        monkeypatch.setattr(cls, name, unavailable, raising=False)
    for cls in (
        geometry.MultiPoint,
        geometry.MultiLineString,
        geometry.MultiPolygon,
        geometry.GeometryCollection,
    ):
        unavailable_len = Mock(side_effect=AssertionError(f"{cls.__name__}.__len__"))
        monkeypatch.setattr(cls, "__len__", unavailable_len, raising=False)


def _observe(
    geom: geometry.Geometry | geometry.GeometryCollection,
) -> tuple[object, ...]:
    feature = Feature(geom, {"name": "sample"}, feature_id=1)
    collection = FeatureCollection((feature,))
    return (
        repr(geom),
        geom.wkt,
        geom == factories.shape(geom),
        geom.bounds,
        repr(geom.convex_hull),
        geom.has_z,
        geom.__geo_interface__,
        factories.mapping(geom),
        repr(factories.from_wkt(geom.wkt)),
        repr(factories.force_2d(geom)),
        repr(factories.force_3d(geom)),
        repr(feature),
        feature.__geo_interface__,
        repr(collection),
        collection.__geo_interface__,
    )


@pytest.mark.filterwarnings("ignore:The convex Hull will only return the projection")
@pytest.mark.parametrize(
    "geom",
    [
        pytest.param(LINE, id="line-2d"),
        pytest.param(LINE_Z, id="line-z"),
        pytest.param(POLYGON, id="polygon-with-hole"),
        pytest.param(EMPTY_HOLE, id="polygon-with-empty-hole"),
        pytest.param(
            geometry.MultiLineString.from_linestrings(LINE, LINE_Z),
            id="multiline",
        ),
        pytest.param(
            geometry.MultiPolygon.from_polygons(POLYGON, EMPTY_HOLE),
            id="multipolygon",
        ),
        pytest.param(geometry.GeometryCollection((MULTI_POINT,)), id="collection"),
    ],
)
def test_geometry_operations(geom, monkeypatch: pytest.MonkeyPatch) -> None:
    expected = _observe(geom)
    _disable_accessors(monkeypatch)
    assert _observe(geom) == expected


@pytest.mark.parametrize(
    ("factory", "args", "kwargs"),
    [
        (geometry.LineString.from_points, (POINT, geometry.Point(3, 4)), {}),
        (geometry.LinearRing.from_coordinates, (SHELL,), {}),
        (
            geometry.Polygon.from_linear_rings,
            (POLYGON.exterior, *POLYGON.interiors),
            {},
        ),
        (geometry.MultiPoint.from_points, (POINT, POINT), {"unique": True}),
        (
            geometry.MultiLineString.from_linestrings,
            (LINE, LINE, LINE_Z),
            {"unique": True},
        ),
        (
            geometry.MultiPolygon.from_polygons,
            (POLYGON, EMPTY_HOLE, POLYGON),
            {"unique": True},
        ),
        (geometry.MultiPolygon, ((POLYGON, EMPTY_HOLE, POLYGON),), {"unique": True}),
        (factories.orient, (POLYGON,), {}),
        (factories.orient, (EMPTY_HOLE,), {}),
    ],
)
def test_geometry_constructors(
    factory,
    args,
    kwargs,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    expected = repr(factory(*args, **kwargs))
    _disable_accessors(monkeypatch)
    assert repr(factory(*args, **kwargs)) == expected


@pytest.mark.filterwarnings("ignore:The convex Hull will only return the projection")
@settings(max_examples=10, deadline=None)
@given(line_strings(max_points=4), polygons(max_points=4, max_interiors=1))
def test_generated_geometries(
    line: geometry.LineString,
    polygon: geometry.Polygon,
) -> None:
    def observe() -> tuple[object, ...]:
        multiline = geometry.MultiLineString.from_linestrings(line, line, unique=True)
        multipolygon = geometry.MultiPolygon.from_polygons(
            polygon,
            polygon,
            unique=True,
        )
        return _observe(geometry.GeometryCollection((multiline, multipolygon)))

    expected = observe()
    with pytest.MonkeyPatch.context() as monkeypatch:
        _disable_accessors(monkeypatch)
        assert observe() == expected


@settings(max_examples=3)
@given(st.data())
def test_multi_polygons_strategy(data: st.DataObject) -> None:
    with pytest.MonkeyPatch.context() as monkeypatch:
        _disable_accessors(monkeypatch)
        result = data.draw(multi_polygons(max_polygons=1, max_points=4, has_z=False))
        (member,) = result.geoms
        assert isinstance(member, geometry.Polygon)


@pytest.mark.parametrize(
    "strategy",
    [
        multi_points(),
        multi_line_strings(),
        multi_polygons(),
        geometry_collections(),
    ],
    ids=["multipoint", "multiline", "multipolygon", "collection"],
)
@given(data=st.data())
def test_geoms_sequence(strategy, data: st.DataObject) -> None:
    collection = data.draw(strategy)
    members = collection.geoms
    iterated = tuple(member for member in members)

    assert len(members) == len(iterated)
    assert isinstance(members, tuple)
    interface = collection.__geo_interface__ if collection else {"coordinates": ()}
    assert len(members) == len(
        interface.get("geometries", interface.get("coordinates")),
    )
    assert members[::-1] == iterated[::-1]
    for index, member in enumerate(iterated):
        assert members[index] is member
        assert members[index - len(iterated)] is member


@given(polygons())
def test_interiors_sequence(polygon: geometry.Polygon) -> None:
    rings = polygon.interiors
    iterated = tuple(ring for ring in rings)

    assert len(rings) == len(iterated)
    assert isinstance(rings, tuple)
    coordinates = tuple(ring.coords for ring in rings)
    assert coordinates == polygon.__geo_interface__["coordinates"][1:]
    assert rings[::-1] == iterated[::-1]
    for index, ring in enumerate(iterated):
        assert rings[index] is ring
        assert rings[index - len(iterated)] is ring


def test_replacement_accessors() -> None:
    assert LINE_Z.coords == ((0, 0, 1), (1, 2, 3))
    assert POLYGON.exterior.coords == (*SHELL, SHELL[0])
    assert tuple(ring.coords for ring in POLYGON.interiors) == ((*HOLE, HOLE[0]),)
    assert len(MULTI_POINT.geoms) == 2
