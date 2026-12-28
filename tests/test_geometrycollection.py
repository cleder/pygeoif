"""Test Baseclass."""

import sys
from typing import TYPE_CHECKING
from typing import cast
from unittest import mock

from hypothesis import given
from hypothesis import strategies as st
from typing_extensions import override

from pygeoif import feature
from pygeoif import geometry
from pygeoif.factories import from_wkt

if TYPE_CHECKING:
    from pygeoif.types import Bounds
    from pygeoif.types import GeoCollectionInterface


@given(st.integers(1, 100), st.integers(1, 100))
def test_nested_collection_interface_override(x: int, y: int) -> None:
    """Keep the extra box provided by a nested collection's own interface."""

    class WithBox(geometry.GeometryCollection):
        """Export the point's box on the collection as well."""

        @property
        @override
        def __geo_interface__(self) -> "GeoCollectionInterface":
            """Add the optional bounding box to the inherited interface."""
            result = super().__geo_interface__
            result["bbox"] = (x, y, x, y)
            return result

    inner = WithBox([geometry.Point(x, y)])
    outer = geometry.GeometryCollection([inner])
    assert outer.__geo_interface__["geometries"] == (inner.__geo_interface__,)
    assert inner == WithBox([geometry.Point(x, y)])


@given(st.integers(1, 100), st.integers(1, 100))
def test_nested_collection_bounds_override(x: int, y: int) -> None:
    """Use a nested collection's public bounds even if its members differ."""

    class WithBounds(geometry.GeometryCollection):
        """Report a fixed point as the collection's extent."""

        @property
        @override
        def bounds(self) -> "Bounds":
            """Return the origin."""
            return (0, 0, 0, 0)

    inner = WithBounds([geometry.Point(x, y)])
    outer = geometry.GeometryCollection([inner, geometry.Point(x + 1, y + 1)])
    assert outer.bounds == (0, 0, x + 1, y + 1)


@given(st.integers(1, 100), st.integers(1, 100))
def test_nested_collection_bounds_calculation_override(x: int, y: int) -> None:
    """The inherited bounds property must still call a custom calculation."""

    class WithBounds(geometry.GeometryCollection):
        """Customize the calculation behind the inherited property."""

        @override
        def _get_bounds(self) -> "Bounds":
            """Return the origin."""
            return (0, 0, 0, 0)

    inner = WithBounds([geometry.Point(x, y)])
    assert geometry.GeometryCollection([inner]).bounds == (0, 0, 0, 0)


def test_deep_subclass_with_inherited_traversal() -> None:
    """An unmodified subclass must still support deeply nested collections."""

    class Collection(geometry.GeometryCollection):
        """Inherit both traversal methods."""

    nested = Collection([geometry.Point(1, 2)])
    for _ in range(sys.getrecursionlimit()):
        nested = Collection([nested])
    assert nested.bounds == (1, 2, 1, 2)
    assert len(nested.__geo_interface__["geometries"]) == 1


def test_geo_interface() -> None:
    poly1 = geometry.Polygon([(0, 0), (1, 1), (1, 0), (0, 0)])
    e = [(0, 0), (0, 2), (2, 2), (2, 0), (0, 0)]
    i = [(1, 0), (0.5, 0.5), (1, 1), (1.5, 0.5), (1, 0)]
    poly2 = geometry.Polygon(e, [i])
    p0 = geometry.Point(0, 0)
    p1 = geometry.Point(-1, -1)
    ring = geometry.LinearRing(
        [
            (0, 0),
            (1, 1),
            (1, 0),
            (0, 0),
        ],
    )
    line = geometry.LineString(
        [
            (0, 0),
            (1, 1),
        ],
    )
    gc = geometry.GeometryCollection([poly1, poly2, p0, p1, ring, line])

    assert gc.__geo_interface__ == {
        "geometries": (
            {
                "bbox": (0, 0, 1, 1),
                "coordinates": (((0, 0), (1, 1), (1, 0), (0, 0)),),
                "type": "Polygon",
            },
            {
                "bbox": (0, 0, 2, 2),
                "coordinates": (
                    ((0, 0), (0, 2), (2, 2), (2, 0), (0, 0)),
                    ((1, 0), (0.5, 0.5), (1, 1), (1.5, 0.5), (1, 0)),
                ),
                "type": "Polygon",
            },
            {"bbox": (0, 0, 0, 0), "coordinates": (0, 0), "type": "Point"},
            {"bbox": (-1, -1, -1, -1), "coordinates": (-1, -1), "type": "Point"},
            {
                "bbox": (0, 0, 1, 1),
                "coordinates": ((0, 0), (1, 1), (1, 0), (0, 0)),
                "type": "LinearRing",
            },
            {
                "bbox": (0, 0, 1, 1),
                "coordinates": ((0, 0), (1, 1)),
                "type": "LineString",
            },
        ),
        "type": "GeometryCollection",
    }


