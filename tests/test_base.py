"""Test Baseclass."""

import copy
import pickle
import sys
import threading
from collections.abc import Callable
from unittest import mock

import pytest
from hypothesis import given
from hypothesis import strategies as st

from pygeoif import geometry
from pygeoif.feature import Feature
from pygeoif.hypothesis.strategies import points


class LabelledPoint(geometry.Point):
    """A subclass without slots, defined here as pickle looks it up by name."""

    label: str

    def __init__(self, x: float, y: float, label: str) -> None:
        """Set the label as the constructors of pygeoif do."""
        super().__init__(x, y)
        object.__setattr__(self, "label", label)


class DropsLock:
    """Omit a non-picklable attribute while retaining the rest of the state."""

    def __getstate__(self) -> object:
        """Filter the lock out of the instance dictionary."""
        state = super().__getstate__()
        assert isinstance(state, tuple)
        attributes, slots = state
        return {k: v for k, v in attributes.items() if k != "lock"}, slots


class LockedPoint(LabelledPoint, DropsLock):
    """A point with a state hook after _Geometry in the method resolution order."""


class Placeholder(geometry._Geometry):
    """A subclass with a read-only label and the slot of the base class empty."""

    def __init__(self, label: str) -> None:
        """Set only the label."""
        self.__dict__["label"] = label

    @property
    def label(self) -> str:
        """Return the label."""
        return self.__dict__["label"]


class TupleStatePlaceholder(Placeholder):
    """A subclass with custom pickle state."""

    def __getstate__(self) -> tuple[dict[str, str], None]:
        """Return the instance dictionary and no slot state."""
        return self.__dict__, None


def _pickled(obj: object, protocol: int = pickle.DEFAULT_PROTOCOL) -> object:
    """Round-trip only bytes produced here from our own test fixtures."""
    return pickle.loads(pickle.dumps(obj, protocol=protocol))  # noqa: S301


copies = pytest.mark.parametrize("copied", [copy.copy, copy.deepcopy, _pickled])


def test_geometry_interface() -> None:
    """The geo interface must be implemented in subclasses."""
    base_geo = geometry._Geometry()

    with pytest.raises(NotImplementedError, match=r"^Must be implemented by subclass$"):
        assert base_geo.__geo_interface__


def test_bounds() -> None:
    """Subclasses must implement bounds."""
    base_geo = geometry._Geometry()
    with pytest.raises(NotImplementedError, match=r"^Must be implemented by subclass$"):
        assert base_geo.bounds


def test_wkt() -> None:
    """Implement wkt in subclasses."""
    base_geo = geometry._Geometry()
    with pytest.raises(NotImplementedError, match=r"^Must be implemented by subclass$"):
        assert base_geo.wkt


def test_empty() -> None:
    base_geo = geometry._Geometry()
    with pytest.raises(NotImplementedError, match=r"^Must be implemented by subclass$"):
        assert base_geo.is_empty


def test_wkt_inset() -> None:
    base_geo = geometry._Geometry()

    with pytest.raises(NotImplementedError, match=r"^Must be implemented by subclass$"):
        assert base_geo._wkt_inset == ""


def test_wkt_coordinates() -> None:
    base_geo = geometry._Geometry()
    with pytest.raises(NotImplementedError, match=r"^Must be implemented by subclass$"):
        assert base_geo._wkt_coords


def test_from_dict() -> None:
    base_geo = geometry._Geometry()
    with pytest.raises(NotImplementedError, match=r"^Must be implemented by subclass$"):
        assert base_geo._from_dict({"type": "_Geometry"})  # type: ignore


def test_has_z() -> None:
    base_geo = geometry._Geometry()
    with pytest.raises(NotImplementedError, match=r"^Must be implemented by subclass$"):
        assert base_geo.has_z


def test_convex_hull() -> None:
    with mock.patch("pygeoif.geometry._Geometry.has_z"):
        base_geo = geometry._Geometry()
        with pytest.raises(
            NotImplementedError,
            match=r"^Must be implemented by subclass$",
        ):
            assert base_geo.convex_hull


def test_get_bounds() -> None:
    base_geo = geometry._Geometry()
    with pytest.raises(NotImplementedError, match=r"^Must be implemented by subclass$"):
        assert base_geo._get_bounds()


