"""
Run shared public API scenarios against Shapely and pygeoif.

Every scenario also runs against Shapely alone, without its xfail marker, so that a
marker can not hide a problem on the Shapely side. When a gap closes, remove its
marker to keep the scenario passing.
"""

from importlib import import_module
from math import nan
from types import SimpleNamespace

import pytest

import pygeoif
from pygeoif.exceptions import WKTParserError

pytest.importorskip("pytest", minversion="8.4")  # for RaisesExc in xfail
shapely = pytest.importorskip("shapely", minversion="2.1")

SHELL = ((0.25, 0.25), (4.25, 0.25), (0.25, 4.25), (0.25, 0.25))
HOLE = ((1.25, 1.25), (1.25, 2.25), (2.25, 1.25), (1.25, 1.25))
POINT_M = "POINT M (1.25 2.5 3.75)"
POINT_ZM = "POINT ZM (1.25 2.5 3.75 4.5)"
MULTIPART_TYPES = (
    "MultiPoint",
    "MultiLineString",
    "MultiPolygon",
    "GeometryCollection",
)
GEOMETRY_TYPES = ("Point", "LineString", "LinearRing", "Polygon", *MULTIPART_TYPES)
LINE_MINIMUM_MESSAGE = "point array must contain 0 or >1 elements"
NEAR_OFFSET = 1e-10
M_REJECTED = pytest.RaisesExc(
    WKTParserError,
    match=r"^Cannot parse POINT Z?M \([^)]*\): M values are not supported$",
)


def resolve(package, path):
    module, _, name = f"{package.__name__}.{path}".rpartition(".")
    return getattr(import_module(module), name)


def gap(ticket, raises):
    return pytest.mark.xfail(strict=True, reason=ticket, raises=raises)


def missing(geometry_type, attribute):
    # Only the public attribute itself may be missing. Errors raised inside an
    # implemented property fail the case.
    message = f"^'{geometry_type}' object has no attribute '{attribute}'$"
    return pytest.RaisesExc(AttributeError, match=message)


def case(scenario, *args: object, name=None, marks=(), approximate=False):
    return pytest.param(
        scenario,
        args,
        approximate,
        id=name or scenario.__name__,
        marks=marks,
    )


def geometries(package, offset=0.0):
    # common_properties builds all these fixtures in a passing case.
    vertex = (0.25 + offset, 0.25)
    shell = (vertex, (5.25, 0.75), (0.75, 4.25), vertex)
    line = shell[:3]
    other = ((6.75, -1.25), (8.25, -0.75), (7.5, 2.25))
    point = package.Point(*vertex)
    polygon = package.Polygon(shell, [HOLE])
    return {
        "Point": point,
        "LineString": package.LineString(line),
        "LinearRing": package.LinearRing(shell),
        "Polygon": polygon,
        "MultiPoint": package.MultiPoint([vertex, other[0]]),
        "MultiLineString": package.MultiLineString([line, other]),
        "MultiPolygon": package.MultiPolygon([(shell, []), (other, [])]),
        "GeometryCollection": package.GeometryCollection(
            [point, package.LineString(other), polygon],
        ),
    }


def common_properties(package):
    return tuple(
        (geom.geom_type, geom.bounds, geom.is_empty, geom.has_z)
        for offset in (0.0, NEAR_OFFSET)
        for geom in geometries(package, offset).values()
    )


def point_properties(package):
    point = package.geometry.Point(1.25, 2.5, 3.75)
    return (
        tuple(point.coords),
        point.x,
        point.y,
        point.z,
        point.bounds,
        point.geom_type,
        point.is_empty,
        point.has_z,
        point.wkt,
    )


def polygon_properties(package):
    polygon = package.Polygon(SHELL, [HOLE])
    return tuple(polygon.exterior.coords), polygon.exterior.is_ccw, polygon.has_z


def point_immutable(package, coordinates):
    point = package.Point(*coordinates)
    with pytest.raises(AttributeError):
        point.x = 3.75


def geo_interface(geometry):
    interface = geometry.__geo_interface__
    return interface["type"], interface["coordinates"]


def from_wkt(package):
    return geo_interface(package.from_wkt("LINESTRING (1.25 2.5, 3.25 4.5)"))


def shape_from_three_coordinates(package):
    shape = resolve(package, "geometry.shape")
    point = shape({"type": "Point", "coordinates": (1.25, 2.5, 3.75)})
    return tuple(point.coords), point.has_z, point.z


