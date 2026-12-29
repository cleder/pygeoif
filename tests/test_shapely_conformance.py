"""
Run shared public API scenarios against Shapely and pygeoif.

Every scenario also runs against Shapely alone, without its xfail marker, so that a
marker can not hide a problem on the Shapely side. When a gap closes, remove its
marker to keep the scenario passing.
"""

from importlib import import_module
from math import nan
from re import escape
from types import SimpleNamespace

import pytest

import pygeoif
from pygeoif.exceptions import WKTParserError

pytest.importorskip("pytest", minversion="8.4")  # for RaisesExc in xfail
shapely = pytest.importorskip("shapely", minversion="2.1")

SHELL = ((0.25, 0.25), (4.25, 0.25), (0.25, 4.25), (0.25, 0.25))
HOLE = ((1.25, 1.25), (1.25, 2.25), (2.25, 1.25), (1.25, 1.25))
INTEGER_SHELL = ((0, 0), (4, 0), (0, 4), (0, 0))
INTEGER_HOLE = ((1, 1), (1, 2), (2, 1), (1, 1))
SHORT_LINE = ((1.25, 2.5),)
SHORT_RING = ((1.25, 2.5), (3.25, 4.5))
POINT_M = "POINT M (1.25 2.5 3.75)"
POINT_ZM = "POINT ZM (1.25 2.5 3.75 4.5)"
MEASURED_WKTS = (
    ("wkt_m", POINT_M),
    ("wkt_zm", POINT_ZM),
    ("wkt_linestring_m", "LINESTRING M (1 2 3, 4 5 6)"),
    ("wkt_linestring_zm", "LINESTRING ZM (1 2 3 4, 5 6 7 8)"),
    ("wkt_polygon_m", "POLYGON M ((0 0 1, 4 0 2, 0 4 3, 0 0 1))"),
    ("wkt_polygon_zm", "POLYGON ZM ((0 0 1 2, 4 0 3 4, 0 4 5 6, 0 0 1 2))"),
    ("wkt_multipoint_m", "MULTIPOINT M ((1 2 3), (4 5 6))"),
    ("wkt_multipoint_zm", "MULTIPOINT ZM ((1 2 3 4), (5 6 7 8))"),
    ("wkt_multilinestring_m", "MULTILINESTRING M ((1 2 3, 4 5 6))"),
    ("wkt_multilinestring_zm", "MULTILINESTRING ZM ((1 2 3 4, 5 6 7 8))"),
    ("wkt_multipolygon_m", "MULTIPOLYGON M (((0 0 1, 4 0 2, 0 4 3, 0 0 1)))"),
    (
        "wkt_multipolygon_zm",
        "MULTIPOLYGON ZM (((0 0 1 2, 4 0 3 4, 0 4 5 6, 0 0 1 2)))",
    ),
    (
        "wkt_geometrycollection_m",
        "GEOMETRYCOLLECTION M (POINT M (1 2 3), LINESTRING M (4 5 6, 7 8 9))",
    ),
    (
        "wkt_geometrycollection_zm",
        (
            "GEOMETRYCOLLECTION ZM (POINT ZM (1 2 3 4), "
            "LINESTRING ZM (5 6 7 8, 9 10 11 12))"
        ),
    ),
)
MULTIPART_TYPES = (
    "MultiPoint",
    "MultiLineString",
    "MultiPolygon",
    "GeometryCollection",
)
GEOMETRY_TYPES = ("Point", "LineString", "LinearRing", "Polygon", *MULTIPART_TYPES)
LINE_MINIMUM_MESSAGE = "point array must contain 0 or >1 elements"
RING_MINIMUM_MESSAGE = "A linearring requires at least 4 coordinates"
RING_SPACING_MESSAGE = "Missing space between polygon rings"
KNOWN_RESULT_MESSAGE = "Got the known pygeoif result"
NEAR_OFFSET = 1e-10
NO_EXCEPTION_RAISED = pytest.RaisesExc(pytest.fail.Exception, match="^DID NOT RAISE ")
GENERATOR_HAS_NO_LEN = pytest.RaisesExc(
    TypeError,
    match=r"^object of type 'generator' has no len\(\)$",
)
MISSING_POLYGON_MODULE = pytest.RaisesExc(
    ModuleNotFoundError,
    match=r"^No module named 'pygeoif\.geometry\.polygon'; "
    r"'pygeoif\.geometry' is not a package$",
)
MISSING_ERRORS_MODULE = pytest.RaisesExc(
    ModuleNotFoundError,
    match=r"^No module named 'pygeoif\.errors'$",
)


def resolve(package, path):
    module, _, name = f"{package.__name__}.{path}".rpartition(".")
    return getattr(import_module(module), name)