def test_geo_wkt() -> None:
    poly1 = geometry.Polygon([(0, 0), (1, 1), (1, 0), (0, 0)])
    e = [(0, 0), (0, 2), (2, 2), (2, 0), (0, 0)]
    i = [(1, 0), (0.5, 0.5), (1, 1), (1.5, 0.5), (1, 0)]
    poly2 = geometry.Polygon(e, [i])
    p0 = geometry.Point(0, 0)
    p1 = geometry.Point(-1, -1)
    ring = geometry.LinearRing([(0, 0), (1, 1), (1, 0), (0, 0)])
    line = geometry.LineString([(0, 0), (1, 1)])
    gc = geometry.GeometryCollection([poly1, poly2, p0, p1, ring, line])

    assert gc.wkt == (
        "GEOMETRYCOLLECTION "
        "(POLYGON ((0 0, 1 1, 1 0, 0 0)), "
        "POLYGON ((0 0, 0 2, 2 2, 2 0, 0 0),(1 0, 0.5 0.5, 1 1, 1.5 0.5, 1 0)), "
        "POINT (0 0), POINT (-1 -1), "
        "LINEARRING (0 0, 1 1, 1 0, 0 0), "
        "LINESTRING (0 0, 1 1))"
    )


def test_len() -> None:
    poly1 = geometry.Polygon([(0, 0), (1, 1), (1, 0), (0, 0)])
    e = [(0, 0), (0, 2), (2, 2), (2, 0), (0, 0)]
    i = [(1, 0), (0.5, 0.5), (1, 1), (1.5, 0.5), (1, 0)]
    poly2 = geometry.Polygon(e, [i])
    p0 = geometry.Point(0, 0)
    p1 = geometry.Point(-1, -1)
    ring = geometry.LinearRing([(0, 0), (1, 1), (1, 0), (0, 0)])
    line = geometry.LineString([(0, 0), (1, 1)])
    gc = geometry.GeometryCollection([poly1, poly2, p0, p1, ring, line])

    assert len(gc) == 6


def test_geoms() -> None:
    poly1 = geometry.Polygon([(0, 0), (1, 1), (1, 0), (0, 0)])
    e = [(0, 0), (0, 2), (2, 2), (2, 0), (0, 0)]
    i = [(1, 0), (0.5, 0.5), (1, 1), (1.5, 0.5), (1, 0)]
    poly2 = geometry.Polygon(e, [i])
    p0 = geometry.Point(0, 0)
    p1 = geometry.Point(-1, -1)
    ring = geometry.LinearRing([(0, 0), (1, 1), (1, 0), (0, 0)])
    line = geometry.LineString([(0, 0), (1, 1)])
    gc = geometry.GeometryCollection([poly1, poly2, p0, p1, ring, line])

    for k, v in zip(gc.geoms, [poly1, poly2, p0, p1, ring, line], strict=True):
        assert k == v


def test_repr() -> None:
    poly1 = geometry.Polygon([(0, 0), (1, 1), (1, 0), (0, 0)])
    e = [(0, 0), (0, 2), (2, 2), (2, 0), (0, 0)]
    i = [(1, 0), (0.5, 0.5), (1, 1), (1.5, 0.5), (1, 0)]
    poly2 = geometry.Polygon(e, [i])
    p0 = geometry.Point(0, 0)
    p1 = geometry.Point(-1, -1)
    ring = geometry.LinearRing([(0, 0), (1, 1), (1, 0), (0, 0)])
    line = geometry.LineString([(0, 0), (1, 1)])
    gc = geometry.GeometryCollection([poly1, poly2, p0, p1, ring, line])

    assert repr(gc) == (
        "GeometryCollection("
        "(Polygon(((0, 0), (1, 1), (1, 0), (0, 0)),), "
        "Polygon(((0, 0), (0, 2), (2, 2), (2, 0), (0, 0)), "
        "(((1, 0), (0.5, 0.5), (1, 1), (1.5, 0.5), (1, 0)),)), "
        "Point(0, 0), Point(-1, -1), "
        "LinearRing(((0, 0), (1, 1), (1, 0), (0, 0))), "
        "LineString(((0, 0), (1, 1))))"
        ")"
    )


