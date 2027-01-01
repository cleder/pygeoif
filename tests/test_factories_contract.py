"""Test what users of the geometry factories rely on, errors included."""

import subprocess
import sys
from inspect import Parameter
from inspect import signature

import pytest

from pygeoif import factories
from pygeoif import geometry
from pygeoif.geometry.polygon import orient


def test_force_3d_point_with_given_z() -> None:
    """A 2D point is put at the given altitude, not its negation."""
    p3d = factories.force_3d(geometry=geometry.Point(1, 2), z=5)

    assert p3d == geometry.Point(1, 2, 5)


@pytest.mark.parametrize(
    ("force", "point", "expected"),
    [
        (factories.force_2d, geometry.Point(1, 2, 5), geometry.Point(1, 2)),
        (factories.force_3d, geometry.Point(1, 2), geometry.Point(1, 2, 0)),
    ],
)
def test_force_context_warns_at_call_site(force, point, expected) -> None:
    with pytest.warns(DeprecationWarning, match="context.*geometry") as caught:
        result = force(context=point)

    assert result == expected
    assert len(caught) == 1
    assert caught[0].filename == __file__


@pytest.mark.parametrize("force", [factories.force_2d, factories.force_3d])
def test_force_requires_one_geometry(force) -> None:
    point = geometry.Point(1, 2)

    with pytest.raises(TypeError, match=r"multiple values.*'geometry'"):
        force(geometry=point, context=point)
    with pytest.raises(TypeError, match=r"multiple values.*'geometry'"):
        force(point, context=point)
    with pytest.raises(TypeError, match=r"missing.*'geometry'"):
        force()


@pytest.mark.parametrize("force", [factories.force_2d, factories.force_3d])
def test_force_geometry_argument_does_not_warn(force, recwarn) -> None:
    point = geometry.Point(1, 2)

    assert force(geometry=point) == force(point)
    assert not recwarn

    first = next(iter(signature(force).parameters.values()))
    assert first.name == "geometry"
    assert first.default is Parameter.empty


def test_polygon_orient_is_available_after_plain_import() -> None:
    code = (
        "import pygeoif\n"
        "assert pygeoif.geometry.polygon.orient is pygeoif.orient"
        " is pygeoif.factories.orient"
    )
    subprocess.run([sys.executable, "-c", code], check=True)  # noqa: S603


@pytest.mark.parametrize(
    ("sign", "ccw", "expected"),
    [
        (False, None, False),
        (True, None, True),
        (0, None, True),
        (-0.0, None, True),
        (float("nan"), None, True),
        (-1.0, None, False),
        (-1.0, True, True),
        (1.0, False, False),
        (None, True, True),
    ],
)
def test_orient_sign_and_ccw(sign, ccw, expected) -> None:
    polygon = geometry.Polygon([(0, 0), (4, 0), (0, 4)], [[(1, 1), (1, 2), (2, 1)]])

    oriented = orient(polygon, sign, ccw=ccw)

    assert oriented.exterior.is_ccw is expected
    assert [ring.is_ccw for ring in oriented.interiors] == [not expected]


def test_orient_rejects_none_as_sign() -> None:
    polygon = geometry.Polygon([(0, 0), (4, 0), (0, 4)])

    with pytest.raises(TypeError, match="sign and ccw cannot both be None"):
        orient(polygon, None)


def test_orient_keeps_zero_area_ring_order() -> None:
    """A degenerate ring has no winding, so the caller's vertex order is kept."""
    collinear = ((0, 0), (1, 1), (2, 2), (0, 0))

    oriented = factories.orient(geometry.Polygon(collinear), True)

    assert oriented.exterior.coords == collinear


def test_orient_default_is_counter_clockwise() -> None:
    """Reversing the default would silently flip the winding of geometries."""
    ext = [(0, 0), (0, 2), (2, 2), (2, 0), (0, 0)]
    int_1 = [(0.5, 0.25), (1.5, 0.25), (1.5, 1.25), (0.5, 1.25), (0.5, 0.25)]

    oriented = factories.orient(geometry.Polygon(ext, [int_1]))

    assert list(oriented.exterior.coords) == ext[::-1]
    assert list(next(iter(oriented.interiors)).coords) == int_1[::-1]


def test_orient_ccw_none_uses_default_sign() -> None:
    polygon = geometry.Polygon([(0, 0), (0, 4), (4, 0)])

    oriented = orient(polygon, ccw=None)

    assert oriented.exterior.is_ccw is True


def test_orient_reverses_ring_with_smallest_representable_area() -> None:
    """A tiny but non-zero area still has a winding, which orient() corrects."""
    clockwise = ((0, 0), (0, 1), (1e-323, 0), (0, 0))
    counter_clockwise = clockwise[::-1]

    ccw = factories.orient(geometry.Polygon(clockwise), True)
    cw = factories.orient(geometry.Polygon(counter_clockwise), False)

    assert ccw.exterior.coords == counter_clockwise
    assert cw.exterior.coords == clockwise


@pytest.mark.parametrize(
    ("wkt", "reason"),
    [
        ("POINT (1 2, 3 4)", "Wrong number of elements for POINT"),
        ("POINT (nan 1)", r"Not a number: NAN$"),
        ("(1 2)", r": Expected a geometry type followed by parentheses$"),
        (
            "MULTIPOLYGON (((0 0, 1 1, 1 0)), 2 2)",
            r": Expected a polygon in parentheses$",
        ),
        ("POINT (1 2))", r": Unbalanced parentheses$"),
        ("POINT (1 2", r": Unbalanced parentheses$"),
        ("POINT Z (1 2)", r": Z requires three coordinates for every point$"),
        ("POINT (1)", r": A point needs two or three coordinates$"),
        ("POINT (1 2 3 4)", r": A point needs two or three coordinates$"),
        ("POLYGON (1 2)", r": Expected a list of points in parentheses$"),
        ("POINT (1 1), POINT (2 2)", r": Expected a single geometry$"),
    ],
)
def test_wkt_error_says_what_is_wrong(wkt: str, reason: str) -> None:
    """A user with malformed WKT is told what to correct."""
    with pytest.raises(factories.WKTParserError, match=reason):
        factories.from_wkt(wkt)


def test_wkt_srid_prefix_is_ignored() -> None:
    """Users loading SRID-prefixed (EWKT) data get the geometry, not an error."""
    point = factories.from_wkt("SRID=4326;POINT (1 2)")

    assert point == geometry.Point(1, 2)


def test_shape_of_object_without_geo_interface_says_so() -> None:
    """A caller passing shape() something with no geometry is told why."""
    with pytest.raises(
        TypeError,
        match=r"^Object does not implement __geo_interface__$",
    ):
        factories.shape({})


def test_shape_names_the_unsupported_type() -> None:
    """A caller passing an unsupported geometry type is told which one it is."""
    with pytest.raises(NotImplementedError, match="Tin is not implemented"):
        factories.shape({"type": "Tin", "coordinates": []})