def gap(ticket, raises):
    return pytest.mark.xfail(strict=True, reason=ticket, raises=raises)


KNOWN_RESULT_GAP = gap(
    "#429",
    pytest.RaisesExc(AssertionError, match=rf"^{KNOWN_RESULT_MESSAGE}(?:\n|$)"),
)


def check_known_result(actual, known):
    # Other results still have to match Shapely in the conformance test.
    assert actual != known, KNOWN_RESULT_MESSAGE
    return actual


def missing(geometry_type, attribute):
    # Only the public attribute itself may be missing. Errors raised inside an
    # implemented property fail the case.
    message = f"^'{geometry_type}' object has no attribute '{attribute}'$"
    return pytest.RaisesExc(AttributeError, match=message)


def missing_module_attribute(module, attribute):
    message = f"module '{module}' has no attribute '{attribute}'"
    return pytest.RaisesExc(AttributeError, match=f"^{escape(message)}$")


def unexpected_keyword(function, keyword):
    message = f"{function}() got an unexpected keyword argument '{keyword}'"
    return pytest.RaisesExc(TypeError, match=f"^{escape(message)}$")


def m_rejected(wkt):
    message = f"Cannot parse {wkt}: M values are not supported"
    return pytest.RaisesExc(WKTParserError, match=f"^{escape(message)}$")


def any_exception(*matchers: pytest.RaisesExc[BaseException]):
    # xfail accepts one RaisesExc or a tuple of exception types.
    return pytest.RaisesExc(check=lambda error: any(m.matches(error) for m in matchers))


MISSING_ORIENT = (
    MISSING_POLYGON_MODULE,
    missing_module_attribute("pygeoif.geometry.polygon", "orient"),
)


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
    """Return geometry type, bounds, emptiness and has_z for each fixture."""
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


def force_dimensions(package, coords):
    point = package.Point(*coords)
    elevated = package.force_3d(point, z=3.75)
    return tuple(elevated.coords), tuple(package.force_2d(elevated).coords)


def box(package, path):
    return resolve(package, path)(0.25, 0.25, 4.25, 4.25).bounds


def orient(package, shell, hole, kwargs):
    polygon = package.Polygon(shell, [hole])
    oriented = resolve(package, "geometry.polygon.orient")(polygon, **kwargs)
    return oriented.exterior.is_ccw, tuple(ring.is_ccw for ring in oriented.interiors)


def force_geometry_keyword(package, path):
    return tuple(resolve(package, path)(geometry=package.Point(1.25, 2.5)).coords)


def error_name(package, path):
    return resolve(package, path).__name__


def invalid_wkt_caught_by_geos_exception(package):
    with pytest.raises(resolve(package, "errors.GEOSException")):
        package.from_wkt("POINT (broken)")


def typed_values(values):
    return tuple((value, type(value)) for value in values)


def coordinate_types(package):
    point = package.Point(1, 2, 3)
    values = (*point.coords[0], point.x, point.y, point.z)
    return check_known_result(typed_values(values), typed_values((1, 2, 3, 1, 2, 3)))


def line_coordinate_types(package, geometry_type):
    geometry = resolve(package, geometry_type)(INTEGER_SHELL)
    return tuple(tuple(type(value) for value in point) for point in geometry.coords)


def polygon_coordinate_types(package):
    polygon = package.Polygon(INTEGER_SHELL, [INTEGER_HOLE])
    actual = tuple(
        tuple(typed_values(point) for point in ring.coords)
        for ring in (polygon.exterior, *polygon.interiors)
    )
    known = tuple(
        tuple(typed_values(point) for point in ring)
        for ring in (INTEGER_SHELL, INTEGER_HOLE)
    )
    return check_known_result(actual, known)


def trimmed_wkt(package):
    return check_known_result(package.Point(1.0, 2.0).wkt, "POINT (1.0 2.0)")


def ring_spacing(package, geometry_type):
    polygon = package.Polygon(SHELL, [HOLE])
    geometry = polygon
    unspaced_wkt = (
        "POLYGON ((0.25 0.25, 4.25 0.25, 0.25 4.25, 0.25 0.25),"
        "(1.25 1.25, 1.25 2.25, 2.25 1.25, 1.25 1.25))"
    )
    if geometry_type == "GeometryCollection":
        geometry = package.GeometryCollection([polygon])
        unspaced_wkt = f"GEOMETRYCOLLECTION ({unspaced_wkt})"

    wkt = geometry.wkt
    assert wkt != unspaced_wkt, RING_SPACING_MESSAGE
    return wkt


def geometry_wkt(package, geometry_type):
    return geometries(package)[geometry_type].wkt


def part_spacing(package, geometry_type, unspaced_wkt):
    return check_known_result(geometry_wkt(package, geometry_type), unspaced_wkt)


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