def test_repr_eval() -> None:
    poly1 = geometry.Polygon([(0, 0), (1, 1), (1, 0), (0, 0)])
    e = [(0, 0), (0, 2), (2, 2), (2, 0), (0, 0)]
    i = [(1, 0), (0.5, 0.5), (1, 1), (1.5, 0.5), (1, 0)]
    poly2 = geometry.Polygon(e, [i])
    p0 = geometry.Point(0, 0)
    p1 = geometry.Point(-1, -1)
    ring = geometry.LinearRing([(0, 0), (1, 1), (1, 0), (0, 0)])
    line = geometry.LineString([(0, 0), (1, 1)])
    gc = geometry.GeometryCollection([poly1, poly2, p0, p1, ring, line])

    assert (
        eval(
            repr(gc),
            {},
            {
                "LinearRing": geometry.LinearRing,
                "Polygon": geometry.Polygon,
                "Point": geometry.Point,
                "LineString": geometry.LineString,
                "GeometryCollection": geometry.GeometryCollection,
            },
        ).__geo_interface__
        == gc.__geo_interface__
    )


def test_eq() -> None:
    poly1 = geometry.Polygon([(0, 0), (1, 1), (1, 0), (0, 0)])
    e = [(0, 0), (0, 2), (2, 2), (2, 0), (0, 0)]
    i = [(1, 0), (0.5, 0.5), (1, 1), (1.5, 0.5), (1, 0)]
    poly2 = geometry.Polygon(e, [i])
    p0 = geometry.Point(0, 0)
    p1 = geometry.Point(-1, -1)
    ring = geometry.LinearRing([(0, 0), (1, 1), (1, 0), (0, 0)])
    line = geometry.LineString([(0, 0), (1, 1)])
    gc1 = geometry.GeometryCollection([poly1, poly2, p0, p1, ring, line])
    gc2 = geometry.GeometryCollection([poly1, poly2, p0, p1, ring, line])

    assert gc1 == gc2


def test_neq_len() -> None:
    poly1 = geometry.Polygon([(0, 0), (1, 1), (1, 0), (0, 0)])
    e = [(0, 0), (0, 2), (2, 2), (2, 0), (0, 0)]
    i = [(1, 0), (0.5, 0.5), (1, 1), (1.5, 0.5), (1, 0)]
    poly2 = geometry.Polygon(e, [i])
    p0 = geometry.Point(0, 0)
    p1 = geometry.Point(-1, -1)
    ring = geometry.LinearRing([(0, 0), (1, 1), (1, 0), (0, 0)])
    line = geometry.LineString([(0, 0), (1, 1)])
    gc1 = geometry.GeometryCollection([poly1, poly2, p0, p1, ring, line])
    gc2 = geometry.GeometryCollection([poly1, poly2, p0, p1, ring])

    assert gc1 != gc2


def test_neq_sort() -> None:
    poly1 = geometry.Polygon([(0, 0), (1, 1), (1, 0), (0, 0)])
    e = [(0, 0), (0, 2), (2, 2), (2, 0), (0, 0)]
    i = [(1, 0), (0.5, 0.5), (1, 1), (1.5, 0.5), (1, 0)]
    poly2 = geometry.Polygon(e, [i])
    p0 = geometry.Point(0, 0)
    p1 = geometry.Point(-1, -1)
    ring = geometry.LinearRing([(0, 0), (1, 1), (1, 0), (0, 0)])
    line = geometry.LineString([(0, 0), (1, 1)])
    gc1 = geometry.GeometryCollection([poly1, poly2, p0, p1, ring, line])
    gc2 = geometry.GeometryCollection([poly1, poly2, p0, p1, line, line])

    assert gc1 != gc2


def test_neq_type() -> None:
    line = geometry.LineString([(0, 0), (1, 1)])
    gc1 = geometry.GeometryCollection([line])

    assert gc1 != line


def test_neq_coords() -> None:
    p0 = geometry.Point(0, 0)
    p1 = geometry.Point(-1, -1)
    p2 = geometry.Point(-1, -2)
    gc1 = geometry.GeometryCollection([p0, p1])
    gc2 = geometry.GeometryCollection([p0, p2])

    assert gc1 != gc2


