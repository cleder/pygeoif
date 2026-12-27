"""Test the bounds of the spatial reference system strategies."""

import pytest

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
