"""Test the WKT parser with strings which are generated from a grammar."""

from collections.abc import Iterator
from pathlib import Path

from hypothesis import given
from hypothesis import strategies as st
from hypothesis.extra.lark import from_lark
from lark import Lark

from pygeoif.factories import from_wkt
from pygeoif.geometry import Geometry
from pygeoif.geometry import GeometryCollection


def _wkt(grammar: str) -> st.SearchStrategy[str]:
    path = Path(__file__).with_name(grammar)
    return from_lark(Lark(path.read_text(encoding="utf-8")))


def _parts(geometry: Geometry | GeometryCollection) -> Iterator[Geometry]:
    """Yield the geometries which are not collections."""
    if isinstance(geometry, GeometryCollection):
        for member in geometry.geoms:
            yield from _parts(member)
    else:
        yield geometry


def _check(wkt: str, *, has_z: bool) -> None:
    geometry = from_wkt(wkt)

    assert geometry
    type_and_coordinates = wkt.upper().rpartition(";")[2].lstrip()
    assert type_and_coordinates.startswith(geometry.geom_type.upper())
    assert all(part.has_z is has_z for part in _parts(geometry))
    assert from_wkt(geometry.wkt) == geometry


@given(_wkt("wkt_2d.lark"))
def test_from_wkt_2d(wkt: str) -> None:
    _check(wkt, has_z=False)


@given(_wkt("wkt_3d.lark"))
def test_from_wkt_3d(wkt: str) -> None:
    _check(wkt, has_z=True)