def mapping(package):
    result = resolve(package, "geometry.mapping")(package.Point(1.25, 2.5))
    return result["type"], result["coordinates"]


def force_dimensions(package):
    point = package.Point(1.25, 2.5)
    elevated = package.force_3d(point, z=3.75)
    return tuple(elevated.coords), tuple(package.force_2d(elevated).coords)


def box(package, path):
    return resolve(package, path)(0.25, 0.25, 4.25, 4.25).bounds


def orient(package, kwargs):
    polygon = package.Polygon(SHELL)
    oriented = resolve(package, "geometry.polygon.orient")(polygon, **kwargs)
    return oriented.exterior.is_ccw


def force_geometry_keyword(package, path):
    return tuple(resolve(package, path)(geometry=package.Point(1.25, 2.5)).coords)


def error_name(package, path):
    return resolve(package, path).__name__


def invalid_wkt_caught_by_geos_exception(package):
    with pytest.raises(resolve(package, "errors.GEOSException")):
        package.from_wkt("POINT (broken)")


def coordinate_types(package):
    point = package.Point(1, 2, 3)
    values = (*point.coords[0], point.x, point.y, point.z)
    return tuple(type(value) for value in values)


def trimmed_wkt(package):
    return package.Point(1.0, 2.0).wkt


def ring_spacing(package):
    return package.Polygon(SHELL, [HOLE]).wkt


def part_spacing(package, geometry_type):
    return geometries(package)[geometry_type].wkt


def geoms_sequence(package, geometry_type):
    geoms = geometries(package)[geometry_type].geoms
    return len(geoms), geo_interface(geoms[0]), geo_interface(geoms[1])


def interiors_sequence(package):
    interiors = package.Polygon(SHELL, [HOLE]).interiors
    return len(interiors), tuple(interiors[0].coords)


def line_has_geoms(package):
    return hasattr(geometries(package)["LineString"], "geoms")


def no_multipart_len(package, geometry_type):
    geom = geometries(package)[geometry_type]
    with pytest.raises(TypeError):
        len(geom)


def polygon_coords_raise(package):
    polygon = package.Polygon(SHELL)
    with pytest.raises(NotImplementedError):
        _ = polygon.coords


def consecutive_duplicates(package):
    return tuple(package.LineString([(1.25, 2.5), (1.25, 2.5), (3.25, 4.5)]).coords)


def minimum_error(package, reference_error, message):
    if package is shapely:
        return pytest.raises(reference_error, match=message)
    return pytest.raises((ValueError, WKTParserError))


def line_minimum(package):
    with minimum_error(package, shapely.errors.GEOSException, LINE_MINIMUM_MESSAGE):
        package.LineString([(1.25, 2.5)])


def ring_minimum(package):
    with minimum_error(
        package,
        ValueError,
        "A linearring requires at least 4 coordinates",
    ):
        package.LinearRing([(1.25, 2.5), (3.25, 4.5)])


def invalid_wkt_minimum(package, wkt, message):
    with minimum_error(package, shapely.errors.GEOSException, message):
        package.from_wkt(wkt)


def point_from_pair(package):
    return tuple(package.Point((1.25, 2.5)).coords)


def line_from_points(package):
    return tuple(
        package.LineString([package.Point(1.25, 2.5), package.Point(3.25, 4.5)]).coords,
    )


def built_from_line(package, geometry_type):
    line = geometries(package)["LineString"]
    argument = [line] if geometry_type == "MultiLineString" else line
    return resolve(package, geometry_type)(argument).bounds


def multipolygon_from_polygons(package):
    multipolygon = package.MultiPolygon([package.Polygon(SHELL)])
    geom_type, coordinates = geo_interface(multipolygon)
    return geom_type, tuple(coordinates)


def empty_geometry(package, geometry_type):
    if geometry_type == "Point":
        return package.Point() if package is shapely else package.Point(nan, nan)
    return resolve(package, geometry_type)([])


def empty_is_empty(package):
    assert all(empty_geometry(package, kind).is_empty for kind in GEOMETRY_TYPES)


def empty_has_z(package, geometry_type):
    assert empty_geometry(package, geometry_type).has_z is False


def equal_geometries(package):
    first = geometries(package)
    second = geometries(package)
    return tuple(first[kind] == second[kind] for kind in GEOMETRY_TYPES)


