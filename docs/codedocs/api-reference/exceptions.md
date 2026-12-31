---
title: "Exceptions"
description: "Reference for the custom exception types exported by pygeoif.exceptions."
---

`pygeoif.exceptions` defines the small set of custom exception classes raised across the package.

Import path: `from pygeoif.exceptions import DimensionError, GeometryError, InvalidGeometryError, ShapelyError, WKTParserError`

For code shared with Shapely, import `DimensionError`, `GEOSException` and their common base `ShapelyError` from `pygeoif.errors`.
`GEOSException` is the Shapely name for `GeometryError`; pygeoif itself does not use GEOS.
Switch to `shapely.errors` when using Shapely.

## Exception Classes

### `ShapelyError`

```python
class ShapelyError(Exception)
```

The base class of `GeometryError` and `DimensionError`.
`except ShapelyError` catches both, including the errors of `from_wkt()`.

### `GeometryError`

```python
class GeometryError(ShapelyError)
```

The base class for geometry input which cannot be processed, such as `WKTParserError`.
It does not include `DimensionError`.
In `pygeoif.errors` it is also available as `GEOSException`.

### `DimensionError`

```python
class DimensionError(ValueError, ShapelyError)
```

Raised when geometry dimensionality is inconsistent or unsupported.
Common cases include accessing `.z` on a 2D point or mixing 2D and 3D coordinates in one `LineString`.

### `WKTParserError`

```python
class WKTParserError(AttributeError, GeometryError)
```

Raised by `from_wkt()` when the input WKT is unsupported or cannot be parsed successfully.

### `InvalidGeometryError`

```python
class InvalidGeometryError(ValueError)
```

Declared as part of the public API for invalid geometry cases.
In the current source it is exported but not heavily used by the core constructors.

## Examples

Handling dimensional errors:

```python
from pygeoif import Point
from pygeoif.exceptions import DimensionError

try:
    print(Point(1, 2).z)
except DimensionError as exc:
    print(exc)
```

Handling parse failures with the same handler as Shapely:

```python
from pygeoif import from_wkt
from pygeoif.errors import GEOSException

try:
    from_wkt("POINT broken")
except GEOSException as exc:
    print(exc)
```

## Notes

- `WKTParserError` subclasses `AttributeError`, which may matter if you already catch parsing-related `ValueError` elsewhere.
- `InvalidGeometryError` is part of the public contract even though topology validation is intentionally lightweight.
- Many invalid semantic geometries are still constructible because the library favors interoperability and lightweight value objects over heavy validation.

## Source Behavior

`pygeoif.errors.DimensionError` and `pygeoif.exceptions.DimensionError` are the same class.
`from_wkt()` still raises `WKTParserError`, so existing handlers continue to work.

## Related API

- [Factories](/docs/api-reference/factories)
- [Point](/docs/api-reference/point)
- [LinearRing](/docs/api-reference/linearring)