def test_neq_interface() -> None:
    line = geometry.LineString([(0, 0), (1, 1)])
    gc1 = geometry.GeometryCollection([line])

    assert gc1 != object()


def test_convex_hull() -> None:
    p0 = geometry.Point(0, 0)
    p1 = geometry.Point(-1, -1)
    p2 = geometry.Point(-1, -2)
    line = geometry.LineString([(0, 0), (3, 1)])
    poly1 = geometry.Polygon([(0, 0), (1, 1), (1, 0), (0, 0)])
    e = [(0, 0), (0, 2), (2, 2), (2, 0), (0, 0)]
    i = [(1, 0), (0.5, 0.5), (1, 1), (1.5, 0.5), (1, 0)]
    poly2 = geometry.Polygon(e, [i])
    gc = geometry.GeometryCollection([p0, p1, p2, line, poly1, poly2])

    assert gc.convex_hull == geometry.Polygon(
        ((-1, -2), (2, 0), (3, 1), (2, 2), (0, 2), (-1, -1), (-1, -2)),
    )


def test_is_empty() -> None:
    gc = geometry.GeometryCollection([])

    assert gc.is_empty


@given(st.integers(1, 100), st.integers(1, 100))
def test_truthy_empty_member(x: int, y: int) -> None:
    """Keep truthy external members but skip empty ones in spatial results."""

    class Empty:
        """Report emptiness independently of truthiness."""

        is_empty = True

    member = cast("geometry.Point", Empty())
    collection = geometry.GeometryCollection([member])
    assert len(collection) == 1
    assert collection.is_empty
    assert collection.bounds == ()
    assert collection.__geo_interface__["geometries"] == ()

    point = geometry.Point(x, y)
    mixed = geometry.GeometryCollection([member, point])
    assert len(mixed) == 2
    assert not mixed.is_empty
    assert mixed.bounds == point.bounds
    assert mixed.__geo_interface__["geometries"] == (point.__geo_interface__,)


class _TruthyCollection(geometry.GeometryCollection):
    """Remain truthy even when empty."""

    @override
    def __bool__(self) -> bool:
        return True


def test_truthy_empty_collection_subclass() -> None:
    """A nested collection can override the default truth test."""
    collection = geometry.GeometryCollection([_TruthyCollection([])])
    assert collection.is_empty
    assert collection.bounds == ()


def test_deep_truthy_collection_subclass() -> None:
    """Custom truth tests must not make inherited emptiness checks recurse."""
    nested = _TruthyCollection([geometry.Point(1, 2)])
    same = _TruthyCollection([geometry.Point(1, 2)])
    empty = _TruthyCollection([])
    for _ in range(sys.getrecursionlimit()):
        nested = _TruthyCollection([nested])
        same = _TruthyCollection([same])
        empty = _TruthyCollection([empty])

    assert nested.bounds == (1, 2, 1, 2)
    assert len(nested.__geo_interface__["geometries"]) == 1
    assert feature.Feature(nested) == feature.Feature(same)
    assert empty.is_empty
    assert empty.bounds == ()
    assert empty.__geo_interface__["geometries"] == ()
    assert feature.Feature(empty) != feature.Feature(empty)


def test_nested_collection_emptiness_override() -> None:
    """A custom emptiness check takes precedence over the stored members."""

    class Empty(_TruthyCollection):
        """Report an empty collection regardless of its contents."""

        @property
        @override
        def is_empty(self) -> bool:
            """Ignore the stored point."""
            return True

    collection = geometry.GeometryCollection([Empty([geometry.Point(1, 2)])])
    assert collection.is_empty
    assert collection.bounds == ()


def test_empty_wkt() -> None:
    gc = geometry.GeometryCollection([])

    assert gc.wkt == "GEOMETRYCOLLECTION EMPTY"


def test_repr_empty() -> None:
    gc = geometry.GeometryCollection([])

    assert repr(gc) == "GeometryCollection(())"


def test_empty_bounds() -> None:
    gc = geometry.GeometryCollection([])

    assert gc.bounds == ()


def test_multipoint_wkt() -> None:
    multipoint = geometry.MultiPoint([(0, 0), (1, 1), (1, 2), (2, 2)])
    gc = geometry.GeometryCollection([multipoint])

    assert gc.wkt == "GEOMETRYCOLLECTION (MULTIPOINT ((0 0), (1 1), (1 2), (2 2)))"