def near_geometries(package, geometry_type):
    # This changes an input coordinate while staying within pygeoif's tolerance.
    return (
        geometries(package)[geometry_type]
        == geometries(package, NEAR_OFFSET)[geometry_type]
    )


def foreign_geo_interface_equality(package, geometry_type):
    geom = geometries(package)[geometry_type]
    return geom == SimpleNamespace(__geo_interface__=geom.__geo_interface__)


def equal_hashes(package, geometry_type):
    first = geometries(package)[geometry_type]
    second = geometries(package)[geometry_type]
    return hash(first) == hash(second)


def measurement(package, geometry_type, attribute):
    return (getattr(geometries(package)[geometry_type], attribute),)


def centroid_coordinates(package, geometry_type):
    centroid = geometries(package)[geometry_type].centroid
    assert centroid.geom_type == "Point"
    return centroid.coords[0]


def ordinary_has_m(package):
    return package.Point(1.25, 2.5).has_m


def measured_dimensions(package):
    point = package.from_wkt(POINT_M)
    return point.has_m, point.has_z


def measure_value(package):
    return package.from_wkt(POINT_M).m


def zm_dimensions_and_values(package):
    point = package.from_wkt(POINT_ZM)
    assert point.has_z is True
    assert point.has_m is True
    return point.z, point.m


def measured_wkt(package, wkt):
    return package.from_wkt(wkt).wkt


def measured_geo_interface(package):
    return geo_interface(package.from_wkt(POINT_M))


def shape_from_measured_point(package):
    point = package.from_wkt(POINT_M)
    # not through geometry.shape, which is the gap of #427
    shape = package.shape if package is pygeoif else package.geometry.shape
    shaped = shape(point.__geo_interface__)
    assert shaped.has_z is True
    assert shaped.has_m is False
    return shaped.z


