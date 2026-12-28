"""Test the coordinates and the spatial reference systems of the strategies."""

import pytest
from hypothesis import given
from hypothesis import strategies as st
from hypothesis.errors import UnsatisfiedAssumption

from pygeoif.hypothesis import strategies

SRS = strategies.Srs(
    name="bounded",
    min_xyz=(-30.0, 10.0, -50.0),
    max_xyz=(40.0, 20.0, 60.0),
)


@pytest.mark.parametrize(
    ("method", "minimum", "maximum"),
    [
        (SRS.longitudes, -30.0, 40.0),
        (SRS.latitudes, 10.0, 20.0),
        (SRS.elevations, -50.0, 60.0),
    ],
)
def test_srs_strategies_use_the_bounds_of_their_axis(method, minimum, maximum) -> None:
    """Generated coordinates must stay inside the reference system on every axis."""
    expected = strategies.coordinate(min_value=minimum, max_value=maximum)

    assert repr(method()) == repr(expected)


@pytest.mark.parametrize(
    ("minimum", "maximum"),
    [(None, None), (0.0, None), (None, 0.0)],
)
def test_coordinates_without_a_bound_are_not_rejected(minimum, maximum) -> None:
    """
    Every drawn coordinate must be usable.

    A rejected coordinate discards the whole geometry it is a part of (#474).
    """
    coordinate = strategies.coordinate(min_value=minimum, max_value=maximum)
    rejected = []

    @given(st.data())
    def draw_coordinate(data: st.DataObject) -> None:
        try:
            data.draw(coordinate)
        except UnsatisfiedAssumption:
            rejected.append(1)
            raise

    draw_coordinate()

    assert not rejected