def test_multipoint_repr() -> None:
    multipoint = geometry.MultiPoint([(0, 0), (1, 1), (1, 2), (2, 2)])
    gc = geometry.GeometryCollection([multipoint])

    assert (
        repr(gc)
        == "GeometryCollection((MultiPoint(((0, 0), (1, 1), (1, 2), (2, 2))),))"
    )


def test_multipoint_geo_interface() -> None:
    multipoint = geometry.MultiPoint([(0, 0), (1, 1), (1, 2), (2, 2)])
    gc = geometry.GeometryCollection([multipoint])

    assert gc.__geo_interface__ == {
        "type": "GeometryCollection",
        "geometries": (
            {
                "type": "MultiPoint",
                "coordinates": ((0, 0), (1, 1), (1, 2), (2, 2)),
                "bbox": (0, 0, 2, 2),
            },
        ),
    }


def test_nested_geometry_collection() -> None:
    multipoint = geometry.MultiPoint([(0, 0), (1, 1), (1, 2), (2, 2)])
    gc1 = geometry.GeometryCollection([geometry.Point(0, 0), multipoint])
    line = geometry.LineString([(0, 0), (3, 1)])
    gc2 = geometry.GeometryCollection([gc1, line])
    poly1 = geometry.Polygon([(0, 0), (1, 1), (1, 0), (0, 0)])
    gc3 = geometry.GeometryCollection([gc2, poly1])

    assert gc3.wkt == (
        "GEOMETRYCOLLECTION (GEOMETRYCOLLECTION (GEOMETRYCOLLECTION ("
        "POINT (0 0), MULTIPOINT ((0 0), (1 1), (1 2), (2 2))), "
        "LINESTRING (0 0, 3 1)), POLYGON ((0 0, 1 1, 1 0, 0 0)))"
    )


def test_nested_geometry_collection_geo_interface() -> None:
    multipoint = geometry.MultiPoint([(0, 0), (1, 1), (1, 2), (2, 2)])
    gc1 = geometry.GeometryCollection([geometry.Point(0, 0), multipoint])
    line = geometry.LineString([(0, 0), (3, 1)])
    gc2 = geometry.GeometryCollection([gc1, line])
    poly1 = geometry.Polygon([(0, 0), (1, 1), (1, 0), (0, 0)])
    gc3 = geometry.GeometryCollection([gc2, poly1])
    assert gc3.__geo_interface__ == {
        "geometries": (
            {
                "geometries": (
                    {
                        "geometries": (
                            {
                                "bbox": (0, 0, 0, 0),
                                "coordinates": (0, 0),
                                "type": "Point",
                            },
                            {
                                "bbox": (0, 0, 2, 2),
                                "coordinates": ((0, 0), (1, 1), (1, 2), (2, 2)),
                                "type": "MultiPoint",
                            },
                        ),
                        "type": "GeometryCollection",
                    },
                    {
                        "bbox": (0, 0, 3, 1),
                        "coordinates": ((0, 0), (3, 1)),
                        "type": "LineString",
                    },
                ),
                "type": "GeometryCollection",
            },
            {
                "bbox": (0, 0, 1, 1),
                "coordinates": (((0, 0), (1, 1), (1, 0), (0, 0)),),
                "type": "Polygon",
            },
        ),
        "type": "GeometryCollection",
    }


def test_nested_geometry_collection_eq() -> None:
    multipoint = geometry.MultiPoint([(0, 0), (1, 1), (1, 2), (2, 2)])
    gc1 = geometry.GeometryCollection([geometry.Point(0, 0), multipoint])
    line = geometry.LineString([(0, 0), (3, 1)])
    gc2 = geometry.GeometryCollection([gc1, line])
    poly1 = geometry.Polygon([(0, 0), (1, 1), (1, 0), (0, 0)])
    gc3 = geometry.GeometryCollection([gc2, poly1])
    gc4 = geometry.GeometryCollection([gc2, poly1])

    assert gc3 == gc4


def test_nested_geometry_collection_neq() -> None:
    multipoint = geometry.MultiPoint([(0, 0), (1, 1), (1, 2), (2, 2)])
    gc1 = geometry.GeometryCollection([geometry.Point(0, 0), multipoint])
    gc1_1 = geometry.GeometryCollection(
        [geometry.Point(0, 0), multipoint, geometry.Point(0, 0)],
    )
    line = geometry.LineString([(0, 0), (3, 1)])
    gc2 = geometry.GeometryCollection([gc1, line])
    gc2_1 = geometry.GeometryCollection([gc1_1, line])
    poly1 = geometry.Polygon([(0, 0), (1, 1), (1, 0), (0, 0)])
    gc3 = geometry.GeometryCollection([gc2, poly1])
    gc4 = geometry.GeometryCollection([gc2_1, poly1])

    assert gc3 != gc4


