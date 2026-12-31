"""Check the Shapely exception API and the original pygeoif handlers together."""

import pytest
from hypothesis import example
from hypothesis import given
from hypothesis.strategies import integers

import pygeoif
from pygeoif import exceptions


@given(integers())
@example(0)
def test_invalid_wkt_is_caught_as_a_geos_exception(x: int) -> None:
    with pytest.raises(pygeoif.errors.GEOSException) as caught:
        pygeoif.from_wkt(f"POINT ({x} broken)")

    assert pygeoif.errors.GEOSException is exceptions.GeometryError
    assert caught.type is exceptions.WKTParserError
    assert isinstance(caught.value, AttributeError)
    assert isinstance(caught.value, pygeoif.errors.ShapelyError)


@given(integers(), integers())
@example(1, 2)
def test_missing_z_raises_the_original_dimension_error(x: int, y: int) -> None:
    with pytest.raises(pygeoif.errors.DimensionError) as caught:
        _ = pygeoif.Point(x, y).z

    assert caught.type is exceptions.DimensionError
    assert isinstance(caught.value, ValueError)
    assert isinstance(caught.value, pygeoif.errors.ShapelyError)