CASES = [
    case(point_properties),
    case(polygon_properties),
    case(point_immutable, (1, 2), name="integer_point_immutable"),
    case(point_immutable, (1.0, 2.0), name="float_point_immutable"),
    case(from_wkt),
    case(force_dimensions),
    case(equal_geometries),
    case(common_properties),
    case(shape_from_three_coordinates, marks=gap("#427", AttributeError)),
    case(mapping, marks=gap("#427", AttributeError)),
    case(
        box,
        "geometry.box",
        name="geometry_box",
        marks=gap("#427", AttributeError),
    ),
    case(
        box,
        "box",
        name="top_level_box",
        marks=gap("#427", AttributeError),
    ),
    case(
        orient,
        {},
        marks=gap("#427", (ModuleNotFoundError, AttributeError)),
    ),
    case(
        orient,
        {"sign": -1.0},
        name="orient_sign",
        marks=gap(
            "#427",
            (ModuleNotFoundError, AttributeError, TypeError, AssertionError),
        ),
    ),
    case(
        force_geometry_keyword,
        "force_2d",
        name="force_2d_geometry_keyword",
        marks=gap("#427", TypeError),
    ),
    case(
        force_geometry_keyword,
        "force_3d",
        name="force_3d_geometry_keyword",
        marks=gap("#427", TypeError),
    ),
    case(
        error_name,
        "errors.ShapelyError",
        name="shapely_error",
        marks=gap("#428", (ModuleNotFoundError, AttributeError)),
    ),
    case(
        error_name,
        "errors.GEOSException",
        name="geos_exception",
        marks=gap("#428", (ModuleNotFoundError, AttributeError)),
    ),
    case(
        error_name,
        "errors.DimensionError",
        name="dimension_error",
        marks=gap("#428", (ModuleNotFoundError, AttributeError)),
    ),
    case(
        invalid_wkt_caught_by_geos_exception,
        marks=gap("#428", (ModuleNotFoundError, AttributeError, WKTParserError)),
    ),
    case(coordinate_types, marks=gap("#429", AssertionError)),
    case(trimmed_wkt, marks=gap("#429", AssertionError)),
    case(ring_spacing, marks=gap("#429", AssertionError)),
    *(
        case(
            part_spacing,
            kind,
            name=f"part_spacing_{kind}",
            marks=gap("#429", AssertionError),
        )
        for kind in ("MultiLineString", "MultiPolygon")
    ),
    *(
        case(
            geoms_sequence,
            kind,
            name=f"geoms_sequence_{kind}",
            marks=gap("#430", TypeError),
        )
        for kind in MULTIPART_TYPES
    ),
    case(interiors_sequence, marks=gap("#430", TypeError)),
    case(line_has_geoms, marks=gap("#430", AssertionError)),
    *(
        case(
            no_multipart_len,
            kind,
            name=f"no_len_{kind}",
            marks=gap("#430", pytest.fail.Exception),
        )
        for kind in MULTIPART_TYPES
    ),
    case(polygon_coords_raise, marks=gap("#430", pytest.fail.Exception)),
    case(consecutive_duplicates, marks=gap("#431", AssertionError)),
    case(line_minimum, marks=gap("#431", pytest.fail.Exception)),
    case(ring_minimum, marks=gap("#431", pytest.fail.Exception)),
    case(
        invalid_wkt_minimum,
        "LINESTRING (1.25 2.5)",
        LINE_MINIMUM_MESSAGE,
        name="wkt_line_minimum",
        marks=gap("#431", pytest.fail.Exception),
    ),
    case(
        invalid_wkt_minimum,
        "LINEARRING (1.25 2.5, 1.25 2.5)",
        "Invalid number of points in LinearRing",
        name="wkt_ring_minimum",
        marks=gap("#431", pytest.fail.Exception),
    ),
    case(point_from_pair),
    case(line_from_points),
    case(multipolygon_from_polygons),
    *(
        case(
            built_from_line,
            kind,
            name=f"{kind}_from_line",
            marks=gap("#431", TypeError),
        )
        for kind in ("LineString", "LinearRing", "Polygon", "MultiLineString")
    ),
    case(empty_is_empty),
    case(empty_has_z, "Point", name="empty_has_z_Point"),
    *(
        case(
            empty_has_z,
            kind,
            name=f"empty_has_z_{kind}",
            marks=gap("#431", AssertionError),
        )
        for kind in GEOMETRY_TYPES[1:]
    ),
    *(
        case(
            near_geometries,
            kind,
            name=f"exact_equality_{kind}",
            marks=gap("#432", AssertionError),
        )
        for kind in GEOMETRY_TYPES
    ),
    *(
        case(
            foreign_geo_interface_equality,
            kind,
            name=f"foreign_equality_{kind}",
            marks=gap("#432", AssertionError),
        )
        for kind in ("Point", "GeometryCollection")
    ),
    *(
        case(
            equal_hashes,
            kind,
            name=f"equal_hashes_{kind}",
            marks=gap("#432", TypeError),
        )
        for kind in GEOMETRY_TYPES
    ),
    *(
        case(
            measurement,
            kind,
            attribute,
            name=f"{attribute}_{kind}",
            approximate=True,
            marks=gap("#433", missing(kind, attribute)),
        )
        for attribute in ("area", "length")
        for kind in GEOMETRY_TYPES
    ),
    *(
        case(
            centroid_coordinates,
            kind,
            name=f"centroid_{kind}",
            approximate=True,
            marks=gap(
                "#433",
                AssertionError if kind == "LinearRing" else missing(kind, "centroid"),
            ),
        )
        for kind in GEOMETRY_TYPES
    ),
    case(ordinary_has_m, marks=gap("#434", missing("Point", "has_m"))),
    case(measured_dimensions, marks=gap("#434", M_REJECTED)),
    case(measure_value, marks=gap("#434", M_REJECTED)),
    case(
        zm_dimensions_and_values,
        marks=gap("#434", M_REJECTED),
    ),
    case(
        measured_wkt,
        POINT_M,
        name="wkt_m",
        marks=gap("#434", M_REJECTED),
    ),
    case(
        measured_wkt,
        POINT_ZM,
        name="wkt_zm",
        marks=gap("#434", M_REJECTED),
    ),
    case(measured_geo_interface, marks=gap("#434", M_REJECTED)),
    case(
        shape_from_measured_point,
        marks=gap("#434", M_REJECTED),
    ),
]


@pytest.mark.parametrize(
    ("scenario", "args"),
    [pytest.param(*param.values[:2], id=param.id) for param in CASES],
)
def test_shapely_reference(scenario, args) -> None:
    """Run the scenario on Shapely, where no failure is expected."""
    scenario(shapely, *args)


@pytest.mark.parametrize(("scenario", "args", "approximate"), CASES)
def test_shapely_conformance(scenario, args, approximate) -> None:
    """Compare pygeoif's normalized result with the Shapely reference."""
    expected = scenario(shapely, *args)
    if approximate:
        expected = tuple(pytest.approx(value, rel=1e-12, abs=0) for value in expected)
    assert scenario(pygeoif, *args) == expected