def test_geometry_collection_neq_when_empty() -> None:
    gc1 = geometry.GeometryCollection([])
    gc2 = geometry.GeometryCollection([geometry.Point(0, 0)])

    assert gc1 != gc2
    assert gc2 != gc1
    assert gc1 != gc1  # noqa: PLR0124


def test_nested_geometry_collection_repr_eval() -> None:
    multipoint = geometry.MultiPoint([(0, 0), (1, 1), (1, 2), (2, 2)])
    gc1 = geometry.GeometryCollection([geometry.Point(0, 0), multipoint])
    line1 = geometry.LineString([(0, 0), (3, 1)])
    gc2 = geometry.GeometryCollection([gc1, line1])
    poly1 = geometry.Polygon([(0, 0), (1, 1), (1, 0), (0, 0)])
    e = [(0, 0), (0, 2), (2, 2), (2, 0), (0, 0)]
    i = [(1, 0), (0.5, 0.5), (1, 1), (1.5, 0.5), (1, 0)]
    poly2 = geometry.Polygon(e, [i])
    p0 = geometry.Point(0, 0)
    p1 = geometry.Point(-1, -1)
    ring = geometry.LinearRing([(0, 0), (1, 1), (1, 0), (0, 0)])
    line = geometry.LineString([(0, 0), (1, 1)])
    gc = geometry.GeometryCollection([gc2, poly1, poly2, p0, p1, ring, line])

    assert (
        eval(
            repr(gc),
            {},
            {
                "LinearRing": geometry.LinearRing,
                "Polygon": geometry.Polygon,
                "Point": geometry.Point,
                "LineString": geometry.LineString,
                "GeometryCollection": geometry.GeometryCollection,
                "MultiPoint": geometry.MultiPoint,
            },
        ).__geo_interface__
        == gc.__geo_interface__
    )


def test_multipoint_collection_wkt_roundtrip() -> None:
    gc = geometry.GeometryCollection((geometry.MultiPoint(((0.0, 0.0),)),))
    assert from_wkt(str(gc)) == gc


def test_multi_geometry_collection_wkt() -> None:
    multipoint = geometry.MultiPoint([(0, 0), (1, 1), (1, 2), (2, 2)])
    line = geometry.LineString([(0, 0), (3, 1)])
    lines = geometry.MultiLineString(
        ([(0, 0), (1, 1), (1, 2), (2, 2)], [[0.0, 0.0], [1.0, 2.0]]),
    )
    polys = geometry.MultiPolygon(
        [
            (
                ((0.0, 0.0), (0.0, 1.0), (1.0, 1.0), (1.0, 0.0)),
                (((0.1, 0.1), (0.1, 0.2), (0.2, 0.2), (0.2, 0.1)),),
            ),
            (((0, 0), (0, 1), (1, 1), (1, 0)),),
            (
                ((0, 0), (0, 1), (1, 1), (1, 0)),
                (((0.1, 0.1), (0.1, 0.2), (0.2, 0.2), (0.2, 0.1)),),
            ),
            (((0.0, 0.0), (0.0, 1.0), (1.0, 1.0), (1.0, 0.0)),),
        ],
        unique=True,
    )
    ring = geometry.LinearRing([(0, 0), (1, 1), (1, 0), (0, 0)])
    gc = geometry.GeometryCollection([multipoint, line, lines, polys, ring])

    assert from_wkt(str(gc)) == gc


def test_nested_geometry_collections_wkt() -> None:
    multipoint = geometry.MultiPoint([(0, 0), (1, 1), (1, 2), (2, 2)])
    gc1 = geometry.GeometryCollection([geometry.Point(0, 0), multipoint])
    line = geometry.LineString([(0, 0), (3, 1)])
    gc2 = geometry.GeometryCollection([gc1, line])
    poly1 = geometry.Polygon([(0, 0), (1, 1), (1, 0), (0, 0)])
    gc3 = geometry.GeometryCollection([gc2, poly1])

    assert from_wkt(str(gc3)) == gc3


def test_not_equal_to_object_without_geo_interface() -> None:
    collection = geometry.GeometryCollection([geometry.Point(1, 2)])

    assert collection != object()
    assert collection != mock.Mock(__geo_interface__=None)