def consecutive_duplicates(package, geometry_type, args):
    return geo_interface(resolve(package, geometry_type)(*args))


def minimum_error(package, reference_error, message):
    if package is shapely:
        return pytest.raises(reference_error, match=message)
    return pytest.raises((ValueError, WKTParserError))


def line_minimum(package):
    with minimum_error(package, shapely.errors.GEOSException, LINE_MINIMUM_MESSAGE):
        package.LineString(SHORT_LINE)


def ring_minimum(package):
    with minimum_error(package, ValueError, RING_MINIMUM_MESSAGE):
        package.LinearRing(SHORT_RING)


def polygon_minimum(package, shell, holes):
    with minimum_error(package, ValueError, RING_MINIMUM_MESSAGE):
        package.Polygon(shell, holes)


def multiline_minimum(package):
    with minimum_error(package, shapely.errors.GEOSException, LINE_MINIMUM_MESSAGE):
        package.MultiLineString([SHELL[:3], SHORT_LINE])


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
    case(force_dimensions, (1.25, 2.5)),
    case(force_dimensions, (1.25, 2.5, -4.5), name="force_dimensions_existing_z"),
    case(equal_geometries),
    case(common_properties),
    case(
        shape_from_three_coordinates,
        marks=gap("#427", missing_module_attribute("pygeoif.geometry", "shape")),
    ),
    case(
        mapping,
        marks=gap("#427", missing_module_attribute("pygeoif.geometry", "mapping")),
    ),
    case(
        box,
        "geometry.box",
        name="geometry_box",
        marks=gap("#427", missing_module_attribute("pygeoif.geometry", "box")),
    ),
    case(
        box,
        "box",
        name="top_level_box",
        marks=gap("#427", missing_module_attribute("pygeoif", "box")),
    ),
    case(
        orient,
        SHELL[::-1],
        HOLE[::-1],
        {},
        marks=gap("#427", any_exception(*MISSING_ORIENT)),
    ),
    case(
        orient,
        SHELL,
        HOLE,
        {"sign": -1.0},
        name="orient_sign",
        marks=gap(
            "#427",
            any_exception(*MISSING_ORIENT, unexpected_keyword("orient", "sign")),
        ),
    ),
    case(
        force_geometry_keyword,
        "force_2d",
        name="force_2d_geometry_keyword",
        marks=gap("#427", unexpected_keyword("force_2d", "geometry")),
    ),
    case(
        force_geometry_keyword,
        "force_3d",
        name="force_3d_geometry_keyword",
        marks=gap("#427", unexpected_keyword("force_3d", "geometry")),
    ),
    *(
        case(
            error_name,
            f"errors.{attribute}",
            name=name,
            marks=gap(
                "#428",
                any_exception(
                    MISSING_ERRORS_MODULE,
                    missing_module_attribute("pygeoif.errors", attribute),
                ),
            ),
        )
        for attribute, name in (
            ("ShapelyError", "shapely_error"),
            ("GEOSException", "geos_exception"),
            ("DimensionError", "dimension_error"),
        )
    ),
    case(
        invalid_wkt_caught_by_geos_exception,
        marks=gap(
            "#428",
            any_exception(
                MISSING_ERRORS_MODULE,
                missing_module_attribute("pygeoif.errors", "GEOSException"),
                pytest.RaisesExc(
                    WKTParserError,
                    match=r"^Cannot parse POINT \(BROKEN\): "
                    r"A point needs two or three coordinates$",
                ),
            ),
        ),
    ),
    case(coordinate_types, marks=KNOWN_RESULT_GAP),
    *(
        case(
            line_coordinate_types,
            kind,
            name=f"coordinate_types_{kind}",
            marks=gap("#429", AssertionError),
        )
        for kind in ("LineString", "LinearRing")
    ),
    case(polygon_coordinate_types, marks=KNOWN_RESULT_GAP),
    case(trimmed_wkt, marks=KNOWN_RESULT_GAP),
    *(
        case(geometry_wkt, kind, name=f"wkt_2d_{kind}")
        for kind in ("Point", "LineString", "LinearRing", "MultiPoint")
    ),
    *(
        case(
            ring_spacing,
            kind,
            name=name,
            marks=gap(
                "#429",
                pytest.RaisesExc(AssertionError, match=f"^{RING_SPACING_MESSAGE}"),
            ),
        )
        for kind, name in (
            ("Polygon", "ring_spacing"),
            ("GeometryCollection", "ring_spacing_GeometryCollection"),
        )
    ),
    *(
        case(
            part_spacing,
            kind,
            unspaced_wkt,
            name=f"part_spacing_{kind}",
            marks=KNOWN_RESULT_GAP,
        )
        for kind, unspaced_wkt in (
            (
                "MultiLineString",
                (
                    "MULTILINESTRING ((0.25 0.25, 5.25 0.75, 0.75 4.25),"
                    "(6.75 -1.25, 8.25 -0.75, 7.5 2.25))"
                ),
            ),
            (
                "MultiPolygon",
                (
                    "MULTIPOLYGON (((0.25 0.25, 5.25 0.75, 0.75 4.25, 0.25 0.25)),"
                    "((6.75 -1.25, 8.25 -0.75, 7.5 2.25, 6.75 -1.25)))"
                ),
            ),
        )
    ),
    *(
        case(
            geoms_sequence,
            kind,
            name=f"geoms_sequence_{kind}",
            marks=gap("#430", GENERATOR_HAS_NO_LEN),
        )
        for kind in MULTIPART_TYPES
    ),
    case(interiors_sequence, marks=gap("#430", GENERATOR_HAS_NO_LEN)),
    case(line_has_geoms, marks=gap("#430", AssertionError)),
    *(
        case(
            no_multipart_len,
            kind,
            name=f"no_len_{kind}",
            marks=gap("#430", NO_EXCEPTION_RAISED),
        )
        for kind in MULTIPART_TYPES
    ),
    case(polygon_coords_raise, marks=gap("#430", NO_EXCEPTION_RAISED)),
    *(
        case(
            consecutive_duplicates,
            kind,
            args,
            name=name,
            marks=gap("#431", AssertionError),
        )
        for kind, args, name in (
            ("LineString", (SHELL[:1] + SHELL[:3],), "consecutive_duplicates"),
            ("LinearRing", (SHELL[:1] + SHELL,), "consecutive_duplicates_ring"),
            ("Polygon", (SHELL[:1] + SHELL, [HOLE]), "consecutive_duplicates_shell"),
            ("Polygon", (SHELL, [HOLE[:1] + HOLE]), "consecutive_duplicates_hole"),
            (
                "MultiLineString",
                ([SHELL[:3], HOLE[:1] + HOLE[:3]],),
                "consecutive_duplicates_multiline",
            ),
        )
    ),
    case(line_minimum, marks=gap("#431", NO_EXCEPTION_RAISED)),
    case(ring_minimum, marks=gap("#431", NO_EXCEPTION_RAISED)),
    case(
        polygon_minimum,
        SHORT_RING,
        [],
        name="polygon_shell_minimum",
        marks=gap("#431", NO_EXCEPTION_RAISED),
    ),
    case(
        polygon_minimum,
        SHELL,
        [SHORT_RING],
        name="polygon_hole_minimum",
        marks=gap("#431", NO_EXCEPTION_RAISED),
    ),
    case(multiline_minimum, marks=gap("#431", NO_EXCEPTION_RAISED)),
    case(
        invalid_wkt_minimum,
        "LINESTRING (1.25 2.5)",
        LINE_MINIMUM_MESSAGE,
        name="wkt_line_minimum",
        marks=gap("#431", NO_EXCEPTION_RAISED),
    ),
    case(
        invalid_wkt_minimum,
        "LINEARRING (1.25 2.5, 1.25 2.5)",
        "Invalid number of points in LinearRing",
        name="wkt_ring_minimum",
        marks=gap("#431", NO_EXCEPTION_RAISED),
    ),
    case(point_from_pair),
    case(line_from_points),
    case(multipolygon_from_polygons),
    *(
        case(
            built_from_line,
            kind,
            name=f"{kind}_from_line",
            marks=gap(
                "#431",
                pytest.RaisesExc(
                    TypeError,
                    match="^'LineString' object is not iterable$",
                ),
            ),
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
            marks=gap(
                "#432",
                pytest.RaisesExc(TypeError, match=f"^unhashable type: '{kind}'$"),
            ),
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
    case(measured_dimensions, marks=gap("#434", m_rejected(POINT_M))),
    case(measure_value, marks=gap("#434", m_rejected(POINT_M))),
    case(
        zm_dimensions_and_values,
        marks=gap("#434", m_rejected(POINT_ZM)),
    ),
    *(
        case(measured_wkt, wkt, name=name, marks=gap("#434", m_rejected(wkt)))
        for name, wkt in MEASURED_WKTS
    ),
    case(measured_geo_interface, marks=gap("#434", m_rejected(POINT_M))),
    case(
        shape_from_measured_point,
        marks=gap("#434", m_rejected(POINT_M)),
    ),
]


def reference_case(param):
    # Unpack in the order set by case(), discarding comparison-only metadata.
    scenario, args, _approximate = param.values
    return pytest.param(scenario, args, id=param.id)


@pytest.mark.parametrize(
    ("scenario", "args"),
    [reference_case(param) for param in CASES],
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
