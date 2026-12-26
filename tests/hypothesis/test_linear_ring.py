"""Test LinearRings with Hypothesis."""

import math
from collections.abc import Callable

import pytest
from hypothesis import example
from hypothesis import given
from hypothesis import strategies as st

from pygeoif import geometry
from pygeoif.factories import from_wkt
from pygeoif.factories import shape
from pygeoif.hypothesis.strategies import epsg4326
from pygeoif.hypothesis.strategies import linear_rings


def test_max_points_lt_3() -> None:
    with pytest.raises(ValueError, match=r"^max_points must be greater than 3"):
        linear_rings(max_points=3).example()


@given(linear_rings(srs=epsg4326))
def test_from_wkt_epsg_4326(line: geometry.LinearRing) -> None:
    assert line == from_wkt(str(line))


@given(linear_rings())
def test_repr_eval(line: geometry.LinearRing) -> None:
    assert eval(repr(line), {}, {"LinearRing": geometry.LinearRing}) == line


@given(linear_rings())
def test_shape(line: geometry.LinearRing) -> None:
    assert line == shape(line)


OFFSETS = [10.0**exponent for exponent in range(13)]


def at_every_offset(
    width: float,
    height: float,
) -> Callable[[Callable[..., None]], Callable[..., None]]:
    """Run the rectangle at each offset in every Hypothesis profile."""

    def apply(test: Callable[..., None]) -> Callable[..., None]:
        for offset in OFFSETS:
            test = example((offset, width, height))(test)
        return test

    return apply


def far_rectangles(
    heights: st.SearchStrategy[float],
) -> st.SearchStrategy[tuple[float, float, float]]:
    """Offset, width and height of a rectangle far from the origin."""
    return st.tuples(
        st.sampled_from(OFFSETS),
        st.floats(min_value=1.0, max_value=10.0),
        heights,
    )


def assert_centroid_is_center(offset: float, width: float, height: float) -> None:
    line = geometry.LinearRing(
        [
            (offset, offset),
            (offset + width, offset),
            (offset + width, offset + height),
            (offset, offset + height),
        ],
    )

    center = line.centroid

    assert center
    tolerance = 32 * math.ulp(offset + 10)
    assert math.isclose(center.x, offset + width / 2, rel_tol=0, abs_tol=tolerance)
    assert math.isclose(center.y, offset + height / 2, rel_tol=0, abs_tol=tolerance)


@at_every_offset(width=4.0, height=2.0)
@given(far_rectangles(heights=st.floats(min_value=1.0, max_value=10.0)))
def test_centroid_valid_far_from_the_origin(
    rectangle: tuple[float, float, float],
) -> None:
    # a valid ring must not lose its centroid to a large false easting/northing
    assert_centroid_is_center(*rectangle)


@at_every_offset(width=10.0, height=0.001)
@given(far_rectangles(heights=st.floats(min_value=0.001, max_value=0.01)))
def test_centroid_thin_ring_far_from_the_origin(
    rectangle: tuple[float, float, float],
) -> None:
    # a thin wall in a metre based projected coordinate system
    assert_centroid_is_center(*rectangle)
