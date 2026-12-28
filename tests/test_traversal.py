"""Test walking coordinates of every number type which coordinate intake accepts."""

from decimal import Decimal
from fractions import Fraction

import pytest
from hypothesis import given
from hypothesis import strategies as st

from pygeoif import factories
from pygeoif import geometry
from pygeoif.functions import move_coordinates
from pygeoif.functions import move_geo_interface

NUMBER_TYPES = [int, float, Decimal, Fraction]


@pytest.mark.parametrize("number", NUMBER_TYPES)
def test_force_2d(number) -> None:
    line = geometry.LineString(
        [(number(1), number(2), number(3)), (number(4), number(5), number(6))],
    )

    result = factories.force_2d(line)

    assert result.coords == ((1, 2), (4, 5))
    assert {type(value) for point in result.coords for value in point} == {number}


@pytest.mark.parametrize("number", NUMBER_TYPES)
def test_force_3d_collection(number) -> None:
    collection = geometry.GeometryCollection(
        [geometry.Point(number(1), number(2)), geometry.Point(1, 2, 3)],
    )

    result = factories.force_3d(collection, number(7))

    assert [point.coords for point in result.geoms] == [((1, 2, 7),), ((1, 2, 3),)]


def test_move_geo_interface() -> None:
    collection = geometry.GeometryCollection([geometry.Point(Decimal(1), Decimal(2))])

    result = move_geo_interface(collection.__geo_interface__, (1, 1))

    assert result == {
        "type": "GeometryCollection",
        "geometries": ({"type": "Point", "coordinates": (2, 3)},),
    }


@pytest.mark.parametrize("number", NUMBER_TYPES)
def test_move_coordinates(number) -> None:
    coordinates = (((number(1), number(2)), (number(3), number(4))),)

    result = move_coordinates(coordinates, (number(1), number(1)))

    assert result == (((2, 3), (4, 5)),)


def test_force_2d_keeps_the_values_as_they_are() -> None:
    x = Decimal("1.000000000000000000000000000000001")

    result = factories.force_2d(geometry.Point(x, -0.0, 1))

    assert str(result.x) == str(x)
    assert str(result.y) == "-0.0"


exact_numbers = st.one_of(
    st.integers(),
    st.decimals(allow_nan=False, allow_infinity=False),
    st.fractions(),
)


@given(exact_numbers, exact_numbers, exact_numbers)
def test_force_2d_undoes_force_3d(x, y, z) -> None:
    point = geometry.Point(x, y)

    result = factories.force_2d(factories.force_3d(point, z))

    assert result.coords == point.coords


number_strategies = st.sampled_from(
    [
        st.integers(),
        st.fractions(),
        # few enough digits for Decimal arithmetic to be exact
        st.decimals(min_value=-1000, max_value=1000, places=3),
    ],
)


@given(st.data(), number_strategies)
def test_move_nested_collection_there_and_back(data, numbers) -> None:
    points = st.tuples(numbers, numbers)
    x, y = data.draw(points)
    line = data.draw(st.lists(points, min_size=2, max_size=5))
    interface = {
        "type": "GeometryCollection",
        "geometries": (
            {"type": "Point", "coordinates": (x, y)},
            {
                "type": "GeometryCollection",
                "geometries": ({"type": "LineString", "coordinates": tuple(line)},),
            },
        ),
    }
    vector = data.draw(points)
    back = (-vector[0], -vector[1])

    moved = move_geo_interface(interface, vector)

    assert move_geo_interface(moved, back) == interface
    assert move_coordinates(move_coordinates(tuple(line), vector), back) == tuple(line)