@pytest.mark.skipif(
    sys.implementation.name == "graalpy",
    reason="GraalPython specific behavior",
)
@pytest.mark.parametrize(
    ("attr_val", "expected_error", "expected_error_message"),
    [
        # Happy path tests
        (
            ("attribute", "value"),
            AttributeError,
            "Attributes of _Geometry cannot be changed",
        ),
        (
            ("another_attribute", 123),
            AttributeError,
            "Attributes of _Geometry cannot be changed",
        ),
        (
            ("yet_another_attribute", [1, 2, 3]),
            AttributeError,
            "Attributes of _Geometry cannot be changed",
        ),
        # Edge cases
        (("", "value"), AttributeError, "Attributes of _Geometry cannot be changed"),
        ((None, "value"), TypeError, ".*attribute name must be string.*"),
        # Error cases
        ((123, "value"), TypeError, ".*attribute name must be string.*"),
        (([1, 2, 3], "value"), TypeError, ".*attribute name must be string.*"),
    ],
)
def test_setattr(attr_val, expected_error, expected_error_message) -> None:
    base_geo = geometry._Geometry()

    with pytest.raises(expected_error, match=f"^{expected_error_message}$"):
        setattr(base_geo, *attr_val)


@pytest.mark.skipif(
    sys.implementation.name == "graalpy",
    reason="GraalPython specific behavior",
)
@pytest.mark.parametrize(
    ("attr", "expected_error", "expected_error_message"),
    [
        (
            "attr1",
            AttributeError,
            "Attributes of _Geometry cannot be deleted",
        ),  # realistic test value
        (
            "",
            AttributeError,
            "Attributes of _Geometry cannot be deleted",
        ),  # edge case: empty string
        (
            None,
            TypeError,
            ".*attribute name must be string.*",
        ),  # edge case: None
        (
            123,
            TypeError,
            ".*attribute name must be string.*",
        ),  # error case: non-string attribute
    ],
    ids=[
        "realistic_test_value",
        "edge_case_empty_string",
        "edge_case_None",
        "error_case_non_string_attribute",
    ],
)
def test_delattr(attr, expected_error, expected_error_message) -> None:
    # Arrange
    base_geo = geometry._Geometry()

    # Act
    with pytest.raises(expected_error, match=f"^{expected_error_message}$"):
        delattr(base_geo, attr)


@pytest.mark.parametrize("protocol", range(pickle.HIGHEST_PROTOCOL + 1))
@given(point=points())
def test_pickle_protocols(protocol: int, point: geometry.Point) -> None:
    restored = _pickled(point, protocol)

    assert isinstance(restored, geometry.Point)
    assert restored.coords == point.coords
    for axis in ("x", "y"):
        with pytest.raises(AttributeError, match=r"cannot be changed$"):
            setattr(restored, axis, 0)


@pytest.mark.parametrize("protocol", range(pickle.HIGHEST_PROTOCOL + 1))
@pytest.mark.parametrize(
    "shape",
    [
        geometry.LineString(((0, 0), (1, 2))),
        geometry.Polygon(((0, 0), (1, 0), (1, 1), (0, 0))),
    ],
)
def test_pickle_nested_geometries(protocol: int, shape: geometry._Geometry) -> None:
    restored = _pickled(shape, protocol)

    assert isinstance(restored, type(shape))
    assert restored == shape


@copies
def test_copy_respects_mixin_state(
    copied: Callable[[LockedPoint], LockedPoint],
) -> None:
    point = LockedPoint(1, 2, "home")
    object.__setattr__(point, "lock", threading.Lock())

    restored = copied(point)

    assert restored.coords == point.coords
    assert restored.label == point.label
    assert "lock" not in restored.__dict__


@copies
@given(point=points(has_z=False), label=st.text())
def test_copy_subclass(
    copied: Callable[[LabelledPoint], LabelledPoint],
    point: geometry.Point,
    label: str,
) -> None:
    result = copied(LabelledPoint(point.x, point.y, label))

    assert result.coords == point.coords
    assert result.label == label
    with pytest.raises(AttributeError, match=r"cannot be changed$"):
        result.label = "b"


@copies
@given(label=st.text())
def test_copy_subclass_with_dict_state(
    copied: Callable[[Placeholder], Placeholder],
    label: str,
) -> None:
    assert copied(Placeholder(label)).label == label
    assert copied(TupleStatePlaceholder(label)).label == label


@copies
def test_copy_feature(copied: Callable[[Feature], Feature]) -> None:
    feature = Feature(geometry.Point(1, 2), {"name": "a"}, feature_id=1)

    assert copied(feature) == feature
