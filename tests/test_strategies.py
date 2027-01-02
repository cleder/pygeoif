"""Test the coordinates and the spatial reference systems of the strategies."""

from unittest.mock import Mock

import pytest
from hypothesis import given
from hypothesis import strategies as st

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
    started = []
    drawn = []

    @given(st.data())
    def draw_coordinate(data: st.DataObject) -> None:
        started.append(1)
        data.draw(coordinate)
        drawn.append(1)

    draw_coordinate()

    assert len(drawn) == len(started)


@pytest.mark.parametrize("has_z", [False, True])
@given(data=st.data())
def test_line_reuses_axis_strategies(has_z: bool, data: st.DataObject) -> None:
    """Build each requested axis once for all vertices in the line."""
    srs = Mock(spec=strategies.Srs, wraps=SRS)
    line = data.draw(
        strategies.line_coords(min_points=4, max_points=4, has_z=has_z, srs=srs),
    )

    srs.longitudes.assert_called_once_with()
    srs.latitudes.assert_called_once_with()
    assert srs.elevations.call_count == int(has_z)
    assert len(line) == 4
    bounds = ((-30.0, 40.0), (10.0, 20.0), (-50.0, 60.0))
    for vertex in line:
        assert len(vertex) == (3 if has_z else 2)
        for value, (minimum, maximum) in zip(vertex, bounds, strict=False):
            assert minimum <= value <= maximum


@pytest.mark.parametrize("has_z", [False, True, None])
@given(data=st.data())
def test_multi_points_generates_distinct_bounded_coords(
    has_z: bool | None,
    data: st.DataObject,
) -> None:
    """Generate distinct bounded points with a single coordinate dimension."""
    multipoint = data.draw(
        strategies.multi_points(min_points=4, max_points=4, srs=SRS, has_z=has_z),
    )

    coords = [point.coords[0] for point in multipoint.geoms]
    assert len(coords) == 4
    assert len(set(coords)) == 4
    dimensions = {len(coord) for coord in coords}
    if has_z is None:
        assert dimensions in ({2}, {3})
    else:
        assert dimensions == {3 if has_z else 2}
    bounds = ((-30.0, 40.0), (10.0, 20.0), (-50.0, 60.0))
    for coord in coords:
        for value, (minimum, maximum) in zip(coord, bounds, strict=False):
            assert minimum <= value <= maximum
