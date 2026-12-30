"""Check the Shapely exception API and the original pygeoif handlers together."""

import pytest

import pygeoif
from pygeoif import exceptions


def test_invalid_wkt_is_caught_as_a_geos_exception():
    with pytest.raises(pygeoif.errors.GEOSException) as caught:
        pygeoif.from_wkt("POINT (broken)")

    assert caught.type is exceptions.WKTParserError
    assert isinstance(caught.value, AttributeError)
    assert isinstance(caught.value, pygeoif.errors.ShapelyError)


def test_missing_z_raises_the_original_dimension_error():
    with pytest.raises(pygeoif.errors.DimensionError) as caught:
        _ = pygeoif.Point(1, 2).z

    assert caught.type is exceptions.DimensionError
    assert isinstance(caught.value, ValueError)
    assert isinstance(caught.value, pygeoif.errors.ShapelyError)
